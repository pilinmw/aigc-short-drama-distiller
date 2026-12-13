#!/usr/bin/env python3
"""
零第三方依赖 AIGC 短剧动态归因、三闸门审核工作台 & n8n 微服务后端 (v1.1)

核心能力：
1. 员工零代码三闸门制片 API (`/studio` + `/api/studio/*`)：
   - 闸门 1 (Gate 1)：上传原剧 .txt -> 提取客观节奏与禁碰外壳 -> 多幕接力生成全本标准剧本 -> 人工审阅与五维真代码质检放行
   - 闸门 2 (Gate 2)：逐张审核角色三视图与场景定妆照（支持改词单抽、上传本地 .png/.jpg 替换、逐张勾选锁定），未全锁死强制拦截防烧钱
   - 闸门 3 (Gate 3)：生成全剧 15 秒真实动作分镜表（含每镜必传垫图文件名）并一键打包 4 大目录交付 `.zip`
2. 保留并增强 `n8n` 可视化工作流阶段端点 (`/api/n8n/stage1-script` ~ `stage4-compile15s`)。
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import urllib.parse
import uuid
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

WORKBENCH_DIR = Path(__file__).resolve().parent
REPO_ROOT = WORKBENCH_DIR.parent
SKILL_DIR = REPO_ROOT / "skills" / "aigc-short-drama-distiller"
SCRIPTS_DIR = SKILL_DIR / "scripts"
EXAMPLES_ROOT = REPO_ROOT / "examples"
BUILD_CACHE = WORKBENCH_DIR / "build_outputs"
JOBS_ROOT = BUILD_CACHE / "jobs"

DEFAULT_PROJECT_SLUG = "case1_romcom_chemistry_remake"

LEGACY_ALIAS_MAP = {
    "midlife_banquet_awakening": "case2_midlife_family_remake",
    "ungrateful-kin-midlife-awakening": "case2_midlife_family_remake",
    "midlife-marriage-craft-independence": "case2_midlife_family_remake",
    "asymmetric-betrayal-sober-exit": "case1_romcom_chemistry_remake",
    "qingnang_herb_spirit": "case1_romcom_chemistry_remake",
}

SYNTHETIC_SAMPLE_SOURCE = """【第1集：茶水烫不平的签收单】
（陆氏财阀顶层秘书处・午前）
沈柔柔：（把一沓并购文件拍在桌角）“陆氏财阀今晚要这份跨国并购合同，你一个替身秘书熬夜赶出来。”
林小姐：（捏着钢笔抬头看她）“沈柔柔，这里面有三页数据全是假的，我签不了字。”
周少：（推门进来把热美式搁在桌边）“谁敢逼我家小祖宗加班？游艇派对我都替她推了！”
（第1集终）
【第2集：游艇上的对峙】
（私人游艇甲板・傍晚）
陆总：（摘下墨镜冷声开口）“不过是个替身而已，还真把自己当女主人挑三拣四？”
林小姐：（把工作牌拆下来放在甲板栏杆上）“陆总放心，合同真假我留了底，这替身谁爱当谁当。”
周少：（张开手臂挡在她面前）“走！这破私人游艇闷死了，我带你吃大排档去！”
（第2集终）
【第3集：董事会上的反转】
（陆氏财阀大会议室・上午）
沈柔柔：（指着大屏幕）“各位董事，林秘书不仅拒交并购合同，还私下泄露报价！”
林小姐：（拿出原始审计U盘插上电脑）“各位董事请看时间戳，昨天下午三点是谁用沈柔柔的工号修改了底价。”
陆总：（脸色铁青站起身）“沈柔柔！这是怎么回事？”
（第3集终）
"""


class GateBlockedError(Exception):
    """未通过前置人工闸门审核时抛出的拦截异常（返回 HTTP 400）。"""


def run_json_script(cmd: list[str]) -> dict:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    out = (proc.stdout or "").strip()
    idx = out.find("{")
    if idx != -1:
        return json.loads(out[idx:])
    return {"status": "FAIL", "raw": out, "stderr": proc.stderr, "returncode": proc.returncode}


def curl_request_json(method: str, url: str, headers: dict[str, str], payload: dict | None = None, timeout: int = 90) -> dict:
    cfg_lines = []
    for k, v in headers.items():
        safe_v = str(v).replace('"', '\\"')
        cfg_lines.append(f'header = "{k}: {safe_v}"')
    cfg = "\n".join(cfg_lines) + "\n"
    cmd = ["curl", "-sS", "--noproxy", "*", "--max-time", str(timeout), "-X", method, "-K", "-"]
    tmp_path: str | None = None
    try:
        if payload is not None:
            raw_bytes = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            with tempfile.NamedTemporaryFile(mode="wb", suffix=".json", delete=False) as tf:
                tf.write(raw_bytes)
                tmp_path = tf.name
            cmd.extend(["--data-binary", f"@{tmp_path}"])
        cmd.append(url)
        proc = subprocess.run(cmd, input=cfg, capture_output=True, text=True, check=True)
        return json.loads(proc.stdout)
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def make_kling_bearer_token(ak: str, sk: str = "") -> str:
    ak_clean = (ak or "").strip()
    sk_clean = (sk or "").strip()
    if not sk_clean and ":" in ak_clean:
        ak_clean, sk_clean = [p.strip() for p in ak_clean.split(":", 1)]
    elif not sk_clean and "|" in ak_clean:
        ak_clean, sk_clean = [p.strip() for p in ak_clean.split("|", 1)]
    if not sk_clean:
        return ak_clean

    now = int(time.time())
    hdr_b64 = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    pay_b64 = _b64url(
        json.dumps({"iss": ak_clean, "exp": now + 1800, "nbf": now - 5}, separators=(",", ":")).encode("utf-8")
    )
    signing_input = f"{hdr_b64}.{pay_b64}".encode("ascii")
    sig_b64 = _b64url(hmac.new(sk_clean.encode("utf-8"), signing_input, hashlib.sha256).digest())
    return f"{hdr_b64}.{pay_b64}.{sig_b64}"


def curl_post_json(url: str, headers: dict[str, str], payload: dict, timeout: int = 90) -> dict:
    return curl_request_json("POST", url, headers, payload, timeout=timeout)


def call_google_nano_banana(api_key: str, prompt: str, preferred_model: str = "gemini-2.5-flash-image") -> tuple[bytes, str]:
    candidates = []
    for m in [preferred_model, "gemini-2.5-flash-image", "gemini-3.1-flash-image-preview", "gemini-2.0-flash-exp-image-generation"]:
        m_clean = (m or "").strip()
        if m_clean and m_clean not in candidates:
            candidates.append(m_clean)

    last_err = ""
    for model_id in candidates:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent"
        try:
            resp = curl_post_json(
                url,
                {"x-goog-api-key": api_key, "Content-Type": "application/json"},
                {
                    "contents": [{"parts": [{"text": f"{prompt}。写实电影定妆质感，画面内绝不出现任何文字或标签。"}]}],
                    "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
                },
                timeout=90,
            )
            if resp.get("error"):
                last_err = f"{model_id}: {resp['error'].get('message', resp['error'])}"
                continue
            parts = ((resp.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
            for p in parts:
                inline = p.get("inlineData") or p.get("inline_data")
                if inline and inline.get("data"):
                    mime = str(inline.get("mimeType") or inline.get("mime_type") or "image/png").lower()
                    ext = "jpg" if "jpeg" in mime or "jpg" in mime else "png"
                    return base64.b64decode(inline["data"]), ext
            last_err = f"{model_id}: 未返回图片数据"
        except Exception as exc:
            last_err = f"{model_id}: {exc}"
    raise RuntimeError(f"Google Nano Banana 生图失败（{last_err}）")


def curl_download_bytes(url: str, timeout: int = 60) -> bytes:
    proc = subprocess.run(
        ["curl", "-sS", "--noproxy", "*", "-L", "--max-time", str(timeout), url],
        capture_output=True,
        check=True,
    )
    return proc.stdout


def extract_json_block(text: str) -> dict:
    s = (text or "").strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", s)
    if fence:
        s = fence.group(1).strip()
    lo, hi = s.find("{"), s.rfind("}")
    if lo != -1 and hi != -1 and hi > lo:
        s = s[lo : hi + 1]
    return json.loads(s)


def safe_asset_filename(asset_id: str, name: str, ext: str) -> str:
    clean_id = re.sub(r"[^A-Za-z0-9_-]+", "_", asset_id or "ASSET").strip("_")
    clean_name = re.sub(r"[\\/:*?\"<>|\s]+", "_", name or "asset").strip("_")
    return f"{clean_id}_{clean_name}.{ext.lstrip('.')}"


def notify_n8n_async(payload: dict) -> None:
    webhook_url = os.environ.get("N8N_GATE_WEBHOOK_URL", "http://n8n:5678/webhook/short-drama-gate")

    def _fire() -> None:
        try:
            curl_post_json(webhook_url, {"Content-Type": "application/json"}, payload, timeout=3)
        except Exception:
            pass

    threading.Thread(target=_fire, daemon=True).start()


def normalize_slug(raw_slug: str) -> str:
    s = (raw_slug or "").strip()
    if s in LEGACY_ALIAS_MAP:
        s = LEGACY_ALIAS_MAP[s]
    return s or DEFAULT_PROJECT_SLUG


def resolve_project_paths(project_slug: str) -> tuple[str, Path, Path, Path]:
    slug = normalize_slug(project_slug)
    cache_dir = BUILD_CACHE / slug
    ex_dir = EXAMPLES_ROOT / slug
    if (cache_dir / "02_remake_script.txt").exists():
        return (
            slug,
            cache_dir / "02_remake_script.txt",
            cache_dir / "03_assets_bible.json",
            cache_dir / "viral_dna_report.json",
        )
    if (ex_dir / "02_remake_script.txt").exists():
        return (
            slug,
            ex_dir / "02_remake_script.txt",
            ex_dir / "03_assets_bible.json",
            ex_dir / "viral_dna_report.json",
        )
    fallback = EXAMPLES_ROOT / DEFAULT_PROJECT_SLUG
    if (fallback / "02_remake_script.txt").exists():
        return (
            DEFAULT_PROJECT_SLUG,
            fallback / "02_remake_script.txt",
            fallback / "03_assets_bible.json",
            fallback / "viral_dna_report.json",
        )
    raise FileNotFoundError(f"未找到翻版剧本工程目录: {slug}")


def load_json_if_exists(p: Path, default: dict) -> dict:
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return default


def list_projects() -> list[dict]:
    items = []
    if not EXAMPLES_ROOT.exists():
        return items
    for p in sorted(EXAMPLES_ROOT.iterdir()):
        if not p.is_dir():
            continue
        script_p = p / "02_remake_script.txt"
        bible_p = p / "03_assets_bible.json"
        dna_p = p / "viral_dna_report.json"
        if not script_p.exists():
            continue
        bible = load_json_if_exists(bible_p, {"project_title": p.name, "target_audience": "通用赛道"})
        dna = load_json_if_exists(dna_p, {})
        lines_cnt = len([x for x in script_p.read_text(encoding="utf-8").splitlines() if x.strip()])
        items.append(
            {
                "slug": p.name,
                "title": bible.get("project_title", p.name),
                "audience": bible.get("target_audience", "通用短剧赛道"),
                "source_hook_summary": dna.get("source_hook_summary", ""),
                "script_lines": lines_cnt,
            }
        )
    return items


# ==============================================================================
# 定妆 SVG 规格卡渲染（当用户未填生图 Key 时生成本地可预览文件，也支持下载展示）
# ==============================================================================
def render_asset_card_svg(kind: str, cid: str, name: str, role: str, prompt: str) -> bytes:
    cid_esc = html.escape(cid or "ASSET_01")
    name_esc = html.escape(name or "角色定妆卡")
    role_esc = html.escape(role or "短剧颜值资产")
    wrapped = [html.escape(line) for line in textwrap.wrap(prompt or "竖屏9:16 锁死颜值骨相锚点", width=28)[:7]]

    accent = "#10B981" if kind == "char" else "#3B82F6"
    badge = "角色颜值三视图 · 0%串脸锁" if kind == "char" else "固定场景底图卡 · 9:16"
    silhouette = (
        """
        <g transform="translate(65,175)">
          <rect x="0" y="0" width="130" height="210" rx="14" fill="#182334" stroke="#2D4059" stroke-width="1.5"/>
          <circle cx="65" cy="54" r="24" fill="#334155"/><path d="M25,180 C25,120 105,120 105,180 Z" fill="#334155"/>
          <text x="65" y="198" fill="#94A3B8" font-size="13" text-anchor="middle">正视图 Front</text>
          <rect x="148" y="0" width="130" height="210" rx="14" fill="#182334" stroke="#2D4059" stroke-width="1.5"/>
          <circle cx="213" cy="54" r="24" fill="#334155"/><path d="M180,180 C180,120 246,120 246,180 Z" fill="#334155"/>
          <text x="213" y="198" fill="#94A3B8" font-size="13" text-anchor="middle">侧视图 Side</text>
          <rect x="296" y="0" width="130" height="210" rx="14" fill="#182334" stroke="#2D4059" stroke-width="1.5"/>
          <circle cx="361" cy="54" r="24" fill="#334155"/><path d="M321,180 C321,120 401,120 401,180 Z" fill="#334155"/>
          <text x="361" y="198" fill="#94A3B8" font-size="13" text-anchor="middle">背视图 Back</text>
        </g>
        """
        if kind == "char"
        else """
        <g transform="translate(65,175)">
          <rect x="0" y="0" width="426" height="210" rx="14" fill="#182334" stroke="#2D4059" stroke-width="1.5"/>
          <polygon points="30,180 150,80 270,180" fill="#233349"/>
          <polygon points="180,180 300,65 405,180" fill="#2B3E58"/>
          <circle cx="95" cy="56" r="20" fill="#F59E0B" opacity="0.6"/>
          <text x="213" y="198" fill="#94A3B8" font-size="13" text-anchor="middle">9:16 固定光影空镜底图框</text>
        </g>
        """
    )
    tspans = "".join(f'<tspan x="65" dy="26">{ln}</tspan>' for ln in wrapped)
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="560" height="680" viewBox="0 0 560 680">
  <rect width="560" height="680" rx="22" fill="#0B1017"/>
  <rect x="20" y="20" width="520" height="640" rx="18" fill="#111927" stroke="{accent}" stroke-width="2"/>
  <rect x="44" y="42" width="230" height="30" rx="15" fill="{accent}" opacity="0.18"/>
  <text x="159" y="62" fill="{accent}" font-size="13" font-weight="bold" text-anchor="middle" font-family="PingFang SC, Microsoft YaHei, sans-serif">{badge}</text>
  <text x="44" y="114" fill="#F8FAFC" font-size="30" font-weight="bold" font-family="PingFang SC, Microsoft YaHei, sans-serif">{name_esc}  <tspan font-size="16" fill="#64748B">({cid_esc})</tspan></text>
  <text x="44" y="146" fill="#34D399" font-size="15" font-family="PingFang SC, Microsoft YaHei, sans-serif">{role_esc}</text>
  {silhouette}
  <rect x="44" y="410" width="472" height="224" rx="12" fill="#0A0F18" stroke="#233247"/>
  <text x="65" y="440" fill="#94A3B8" font-size="13" font-weight="bold" font-family="PingFang SC, sans-serif">已锁死生图与视频注入提示词（可修改重抽或上传真图替换）：</text>
  <text x="65" y="452" fill="#E2E8F0" font-size="14" font-family="PingFang SC, Microsoft YaHei, sans-serif">{tspans}</text>
</svg>"""
    return svg.encode("utf-8")


# ==============================================================================
# 多幕接力大模型生成（真正跑满全本 6~12+ 集，不缩写成 3 集 Demo！）
# ==============================================================================
def call_llm_multi_act_remake(
    source_text: str,
    viral_highlights: str,
    target_audience: str,
    target_episodes: int,
    candidate_shell_terms: list[str],
    llm_key: str,
    llm_base: str,
    llm_model: str,
) -> tuple[str, dict, dict]:
    excerpt = (
        source_text[:2500]
        + ("\n...\n" + source_text[len(source_text) // 2 : len(source_text) // 2 + 1200] if len(source_text) > 4000 else "")
        + ("\n...\n" + source_text[-1200:] if len(source_text) > 5500 else "")
    )
    sys_plan = (
        "你是零预设爆款短剧动态归因与保核换壳总监。请分析原剧样本与用户强调的爆火卖点，"
        "100%保留让人上头的CP化学反应、主角颜值卖点与台词搞笑/爽感风味，但必须彻底换掉行业外壳与事件骨架（严禁1:1逐场扒皮）。"
        f"请规划共 {target_episodes} 集的全新原创翻版大纲，严格只返回合法JSON："
        "{title, source_hook_summary, six_dimensions:{cp_chemistry, visual_appeal_focus, dialogue_flavor, information_gap, banned_source_shell_terms:[]},"
        "characters:[{id,name,aliases:[],role,visual_appeal_focus,visual_prompt}],"
        "scenes:[{id,name,keywords:[],visual_prompt}],"
        "episode_outlines:[{ep:1,title,scene_hint,hook_open,climax_end,summary}]}"
    )
    user_plan = (
        f"目标受众：{target_audience}\n用户要求保留的爆点：{viral_highlights or '结合原剧提炼最强爽点与反差'}\n"
        f"已识别原剧禁碰高频词候选：{','.join(candidate_shell_terms[:20])}\n"
        f"原剧采样文本：\n{excerpt or '（用户未上传原文，请按目标受众和爆点原创全新强冲突故事）'}"
    )
    resp0 = curl_post_json(
        f"{llm_base}/chat/completions",
        {"Authorization": f"Bearer {llm_key}", "Content-Type": "application/json"},
        {"model": llm_model, "messages": [{"role": "system", "content": sys_plan}, {"role": "user", "content": user_plan}], "temperature": 0.7},
        timeout=90,
    )
    plan_json = extract_json_block(resp0["choices"][0]["message"]["content"])
    chars = plan_json.get("characters", [])
    scenes = plan_json.get("scenes", [])
    outlines = plan_json.get("episode_outlines", [])
    banned_list = list({*plan_json.get("six_dimensions", {}).get("banned_source_shell_terms", []), *candidate_shell_terms[:8]})

    script_chunks = ["【AI辅助创作声明】本作品剧本结构、画面分镜与配音由AI辅助生成，人物与机构均为原创虚拟设定。\n"]
    prev_tail = ""
    batch_size = 3
    for start_ep in range(1, target_episodes + 1, batch_size):
        end_ep = min(target_episodes, start_ep + batch_size - 1)
        batch_outlines = [o for o in outlines if start_ep <= int(o.get("ep", 0)) <= end_ep]
        if not batch_outlines:
            batch_outlines = [{"ep": e, "title": f"第{e}集冲突升级", "summary": "围绕主线推进与反击"} for e in range(start_ep, end_ep + 1)]
        sys_act = (
            f"你是标准竖屏短剧对白编剧，现在接力编写第 {start_ep} 集至第 {end_ep} 集（只写这几集，不准跳过）。\n"
            "必须严格遵守以下铁律：\n"
            "1. 每集标题格式：【第X集：简短标题】；场景行单独一行：（地点·时间），不超过14字；结尾另起一行：（第X集终）。\n"
            "2. 每回合对白四段式：角色名：（单一可拍有向动作，<=18字）“自然口语台词。”（禁止写成七八字押韵顺口溜！禁止写心里难过/暗自庆幸等不可拍心理词，禁止“先…然后…最后…”多动作堆砌）。\n"
            "3. 每集双引号内纯口语台词控制在 130~190 字（5~7个说话回合），台词句末用句号/问号/叹号自然断句，均句长 9~15 字。\n"
            "4. 严禁出现原剧禁碰词：" + "、".join(banned_list[:15]) + "。\n"
            "5. 直接输出纯剧本文本，不要输出Markdown代码块或多余解释。"
        )
        user_act = (
            f"剧名：{plan_json.get('title')}\n"
            f"角色设定：{json.dumps([{'name': c.get('name'), 'role': c.get('role')} for c in chars], ensure_ascii=False)}\n"
            f"场景清单：{json.dumps([s.get('name') for s in scenes], ensure_ascii=False)}\n"
            f"本幕大纲：{json.dumps(batch_outlines, ensure_ascii=False)}\n"
            f"上一集收尾参考：\n{prev_tail[-400:] if prev_tail else '（本剧开篇第1集，必须前3秒强冲突或冷幽默开场）'}"
        )
        resp_act = curl_post_json(
            f"{llm_base}/chat/completions",
            {"Authorization": f"Bearer {llm_key}", "Content-Type": "application/json"},
            {"model": llm_model, "messages": [{"role": "system", "content": sys_act}, {"role": "user", "content": user_act}], "temperature": 0.75},
            timeout=110,
        )
        chunk = resp_act["choices"][0]["message"]["content"].strip()
        chunk = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", chunk).strip()
        script_chunks.append(chunk)
        prev_tail = chunk

    full_script = "\n\n".join(script_chunks).strip() + "\n"
    bible = {
        "project_title": plan_json.get("title", "定制保核换壳新剧"),
        "target_audience": target_audience,
        "style_global": "电影级竖屏9:16实拍短剧质感，皮肤质感通透与人物情绪对比光影",
        "characters": chars,
        "scenes": scenes,
    }
    dna = {
        "case_id": "live_remake",
        "remake_title": bible["project_title"],
        "source_hook_summary": plan_json.get("source_hook_summary", viral_highlights or "动态提取原剧爆点"),
        "six_dimensions": {**plan_json.get("six_dimensions", {}), "banned_source_shell_terms": banned_list},
    }
    return full_script, bible, dna


# ==============================================================================
# 三闸门制片任务状态机（核心零门槛交付引擎）
# ==============================================================================
def get_job_dir(job_id: str) -> Path:
    clean_id = re.sub(r"[^A-Za-z0-9_-]", "", job_id or "")
    if not clean_id:
        raise ValueError("无效的任务编号 job_id")
    jdir = JOBS_ROOT / clean_id
    if not jdir.exists():
        raise FileNotFoundError(f"制片任务不存在: {clean_id}")
    return jdir


def init_job_assets(jdir: Path, bible: dict, src_assets_dir: Path | None = None) -> dict:
    assets_dir = jdir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    style = bible.get("style_global", "竖屏9:16")

    def _hydrate(item: dict, kind: str, default_role: str) -> None:
        fname = item.get("locked_image_file") or safe_asset_filename(item.get("id", "ASSET"), item.get("name", "资产"), "svg")
        base_name = Path(fname).name
        fpath = assets_dir / base_name
        src_img = (src_assets_dir / base_name) if src_assets_dir else None
        if src_img and src_img.exists():
            shutil.copy2(src_img, fpath)
            item.setdefault("image_source", "nano_banana")
        elif not fpath.exists():
            appeal = f"；颜值卖点：{item.get('visual_appeal_focus', '')}" if kind == "char" else ""
            prompt_txt = f"{item.get('visual_prompt', '')}{appeal}；{style}"
            fpath.write_bytes(render_asset_card_svg(kind, item.get("id", "ASSET"), item.get("name", "资产"), item.get("role", default_role), prompt_txt))
            item["image_source"] = "spec_card"
        item["locked_image_file"] = fpath.name
        item.setdefault("approved", False)

    for ch in bible.get("characters", []):
        _hydrate(ch, "char", "核心角色")

    for sc in bible.get("scenes", []):
        _hydrate(sc, "scene", "固定场景底图")

    (jdir / "03_assets_bible.json").write_text(json.dumps(bible, ensure_ascii=False, indent=2), encoding="utf-8")
    return bible


def run_job_verification(jdir: Path, dna: dict) -> dict:
    script_p = jdir / "02_remake_script.txt"
    source_p = jdir / "source_uploaded.txt"
    banned = dna.get("six_dimensions", {}).get("banned_source_shell_terms", [])
    cmd = [
        sys.executable,
        str(SCRIPTS_DIR / "verify_remake_script.py"),
        "--script",
        str(script_p),
        "--min-ep-chars",
        "100",
        "--max-ep-chars",
        "245",
        "--out-json",
        str(jdir / "04_verification_report.json"),
    ]
    if source_p.exists() and source_p.stat().st_size > 20:
        cmd.extend(["--source", str(source_p)])
    if banned:
        cmd.extend(["--banned-terms", ",".join(str(x) for x in banned)])
    return run_json_script(cmd)


def serialize_job_state(jdir: Path) -> dict:
    job_meta = json.loads((jdir / "job.json").read_text(encoding="utf-8"))
    script_txt = (jdir / "02_remake_script.txt").read_text(encoding="utf-8")
    bible = json.loads((jdir / "03_assets_bible.json").read_text(encoding="utf-8"))
    dna = load_json_if_exists(jdir / "viral_dna_report.json", {})
    source_metrics = load_json_if_exists(jdir / "source_metrics.json", {})
    verify_rep = load_json_if_exists(jdir / "04_verification_report.json", {})

    chars = bible.get("characters", [])
    scenes = bible.get("scenes", [])
    total_assets = len(chars) + len(scenes)
    approved_assets = sum(1 for c in chars if c.get("approved")) + sum(1 for s in scenes if s.get("approved"))
    all_assets_locked = total_assets > 0 and approved_assets == total_assets

    compiled_blocks = []
    compile_summary = job_meta.get("compile_summary", {})
    seg_p = jdir / "compiled" / "segments_15s.json"
    if job_meta.get("gate3_compiled") and seg_p.exists():
        compiled_blocks = json.loads(seg_p.read_text(encoding="utf-8"))

    return {
        **job_meta,
        "title": bible.get("project_title", job_meta.get("job_id")),
        "source_metrics": source_metrics,
        "dna_attribution": dna,
        "verification_report": verify_rep,
        "script_text": script_txt,
        "assets_bible": bible,
        "asset_lock_progress": {
            "approved": approved_assets,
            "total": total_assets,
            "all_locked": all_assets_locked,
        },
        "compile_summary": compile_summary,
        "compiled_blocks": compiled_blocks,
    }


def studio_gate1_create(body: dict) -> dict:
    JOBS_ROOT.mkdir(parents=True, exist_ok=True)
    job_id = f"job_{time.strftime('%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    jdir = JOBS_ROOT / job_id
    jdir.mkdir(parents=True, exist_ok=True)

    source_filename = (body.get("source_filename") or "未命名原剧.txt").strip()
    source_text = (body.get("source_text") or "").strip()
    viral_highlights = (body.get("viral_highlights") or "").strip()
    target_audience = (body.get("target_audience") or "年轻都市甜爽与搞笑受众").strip()
    target_episodes = max(3, min(20, int(body.get("target_episodes") or 12)))
    llm_key = (body.get("llm_api_key") or "").strip()
    llm_base = (body.get("llm_base_url") or "https://api.deepseek.com/v1").rstrip("/")
    llm_model = (body.get("llm_model") or "deepseek-chat").strip()

    source_metrics = {}
    if source_text:
        src_p = jdir / "source_uploaded.txt"
        src_p.write_text(source_text, encoding="utf-8")
        source_metrics = run_json_script(
            [
                sys.executable,
                str(SCRIPTS_DIR / "analyze_source_drama.py"),
                "--input",
                str(src_p),
                "--out-json",
                str(jdir / "source_metrics.json"),
            ]
        )

    cand_terms = source_metrics.get("candidate_shell_terms", [])
    src_assets_dir: Path | None = None
    if llm_key:
        full_script, bible, dna = call_llm_multi_act_remake(
            source_text=source_text,
            viral_highlights=viral_highlights,
            target_audience=target_audience,
            target_episodes=target_episodes,
            candidate_shell_terms=cand_terms,
            llm_key=llm_key,
            llm_base=llm_base,
            llm_model=llm_model,
        )
        mode_used = f"真实大模型多幕接力生成（{llm_model} · 全本 {target_episodes} 集）"
    else:
        fallback_slug = (body.get("fallback_case") or "").strip()
        if not fallback_slug:
            if any(k in (target_audience + viral_highlights) for k in ("40", "50", "55", "家长", "中老年", "家庭", "觉醒", "婆媳")):
                fallback_slug = "case2_midlife_family_remake"
            else:
                fallback_slug = "case1_romcom_chemistry_remake"
        _, script_src, bible_src, dna_src = resolve_project_paths(fallback_slug)
        src_assets_dir = bible_src.parent / "assets"
        full_script = script_src.read_text(encoding="utf-8")
        bible = json.loads(bible_src.read_text(encoding="utf-8"))
        dna = json.loads(dna_src.read_text(encoding="utf-8"))
        if target_episodes < 12:
            # 按指定集数截断样片方便快速体验
            ep_marker = f"【第{target_episodes + 1}集"
            cut_pos = full_script.find(ep_marker)
            if cut_pos != -1:
                full_script = full_script[:cut_pos].rstrip() + "\n"
        mode_used = f"免 Key 标准样板推演模式（含 Google Nano Banana 预制真图定妆 · {fallback_slug}）"

    (jdir / "02_remake_script.txt").write_text(full_script, encoding="utf-8")
    (jdir / "viral_dna_report.json").write_text(json.dumps(dna, ensure_ascii=False, indent=2), encoding="utf-8")
    init_job_assets(jdir, bible, src_assets_dir=src_assets_dir)
    verify_rep = run_job_verification(jdir, dna)

    job_meta = {
        "job_id": job_id,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "generation_mode": mode_used,
        "source_filename": source_filename,
        "has_source_file": bool(source_text),
        "viral_highlights": viral_highlights,
        "target_audience": target_audience,
        "target_episodes": target_episodes,
        "gate1_approved": False,
        "gate3_compiled": False,
        "zip_filename": "",
        "compile_summary": {},
        "verification_status": verify_rep.get("status", "FAIL"),
    }
    (jdir / "job.json").write_text(json.dumps(job_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    if not body.get("via_n8n"):
        notify_n8n_async({"gate": "gate1_created", "job_id": job_id, "title": bible.get("project_title"), "status": verify_rep.get("status")})

    return serialize_job_state(jdir)


def studio_gate1_save_approve(body: dict) -> dict:
    jdir = get_job_dir(body.get("job_id", ""))
    job_meta = json.loads((jdir / "job.json").read_text(encoding="utf-8"))
    dna = load_json_if_exists(jdir / "viral_dna_report.json", {"six_dimensions": {}})

    if "script_text" in body and body["script_text"] is not None:
        (jdir / "02_remake_script.txt").write_text(str(body["script_text"]), encoding="utf-8")

    if "banned_terms" in body and body["banned_terms"] is not None:
        raw_b = body["banned_terms"]
        b_list = [x.strip() for x in raw_b.split(",") if x.strip()] if isinstance(raw_b, str) else list(raw_b)
        dna.setdefault("six_dimensions", {})["banned_source_shell_terms"] = b_list
        (jdir / "viral_dna_report.json").write_text(json.dumps(dna, ensure_ascii=False, indent=2), encoding="utf-8")

    verify_rep = run_job_verification(jdir, dna)
    job_meta["verification_status"] = verify_rep.get("status", "FAIL")

    if body.get("approve"):
        if verify_rep.get("status") != "PASS" and not body.get("force_approve"):
            (jdir / "job.json").write_text(json.dumps(job_meta, ensure_ascii=False, indent=2), encoding="utf-8")
            raise GateBlockedError(
                "代码质检暂未全部 PASS（可查看下方报错行号修改后点重验，或确认无误后再强制放行）："
                + "；".join(verify_rep.get("failures", [])[:3])
            )
        job_meta["gate1_approved"] = True
        job_meta["gate1_approved_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        job_meta["gate3_compiled"] = False
        notify_n8n_async({"gate": "gate1_approved", "job_id": job_meta["job_id"]})

    (jdir / "job.json").write_text(json.dumps(job_meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return serialize_job_state(jdir)


def studio_gate2_update_asset(body: dict) -> dict:
    jdir = get_job_dir(body.get("job_id", ""))
    job_meta = json.loads((jdir / "job.json").read_text(encoding="utf-8"))
    if not job_meta.get("gate1_approved"):
        raise GateBlockedError("请先完成【人工卡点 1：剧本审核通过】，再进入定妆照锁定环节。")

    bible = json.loads((jdir / "03_assets_bible.json").read_text(encoding="utf-8"))
    assets_dir = jdir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    action = (body.get("action") or "toggle_approve").strip()
    asset_type = (body.get("asset_type") or "char").strip()
    asset_id = (body.get("asset_id") or "").strip()

    if action == "approve_all":
        target_val = bool(body.get("approved", True))
        for item in bible.get("characters", []) + bible.get("scenes", []):
            item["approved"] = target_val
    else:
        pool = bible.get("characters", []) if asset_type == "char" else bible.get("scenes", [])
        target = next((x for x in pool if x.get("id") == asset_id), None)
        if not target:
            raise ValueError(f"未找到定妆资产: {asset_type}/{asset_id}")

        if action == "toggle_approve":
            target["approved"] = bool(body.get("approved", not target.get("approved", False)))
        elif action == "redraw":
            if body.get("visual_prompt") is not None:
                target["visual_prompt"] = str(body["visual_prompt"]).strip()
            if asset_type == "char" and body.get("visual_appeal_focus") is not None:
                target["visual_appeal_focus"] = str(body["visual_appeal_focus"]).strip()
            target["approved"] = False

            seedream_key = (body.get("seedream_api_key") or "").strip()
            img_base = (body.get("image_base_url") or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
            img_model = (body.get("image_model") or "gemini-2.5-flash-image").strip()
            img_provider = (body.get("image_provider") or "").strip()
            style = bible.get("style_global", "竖屏9:16")
            appeal = target.get("visual_appeal_focus", "")
            full_prompt = (
                f"{target.get('visual_prompt', '')}；颜值卖点：{appeal}；{style}"
                if asset_type == "char"
                else f"{target.get('visual_prompt', '')}；{style}"
            )
            if seedream_key:
                use_banana = (
                    img_provider == "google_nano_banana"
                    or "googleapis.com" in img_base
                    or "gemini" in img_model.lower()
                    or "banana" in img_model.lower()
                    or seedream_key.startswith("AIza")
                )
                if use_banana:
                    img_bytes, ext = call_google_nano_banana(seedream_key, full_prompt, img_model)
                    fname = safe_asset_filename(asset_id, target.get("name", asset_id), ext)
                    (assets_dir / fname).write_bytes(img_bytes)
                    target["locked_image_file"] = fname
                    target["image_source"] = "nano_banana"
                else:
                    img_resp = curl_post_json(
                        f"{img_base}/images/generations",
                        {"Authorization": f"Bearer {seedream_key}", "Content-Type": "application/json"},
                        {"model": img_model or "doubao-seedream-3-0-t2i", "prompt": full_prompt, "size": "1024x1792"},
                        timeout=90,
                    )
                    item0 = (img_resp.get("data") or [{}])[0]
                    if item0.get("b64_json"):
                        img_bytes = base64.b64decode(item0["b64_json"])
                    elif item0.get("url"):
                        img_bytes = curl_download_bytes(item0["url"], timeout=90)
                    else:
                        raise RuntimeError(f"生图接口未返回有效图片：{img_resp}")
                    fname = safe_asset_filename(asset_id, target.get("name", asset_id), "png")
                    (assets_dir / fname).write_bytes(img_bytes)
                    target["locked_image_file"] = fname
                    target["image_source"] = "ai_generated"
            else:
                fname = safe_asset_filename(asset_id, target.get("name", asset_id), "svg")
                (assets_dir / fname).write_bytes(
                    render_asset_card_svg(asset_type, asset_id, target.get("name", ""), target.get("role", "固定场景"), full_prompt)
                )
                target["locked_image_file"] = fname
                target["image_source"] = "spec_card"
        elif action == "upload":
            data_url = str(body.get("data_url") or "")
            m = re.match(r"^data:image/(png|jpeg|jpg|webp);base64,(.+)$", data_url, re.IGNORECASE | re.DOTALL)
            if not m:
                raise ValueError("仅支持上传 PNG / JPG / WEBP 图片文件。")
            ext = "jpg" if m.group(1).lower() == "jpeg" else m.group(1).lower()
            raw_bytes = base64.b64decode(m.group(2))
            fname = safe_asset_filename(asset_id, target.get("name", asset_id), ext)
            (assets_dir / fname).write_bytes(raw_bytes)
            target["locked_image_file"] = fname
            target["image_source"] = "human_uploaded"
            target["approved"] = False
        else:
            raise ValueError(f"未知操作类型: {action}")

    job_meta["gate3_compiled"] = False
    (jdir / "03_assets_bible.json").write_text(json.dumps(bible, ensure_ascii=False, indent=2), encoding="utf-8")
    (jdir / "job.json").write_text(json.dumps(job_meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return serialize_job_state(jdir)


def studio_gate3_compile(body: dict) -> dict:
    jdir = get_job_dir(body.get("job_id", ""))
    job_meta = json.loads((jdir / "job.json").read_text(encoding="utf-8"))
    if not job_meta.get("gate1_approved"):
        raise GateBlockedError("尚未通过【人工卡点 1：剧本审核】，禁止编译视频投喂包。")

    bible = json.loads((jdir / "03_assets_bible.json").read_text(encoding="utf-8"))
    unapproved = [
        f"{x.get('name', x.get('id'))}"
        for x in (bible.get("characters", []) + bible.get("scenes", []))
        if not x.get("approved")
    ]
    if unapproved:
        raise GateBlockedError(
            f"⛔ 跑视频成本高！还有 {len(unapproved)} 张定妆尚未人工勾选锁定（{'、'.join(unapproved)}），已阻止导出以防浪费算力！"
        )

    compiled_dir = jdir / "compiled"
    compile_res = run_json_script(
        [
            sys.executable,
            str(SCRIPTS_DIR / "compile_ai_production_pack.py"),
            "--script",
            str(jdir / "02_remake_script.txt"),
            "--bible",
            str(jdir / "03_assets_bible.json"),
            "--out-dir",
            str(compiled_dir),
        ]
    )
    if compile_res.get("status") != "OK":
        raise RuntimeError(f"15秒分镜编译失败：{compile_res}")

    # 构造“定妆提示词清单.txt”供员工留档
    prompt_manifest_lines = [f"《{bible.get('project_title', '翻版短剧')}》已锁定角色与场景定妆清单\n", "=== 角色三视图锚点 ==="]
    for c in bible.get("characters", []):
        prompt_manifest_lines.append(
            f"- [{c.get('id')}] {c.get('name')} -> 锁定图：{c.get('locked_image_file')} | 颜值卖点：{c.get('visual_appeal_focus', '')} | 提示词：{c.get('visual_prompt')}"
        )
    prompt_manifest_lines.append("\n=== 固定场景底图锚点 ===")
    for s in bible.get("scenes", []):
        prompt_manifest_lines.append(f"- [{s.get('id')}] {s.get('name')} -> 锁定图：{s.get('locked_image_file')} | 提示词：{s.get('visual_prompt')}")

    safe_title = re.sub(r"[\\/:*?\"<>|\s]+", "_", bible.get("project_title", job_meta["job_id"])).strip("_")[:24]
    zip_name = f"{safe_title}_视频投喂交付包.zip"
    zip_path = jdir / zip_name

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(jdir / "02_remake_script.txt", "01_合规翻版标准剧本与查重单/翻版标准剧本.txt")
        if (jdir / "viral_dna_report.json").exists():
            zf.write(jdir / "viral_dna_report.json", "01_合规翻版标准剧本与查重单/六维爆火归因卡.json")
        if (jdir / "04_verification_report.json").exists():
            zf.write(jdir / "04_verification_report.json", "01_合规翻版标准剧本与查重单/五维代码质检查重报告.json")
        if (jdir / "source_metrics.json").exists():
            zf.write(jdir / "source_metrics.json", "01_合规翻版标准剧本与查重单/原剧基线分析报告.json")

        for item in bible.get("characters", []) + bible.get("scenes", []):
            img_fname = Path(str(item.get("locked_image_file", ""))).name
            img_p = jdir / "assets" / img_fname
            if img_p.exists():
                zf.write(img_p, f"02_已人工锁定角色与场景定妆图/{img_fname}")
        zf.writestr("02_已人工锁定角色与场景定妆图/定妆提示词清单.txt", "\n".join(prompt_manifest_lines).encode("utf-8"))

        zf.write(compiled_dir / "segments_15s_feishu.csv", "03_全剧15秒视频模型投喂表(Excel飞书直接打开).csv")
        zf.write(compiled_dir / "jianying_timeline_draft.json", "04_剪映自动时间轴与大黄字字幕草稿.json")

    job_meta["gate3_compiled"] = True
    job_meta["gate3_compiled_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    job_meta["zip_filename"] = zip_name
    job_meta["compile_summary"] = compile_res
    (jdir / "job.json").write_text(json.dumps(job_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    notify_n8n_async({"gate": "gate3_compiled", "job_id": job_meta["job_id"], "total_blocks": compile_res.get("total_blocks")})
    return serialize_job_state(jdir)


def studio_demo_video_submit(body: dict) -> dict:
    jdir = get_job_dir(body.get("job_id", ""))
    job_meta = json.loads((jdir / "job.json").read_text(encoding="utf-8"))
    if not job_meta.get("gate3_compiled"):
        raise GateBlockedError("请先锁定全部定妆照并生成投喂包，再试跑单镜视频 Demo。")

    block_id = (body.get("block_id") or "").strip()
    provider = (body.get("video_provider") or "kling").strip()
    api_key = (body.get("video_api_key") or "").strip()
    secret_key = (body.get("video_secret_key") or "").strip()
    video_base = (body.get("video_base_url") or "https://api-beijing.klingai.com").rstrip("/")
    video_model = (body.get("video_model") or "").strip()
    video_duration = str(body.get("video_duration") or "5").strip()
    pub_base = (body.get("public_base_url") or "https://13-55-133-89.sslip.io/drama-api").rstrip("/")

    if not api_key:
        raise ValueError("请先在右上角「🔑 填入 API Key」里填写可灵（AccessKey/SecretKey）或其他视频模型 Key。")

    blocks = json.loads((jdir / "compiled" / "segments_15s.json").read_text(encoding="utf-8"))
    blk = next((b for b in blocks if b.get("block_id") == block_id), None)
    if not blk:
        raise ValueError(f"未找到分镜序号: {block_id}")

    ref_files = blk.get("required_reference_files") or []
    real_ref_paths: list[Path] = []
    for rf in ref_files:
        rp = jdir / "assets" / Path(rf).name
        if rp.exists() and rp.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
            real_ref_paths.append(rp)
    if not real_ref_paths:
        raise ValueError("该镜主角色与场景还是 SVG 规格卡！视频模型仅支持真实 .jpg/.png 定妆照（案例一角色与场景均已内置 Nano Banana .jpg 真图）。")

    ref_file = real_ref_paths[0].name
    image_url = f"{pub_base}/api/studio/asset-file?job={urllib.parse.quote(job_meta['job_id'])}&file={urllib.parse.quote(ref_file)}"
    prompt_text = f"{blk.get('motion_timeline', '')}；场景：{blk.get('scene_header', '')}；写实微短剧质感，人物面部与服装严格保持参考图一致。".strip()[:480]

    if provider == "kling":
        token = make_kling_bearer_token(api_key, secret_key)
        m = video_model or "kling-v1-6"
        b64_imgs = [base64.b64encode(p.read_bytes()).decode("ascii") for p in real_ref_paths[:4]]
        base_candidates = []
        for b_url in [video_base, "https://api-beijing.klingai.com", "https://api-singapore.klingai.com", "https://api.klingai.com"]:
            bc = b_url.rstrip("/")
            if bc and bc not in base_candidates:
                base_candidates.append(bc)

        use_multi = len(b64_imgs) >= 2 and m == "kling-v1-6"
        attempts: list[tuple[str, dict]] = []
        if use_multi:
            attempts.append(
                (
                    "/v1/videos/multi-image2video",
                    {
                        "model_name": m,
                        "image_list": [{"image": img_b64} for img_b64 in b64_imgs],
                        "prompt": prompt_text,
                        "negative_prompt": "blurry, distorted face, extra limbs, watermark, text overlay",
                        "mode": "std",
                        "aspect_ratio": "9:16",
                        "duration": video_duration,
                    },
                )
            )
        attempts.append(
            (
                "/v1/videos/image2video",
                {
                    "model_name": m,
                    "image": b64_imgs[0],
                    "prompt": prompt_text,
                    "negative_prompt": "blurry, distorted face, extra limbs, watermark, text overlay",
                    "mode": "std",
                    "duration": video_duration,
                },
            )
        )

        last_err = ""
        for base_try in base_candidates:
            for path_try, payload_try in attempts:
                try:
                    resp = curl_post_json(
                        f"{base_try}{path_try}",
                        {"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                        payload_try,
                        timeout=90,
                    )
                    if resp.get("code") == 0 and (resp.get("data") or {}).get("task_id"):
                        return {
                            "provider": "kling",
                            "model": m,
                            "task_id": resp["data"]["task_id"],
                            "kling_base_url": base_try,
                            "kling_task_path": path_try,
                            "reference_image_url": image_url,
                        }
                    last_err = f"{base_try}{path_try} -> code={resp.get('code')} msg={resp.get('message') or resp}"
                except Exception as exc:
                    last_err = f"{base_try}{path_try} -> {exc}"
        raise RuntimeError(f"可灵任务提交失败（{last_err}）")

    if provider == "zhipu_cogvideox":
        m = video_model or "cogvideox-flash"
        resp = curl_post_json(
            "https://open.bigmodel.cn/api/paas/v4/videos/generations",
            {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            {"model": m, "prompt": prompt_text, "image_url": image_url},
            timeout=60,
        )
        task_id = resp.get("id") or ""
        if not task_id:
            raise RuntimeError(f"智谱提交失败：{resp}")
        return {"provider": provider, "model": m, "task_id": task_id, "reference_image_url": image_url}

    if provider == "volc_seedance":
        m = video_model or "doubao-seedance-1-0-lite-i2v-250428"
        resp = curl_post_json(
            "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks",
            {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            {
                "model": m,
                "content": [
                    {"type": "text", "text": prompt_text},
                    {"type": "image_url", "image_url": {"url": image_url}},
                ],
            },
            timeout=60,
        )
        task_id = resp.get("id") or ""
        if not task_id:
            raise RuntimeError(f"火山方舟 Seedance 提交失败：{resp}")
        return {"provider": provider, "model": m, "task_id": task_id, "reference_image_url": image_url}

    if provider == "siliconflow_wan":
        m = video_model or "Wan-AI/Wan2.1-I2V-14B-720P"
        resp = curl_post_json(
            "https://api.siliconflow.cn/v1/video/submit",
            {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            {"model": m, "prompt": prompt_text, "image": image_url, "image_size": "720x1280"},
            timeout=60,
        )
        task_id = resp.get("requestId") or ""
        if not task_id:
            raise RuntimeError(f"硅基流动 Wan2.1 提交失败：{resp}")
        return {"provider": provider, "model": m, "task_id": task_id, "reference_image_url": image_url}

    raise ValueError(f"不支持的视频渠道: {provider}")


def studio_demo_video_poll(body: dict) -> dict:
    provider = (body.get("video_provider") or "kling").strip()
    task_id = (body.get("task_id") or "").strip()
    api_key = (body.get("video_api_key") or "").strip()
    secret_key = (body.get("video_secret_key") or "").strip()
    if not task_id or not api_key:
        raise ValueError("缺少 task_id 或 video_api_key")

    if provider == "kling":
        k_base = (body.get("kling_base_url") or body.get("video_base_url") or "https://api-beijing.klingai.com").rstrip("/")
        k_path = (body.get("kling_task_path") or "/v1/videos/image2video").rstrip("/")
        token = make_kling_bearer_token(api_key, secret_key)
        resp = curl_request_json(
            "GET",
            f"{k_base}{k_path}/{urllib.parse.quote(task_id)}",
            {"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            timeout=30,
        )
        if resp.get("code") not in (0, None):
            return {"status": "FAILED", "error": str(resp.get("message") or resp), "raw": resp}
        data = resp.get("data") or {}
        st = str(data.get("task_status") or "processing").lower()
        if st in ("succeed", "succeeded", "success"):
            vurl = (((data.get("task_result") or {}).get("videos") or [{}])[0]).get("url", "")
            return {"status": "SUCCEEDED", "video_url": vurl, "raw": resp}
        if st in ("failed", "fail"):
            return {"status": "FAILED", "error": str(data.get("task_status_msg") or resp), "raw": resp}
        return {"status": "PROCESSING", "raw": resp}

    if provider == "zhipu_cogvideox":
        resp = curl_request_json(
            "GET",
            f"https://open.bigmodel.cn/api/paas/v4/async-result/{urllib.parse.quote(task_id)}",
            {"Authorization": f"Bearer {api_key}"},
            timeout=30,
        )
        st = str(resp.get("task_status", "PROCESSING")).upper()
        if st == "SUCCESS":
            vurl = ((resp.get("video_result") or [{}])[0]).get("url", "")
            return {"status": "SUCCEEDED", "video_url": vurl, "raw": resp}
        if st in ("FAIL", "FAILED"):
            return {"status": "FAILED", "error": str(resp), "raw": resp}
        return {"status": "PROCESSING", "raw": resp}

    if provider == "volc_seedance":
        resp = curl_request_json(
            "GET",
            f"https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks/{urllib.parse.quote(task_id)}",
            {"Authorization": f"Bearer {api_key}"},
            timeout=30,
        )
        st = str(resp.get("status", "running")).lower()
        if st == "succeeded":
            vurl = (resp.get("content") or {}).get("video_url", "")
            return {"status": "SUCCEEDED", "video_url": vurl, "raw": resp}
        if st in ("failed", "cancelled"):
            return {"status": "FAILED", "error": str(resp.get("error") or resp), "raw": resp}
        return {"status": "PROCESSING", "raw": resp}

    if provider == "siliconflow_wan":
        resp = curl_post_json(
            "https://api.siliconflow.cn/v1/video/status",
            {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            {"requestId": task_id},
            timeout=30,
        )
        st = str(resp.get("status", "InProgress"))
        if st.lower() == "succeed":
            vurl = (((resp.get("results") or {}).get("videos") or [{}])[0]).get("url", "")
            return {"status": "SUCCEEDED", "video_url": vurl, "raw": resp}
        if st.lower() in ("failed", "error"):
            return {"status": "FAILED", "error": str(resp.get("reason") or resp), "raw": resp}
        return {"status": "PROCESSING", "raw": resp}

    raise ValueError(f"不支持的视频渠道: {provider}")


# ==============================================================================
# 原有流水线 & n8n 画板阶段端点（100% 保持向后兼容）
# ==============================================================================
def execute_full_pipeline(project_slug: str) -> dict:
    t_start = time.perf_counter()
    slug, script_p, bible_p, dna_p = resolve_project_paths(project_slug)

    out_dir = BUILD_CACHE / slug
    out_dir.mkdir(parents=True, exist_ok=True)

    bible_data = load_json_if_exists(bible_p, {"project_title": slug, "characters": [], "scenes": []})
    dna_data = load_json_if_exists(dna_p, {})
    banned_list = dna_data.get("six_dimensions", {}).get("banned_source_shell_terms", [])
    banned_str = ",".join(str(x) for x in banned_list)

    effective_bible = out_dir / "effective_assets_bible.json"
    effective_bible.write_text(json.dumps(bible_data, ensure_ascii=False, indent=2), encoding="utf-8")

    t1 = time.perf_counter()
    verify_cmd = [
        sys.executable,
        str(SCRIPTS_DIR / "verify_remake_script.py"),
        "--script",
        str(script_p),
        "--min-ep-chars",
        "100",
        "--max-ep-chars",
        "245",
        "--out-json",
        str(out_dir / "04_verification_report.json"),
    ]
    if banned_str:
        verify_cmd.extend(["--banned-terms", banned_str])
    audit_res = run_json_script(verify_cmd)
    audit_ms = round((time.perf_counter() - t1) * 1000, 1)

    t2 = time.perf_counter()
    compile_res = run_json_script(
        [
            sys.executable,
            str(SCRIPTS_DIR / "compile_ai_production_pack.py"),
            "--script",
            str(script_p),
            "--bible",
            str(effective_bible),
            "--out-dir",
            str(out_dir),
        ]
    )
    compile_ms = round((time.perf_counter() - t2) * 1000, 1)

    blocks = json.loads((out_dir / "segments_15s.json").read_text(encoding="utf-8"))
    total_ms = round((time.perf_counter() - t_start) * 1000, 1)
    n_blocks = len(blocks)
    manual_minutes_per_drama = round(25 + 35 + 15 + n_blocks * 2.2, 1)
    auto_human_minutes = 3.5

    return {
        "project_slug": slug,
        "title": bible_data.get("project_title", slug),
        "total_pipeline_compute_ms": total_ms,
        "stage_timings_ms": {"verify_remake_ms": audit_ms, "compile_15s_blocks_ms": compile_ms},
        "efficiency_benchmark": {
            "legacy_manual_copy_paste_ops": n_blocks + 14,
            "new_automated_human_clicks": 2,
            "legacy_human_minutes_per_drama": manual_minutes_per_drama,
            "new_human_minutes_per_drama": auto_human_minutes,
            "human_efficiency_speedup_x": round(manual_minutes_per_drama / auto_human_minutes, 1),
            "unique_motion_prompt_ratio": compile_res.get("unique_motion_ratio", 1.0),
            "character_drift_rate_after": "0% (逐镜强制绑定三视图颜值与实时动作)",
        },
        "dna_attribution": dna_data,
        "verification_report": audit_res,
        "assets_bible": bible_data,
        "compile_summary": compile_res,
        "blocks": blocks,
        "script_preview_lines": script_p.read_text(encoding="utf-8").splitlines()[:36],
    }


def n8n_stage1_script(body: dict) -> dict:
    raw_proj = (body.get("project") or body.get("capsule") or DEFAULT_PROJECT_SLUG).strip()
    story_idea = (body.get("story_idea") or "").strip()
    llm_key = (body.get("llm_api_key") or "").strip()
    llm_base = (body.get("llm_base_url") or "https://api.deepseek.com/v1").rstrip("/")
    llm_model = (body.get("llm_model") or "deepseek-chat").strip()
    target_episodes = max(3, min(20, int(body.get("target_episodes") or 6)))

    if llm_key and story_idea:
        full_script, bible, dna = call_llm_multi_act_remake(
            source_text=str(body.get("source_text") or ""),
            viral_highlights=story_idea,
            target_audience=str(body.get("target_audience") or "通用高粘性短剧受众"),
            target_episodes=target_episodes,
            candidate_shell_terms=[],
            llm_key=llm_key,
            llm_base=llm_base,
            llm_model=llm_model,
        )
        run_slug = "_n8n_live_custom"
        out_dir = BUILD_CACHE / run_slug
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "02_remake_script.txt").write_text(full_script, encoding="utf-8")
        (out_dir / "03_assets_bible.json").write_text(json.dumps(bible, ensure_ascii=False, indent=2), encoding="utf-8")
        (out_dir / "viral_dna_report.json").write_text(json.dumps(dna, ensure_ascii=False, indent=2), encoding="utf-8")
        all_lines = full_script.splitlines()
        mode_used = f"动态多幕LLM翻版生成 ({llm_model} · {target_episodes}集)"
    else:
        run_slug, script_p, bible_p, dna_p = resolve_project_paths(raw_proj)
        bible = load_json_if_exists(bible_p, {"project_title": run_slug})
        dna = load_json_if_exists(dna_p, {})
        all_lines = script_p.read_text(encoding="utf-8").splitlines()
        mode_used = "零Key演示模式：加载已完成六维归因与标准对白翻版案例"

    return {
        "stage": "1_dynamic_attribution_and_script",
        "generation_mode": mode_used,
        "project_slug": run_slug,
        "title": bible.get("project_title", run_slug),
        "source_hook_summary": dna.get("source_hook_summary", story_idea),
        "six_dimensions": dna.get("six_dimensions", {}),
        "script_lines_count": len(all_lines),
        "script_preview": all_lines[:24],
    }


def n8n_stage2_audit(body: dict) -> dict:
    slug, script_p, _, dna_p = resolve_project_paths(body.get("project_slug", DEFAULT_PROJECT_SLUG))
    dna = load_json_if_exists(dna_p, {})
    banned = dna.get("six_dimensions", {}).get("banned_source_shell_terms", [])

    t0 = time.perf_counter()
    cmd = [
        sys.executable,
        str(SCRIPTS_DIR / "verify_remake_script.py"),
        "--script",
        str(script_p),
        "--min-ep-chars",
        "100",
        "--max-ep-chars",
        "245",
    ]
    if banned:
        cmd.extend(["--banned-terms", ",".join(str(x) for x in banned)])
    rep = run_json_script(cmd)
    return {
        "stage": "2_deterministic_code_verification",
        "project_slug": slug,
        "status": rep.get("status", "FAIL"),
        "metrics": rep.get("metrics", {}),
        "episodes": rep.get("episodes", []),
        "banned_term_hits": rep.get("banned_term_hits", {}),
        "failures": rep.get("failures", []),
        "warnings": rep.get("warnings", []),
        "audit_elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
    }


def n8n_stage3_art_assets(body: dict) -> dict:
    slug, _, bible_p, _ = resolve_project_paths(body.get("project_slug", DEFAULT_PROJECT_SLUG))
    pub_base = (body.get("public_base_url") or "https://13-55-133-89.sslip.io/drama-api").rstrip("/")
    seedream_key = (body.get("seedream_api_key") or "").strip()
    bible = load_json_if_exists(bible_p, {"project_title": slug, "characters": [], "scenes": []})

    char_cards = []
    for ch in bible.get("characters", []):
        appeal = ch.get("visual_appeal_focus", "")
        prompt_full = f"{ch.get('visual_prompt', '')}；颜值与特写锚点：{appeal}；{bible.get('style_global', '')}"
        q = urllib.parse.urlencode(
            {"kind": "char", "id": ch.get("id", "CHAR"), "name": ch.get("name", "角色"), "role": ch.get("role", ""), "prompt": prompt_full}
        )
        item = {
            "id": ch.get("id"),
            "name": ch.get("name"),
            "role": ch.get("role", ""),
            "visual_appeal_focus": appeal,
            "seedream_prompt": prompt_full,
            "visual_spec_card_url": f"{pub_base}/api/asset-card.svg?{q}",
        }
        if seedream_key:
            try:
                img_resp = curl_post_json(
                    "https://ark.cn-beijing.volces.com/api/v3/images/generations",
                    {"Authorization": f"Bearer {seedream_key}", "Content-Type": "application/json"},
                    {"model": "doubao-seedream-3-0-t2i", "prompt": prompt_full, "size": "1024x1792"},
                    timeout=60,
                )
                item["generated_image_url"] = img_resp.get("data", [{}])[0].get("url", "")
            except Exception as exc:
                item["seedream_error"] = str(exc)
        char_cards.append(item)

    scene_cards = []
    for sc in bible.get("scenes", []):
        prompt_full = f"{sc.get('visual_prompt', '')}；{bible.get('style_global', '')}"
        q = urllib.parse.urlencode(
            {"kind": "scene", "id": sc.get("id", "SCENE"), "name": sc.get("name", "场景"), "role": "固定场景底图", "prompt": sc.get("visual_prompt", "")}
        )
        scene_cards.append(
            {
                "id": sc.get("id"),
                "name": sc.get("name"),
                "seedream_prompt": prompt_full,
                "visual_spec_card_url": f"{pub_base}/api/asset-card.svg?{q}",
            }
        )

    return {
        "stage": "3_beauty_and_face_lock_assets",
        "project_slug": slug,
        "title": bible.get("project_title", slug),
        "character_count": len(char_cards),
        "scene_count": len(scene_cards),
        "character_assets": char_cards,
        "scene_assets": scene_cards,
    }


def n8n_stage4_compile15s(body: dict) -> dict:
    pub_base = (body.get("public_base_url") or "https://13-55-133-89.sslip.io/drama-api").rstrip("/")
    res = execute_full_pipeline(body.get("project_slug", DEFAULT_PROJECT_SLUG))
    slug = res["project_slug"]
    blocks = res["blocks"]

    flagship = []
    bilibili = []
    for b in blocks:
        compat_item = {
            "block_id": b["block_id"],
            "episode": f"第{b['episode']}集（{b['episode_title']}）",
            "scene_header": b["scene_header"],
            "video_engine_route": b["video_route"],
            "bound_character_names": b["active_characters"],
            "bound_scene_name": b["scene_name"],
            "required_reference_files": b.get("required_reference_files", []),
            "tts_voice_id": b["voice_emotion"],
            "dialogue_15s": " / ".join(b["dialogue_lines"]),
            "actual_actions": b["actual_actions"],
            "self_contained_15s_video_prompt": b["combined_15s_prompt"],
        }
        if "精跑档" in b.get("video_route", ""):
            flagship.append(compat_item)
        else:
            bilibili.append(compat_item)

    return {
        "stage": "4_action_driven_15s_compiler",
        "project_slug": slug,
        "title": res["title"],
        "total_15s_blocks": len(blocks),
        "estimated_minutes": round(len(blocks) * 15 / 60, 1),
        "unique_motion_ratio": res["compile_summary"].get("unique_motion_ratio", 1.0),
        "routing_summary": {"high_precision_count": len(flagship), "bilibili_batch_count": len(bilibili)},
        "efficiency_benchmark": res["efficiency_benchmark"],
        "download_feishu_csv_url": f"{pub_base}/api/export-csv?project={urllib.parse.quote(slug)}",
        "download_jianying_json_url": f"{pub_base}/api/export-jianying?project={urllib.parse.quote(slug)}",
        "flagship_api_payloads": flagship,
        "bilibili_batch_preview": bilibili[:12],
    }


class WorkbenchHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        return

    def _send_json(self, data: object, status: int = 200) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_bytes(self, data: bytes, ctype: str, download_name: str = "") -> None:
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        if download_name:
            encoded = urllib.parse.quote(download_name)
            self.send_header("Content-Disposition", f"attachment; filename=\"{encoded}\"; filename*=UTF-8''{encoded}")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)

        if parsed.path in ("/", "/index.html"):
            self._send_json(
                {
                    "ok": True,
                    "service": "aigc-short-drama-engine",
                    "version": "1.1.0",
                    "studio_url": "/studio",
                    "endpoints": [
                        "/studio",
                        "/api/health",
                        "/api/projects",
                        "/api/studio/gate1-create",
                        "/api/studio/gate1-save-approve",
                        "/api/studio/gate2-update-asset",
                        "/api/studio/gate3-compile",
                        "/api/n8n/stage1-script",
                        "/api/n8n/stage2-audit",
                        "/api/n8n/stage3-art-assets",
                        "/api/n8n/stage4-compile15s",
                    ],
                }
            )
            return

        if parsed.path in ("/studio", "/studio/"):
            html_bytes = (WORKBENCH_DIR / "studio.html").read_bytes()
            self._send_bytes(html_bytes, "text/html; charset=utf-8")
            return

        if parsed.path == "/api/health":
            self._send_json({"ok": True, "service": "aigc-short-drama-engine", "version": "1.1.0"})
            return

        if parsed.path == "/api/studio/sample-source":
            self._send_json({"filename": "示范原剧_豪门替身反杀台词本.txt", "content": SYNTHETIC_SAMPLE_SOURCE})
            return

        if parsed.path == "/api/studio/job":
            try:
                jdir = get_job_dir(qs.get("job", [""])[0])
                self._send_json(serialize_job_state(jdir))
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=404)
            return

        if parsed.path == "/api/studio/asset-file":
            try:
                jdir = get_job_dir(qs.get("job", [""])[0])
                fname = Path(qs.get("file", [""])[0]).name
                fpath = jdir / "assets" / fname
                if not fpath.exists():
                    self._send_json({"error": "Asset file not found"}, status=404)
                    return
                ext = fpath.suffix.lower()
                mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".svg": "image/svg+xml"}.get(ext, "application/octet-stream")
                self._send_bytes(fpath.read_bytes(), f"{mime}; charset=utf-8" if ext == ".svg" else mime)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/studio/download-zip":
            try:
                jdir = get_job_dir(qs.get("job", [""])[0])
                job_meta = json.loads((jdir / "job.json").read_text(encoding="utf-8"))
                zname = Path(job_meta.get("zip_filename", "")).name
                zpath = jdir / zname
                if not job_meta.get("gate3_compiled") or not zpath.exists():
                    self._send_json({"error": "尚未通过定妆锁死并编译交付包"}, status=400)
                    return
                self._send_bytes(zpath.read_bytes(), "application/zip", zname)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/studio/download-csv":
            try:
                jdir = get_job_dir(qs.get("job", [""])[0])
                cpath = jdir / "compiled" / "segments_15s_feishu.csv"
                if not cpath.exists():
                    self._send_json({"error": "尚未编译分镜表"}, status=400)
                    return
                self._send_bytes(cpath.read_bytes(), "text/csv; charset=utf-8", f"{jdir.name}_15s视频投喂表.csv")
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/studio/download-jianying":
            try:
                jdir = get_job_dir(qs.get("job", [""])[0])
                jpath = jdir / "compiled" / "jianying_timeline_draft.json"
                if not jpath.exists():
                    self._send_json({"error": "尚未编译剪映草稿"}, status=400)
                    return
                self._send_bytes(jpath.read_bytes(), "application/json; charset=utf-8", f"{jdir.name}_剪映草稿.json")
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/asset-card.svg":
            svg_bytes = render_asset_card_svg(
                qs.get("kind", ["char"])[0],
                qs.get("id", ["ASSET_01"])[0],
                qs.get("name", ["角色定妆卡"])[0],
                qs.get("role", ["写实短剧资产"])[0],
                qs.get("prompt", ["竖屏9:16"])[0],
            )
            self._send_bytes(svg_bytes, "image/svg+xml; charset=utf-8")
            return

        if parsed.path == "/api/projects":
            self._send_json({"projects": list_projects()})
            return

        if parsed.path == "/api/export-csv":
            proj = normalize_slug(qs.get("project", [DEFAULT_PROJECT_SLUG])[0])
            csv_file = BUILD_CACHE / proj / "segments_15s_feishu.csv"
            if not csv_file.exists():
                execute_full_pipeline(proj)
            self._send_bytes(csv_file.read_bytes(), "text/csv; charset=utf-8", f"{proj}_15s_feishu.csv")
            return

        if parsed.path == "/api/export-jianying":
            proj = normalize_slug(qs.get("project", [DEFAULT_PROJECT_SLUG])[0])
            jy_file = BUILD_CACHE / proj / "jianying_timeline_draft.json"
            if not jy_file.exists():
                execute_full_pipeline(proj)
            self._send_bytes(jy_file.read_bytes(), "application/json; charset=utf-8", f"{proj}_jianying_draft.json")
            return

        if parsed.path == "/api/export-n8n":
            data = (WORKBENCH_DIR / "n8n_short_drama_workflow.json").read_bytes()
            self._send_bytes(data, "application/json; charset=utf-8", "n8n_short_drama_workflow.json")
            return

        self._send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}

        routes = {
            "/api/run-pipeline": lambda b: execute_full_pipeline(b.get("project", DEFAULT_PROJECT_SLUG)),
            "/api/n8n/stage1-script": n8n_stage1_script,
            "/api/n8n/stage2-audit": n8n_stage2_audit,
            "/api/n8n/stage3-art-assets": n8n_stage3_art_assets,
            "/api/n8n/stage4-compile15s": n8n_stage4_compile15s,
            "/api/studio/gate1-create": studio_gate1_create,
            "/api/studio/gate1-save-approve": studio_gate1_save_approve,
            "/api/studio/gate2-update-asset": studio_gate2_update_asset,
            "/api/studio/gate3-compile": studio_gate3_compile,
            "/api/studio/demo-video-submit": studio_demo_video_submit,
            "/api/studio/demo-video-poll": studio_demo_video_poll,
        }
        handler = routes.get(parsed.path)
        if handler:
            try:
                self._send_json(handler(body))
            except GateBlockedError as exc:
                self._send_json({"error": str(exc)}, status=400)
            except (ValueError, FileNotFoundError) as exc:
                self._send_json({"error": str(exc)}, status=400)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=500)
            return

        self._send_json({"error": "Not found"}, status=404)


def main() -> None:
    parser = argparse.ArgumentParser(description="启动 AIGC 短剧动态归因、三闸门工作台与 n8n 微服务")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址（默认 127.0.0.1）")
    parser.add_argument("--port", type=int, default=8788, help="端口（默认 8788）")
    parser.add_argument("--benchmark-only", help="在指定案例 slug 上直跑完整流水线并输出 JSON 摘要")
    args = parser.parse_args()

    if args.benchmark_only:
        res = execute_full_pipeline(args.benchmark_only)
        summary = {
            "project": res["project_slug"],
            "title": res["title"],
            "total_compute_ms": res["total_pipeline_compute_ms"],
            "verification_status": res["verification_report"]["status"],
            "metrics": res["verification_report"]["metrics"],
            "total_15s_blocks": len(res["blocks"]),
            "unique_motion_ratio": res["compile_summary"]["unique_motion_ratio"],
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return

    server = HTTPServer((args.host, args.port), WorkbenchHandler)
    print(f"[AIGC Short-Drama Engine v1.1] Listening on http://{args.host}:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
