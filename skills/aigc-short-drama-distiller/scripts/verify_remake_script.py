#!/usr/bin/env python3
"""
翻版剧本真代码硬核质检器 (verify_remake_script.py)

彻底取代“凑关键词假打分”，对翻版标准影视对白剧本执行 5 项硬核真代码门禁检查：
1. 标准影视对白格式校验：（地点·时间） + 角色名：（单一可拍动作）“台词” + 集首/集终闭合
2. 「反八字顺口溜」铁律门禁：拦截无角色名裸句堆砌及连续 >=10 句等长快板/顺口溜
3. 可拍动作质量门禁：拦截不可拍心理虚词（“心里难过/暗自庆幸”）及多动作连塞（“先…然后…最后…”）
4. 纯台词体量、均句长与分集边界校验：只统计“”内纯口语字，严卡每集字数区间与均句长（防注水/防换长句）
5. 2026 反洗稿（4-gram查重 + 滑窗查重 + 防1:1结构同构相关性检测）与广电红线校验
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from analyze_source_drama import analyze_source_file

AIGC_LABEL_RE = re.compile(
    r"(AI\s*辅助(?:创作|生成)|AI\s*生成|AI\s*创作|AIGC\s*生成|人工智能(?:辅助)?生成)",
    re.IGNORECASE,
)
EP_START_RE = re.compile(r"^【\s*第\s*(\d+)\s*集(?:[：:]([^】]*))?\s*】$")
EP_END_RE = re.compile(r"^（\s*第\s*(\d+)\s*集终\s*）$")
SCENE_LINE_RE = re.compile(r"^（([^）]+)）$")

# 标准回合：角色名（可选内心OS）：（单一可拍动作）“台词”  或 同一角色连续发言：（接）（动作）“台词”
TURN_RE = re.compile(
    r"^([^\s：:（）()\[\]【】]{1,12}(?:（内心OS）|（OS）)?)[：:]\s*"
    r"（([^）]*)）\s*“([^”]*)”\s*$"
)
CONT_TURN_RE = re.compile(
    r"^（接）\s*（([^）]*)）\s*“([^”]*)”\s*$"
)

# 不可拍的纯心理虚词（AI视频模型无法直接渲染“心里很难过”，必须转化为外显动作/表情）
UNSHOOTABLE_MENTAL_RE = re.compile(
    r"(心里难过|心中暗想|十分伤心|非常愤怒|暗自庆幸|百感交集|内心挣扎|感到委屈|"
    r"觉得好笑|暗暗发誓|心如刀割|懊悔不已|暗想|心中一紧|心里明白|满心欢喜)"
)

# 多动作连续堆砌连接词（一回合只许一个主要可拍动作）
MULTI_ACTION_RE = re.compile(r"(先.+然后.+最后|先.+接着.+又|先.+再.+最后)")

HIGH_RISK_NRTA = [
    (
        "unmitigated_vigilante_kill",
        r"(私下把.{0,6}弄死|悄悄沉江|灭口处理|亲手宰了.{0,4}报仇)",
        "命中私刑致死/法外灭口表述，违反 2026 微短剧法治导向红线。",
    ),
    (
        "glorified_suicide_redline",
        r"(一死百了才解脱|跳下去就能赢他们|用自杀让他们后悔一辈子)",
        "命中美化自杀/以死报复诱导表述，触发审核一票否决红线。",
    ),
    (
        "celebrity_likeness_redline",
        r"(参考某明星|按.{1,4}明星的脸|克隆.{1,6}原声|完全复刻真人演员)",
        "命中真人明星肖像/声音克隆表述，违反 2026 肖像版权治理红线。",
    ),
]

CJK_ALNUM_RE = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")
CJK_ONLY_RE = re.compile(r"[\u4e00-\u9fff]+")


def cjk_len(s: str) -> int:
    return len(CJK_ALNUM_RE.findall(s))


def normalize_cjk(text: str) -> str:
    return "".join(CJK_ONLY_RE.findall(text))


def char_ngrams(cjk: str, n: int = 4) -> Set[str]:
    if len(cjk) < n:
        return set()
    return {cjk[i : i + n] for i in range(len(cjk) - n + 1)}


def max_window_overlap(cand_cjk: str, ref_ngrams: Set[str], window_chars: int = 180, step: int = 60) -> Dict[str, object]:
    if not cand_cjk or not ref_ngrams:
        return {"max_ratio": 0.0, "worst_snippet": ""}
    if len(cand_cjk) <= window_chars:
        ngs = char_ngrams(cand_cjk, 4)
        hits = len(ngs & ref_ngrams)
        return {"max_ratio": round(hits / max(1, len(ngs)), 4), "worst_snippet": cand_cjk[:60]}
    worst_ratio = 0.0
    worst_snippet = ""
    for i in range(0, len(cand_cjk) - window_chars + 1, step):
        chunk = cand_cjk[i : i + window_chars]
        ngs = char_ngrams(chunk, 4)
        if not ngs:
            continue
        ratio = len(ngs & ref_ngrams) / len(ngs)
        if ratio > worst_ratio:
            worst_ratio = ratio
            worst_snippet = chunk[:60]
    return {"max_ratio": round(worst_ratio, 4), "worst_snippet": worst_snippet}


def pearson_corr(xs: List[float], ys: List[float]) -> Optional[float]:
    if len(xs) != len(ys) or len(xs) < 4:
        return None
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if dx == 0 or dy == 0:
        return None
    return round(num / (dx * dy), 4)


def verify_script(
    script_path: Path,
    source_path: Optional[Path] = None,
    banned_terms: Optional[List[str]] = None,
    min_ep_chars: int = 110,
    max_ep_chars: int = 240,
) -> Dict[str, object]:
    raw_text = script_path.read_text(encoding="utf-8", errors="replace")
    lines = raw_text.splitlines()

    failures: List[str] = []
    warnings: List[str] = []

    if not AIGC_LABEL_RE.search(raw_text):
        failures.append("缺少强制『【AI辅助创作声明】』标识。")

    # 1. 逐行格式解析 + 顺口溜监测 + 动作质量校验 + 分集体量统计
    episodes: Dict[int, Dict[str, object]] = {}
    current_ep: Optional[int] = None
    last_speaker: Optional[str] = None
    has_scene_in_ep: Dict[int, bool] = {}

    naked_lines: List[int] = []
    bad_format_lines: List[str] = []
    mental_action_hits: List[str] = []
    multi_action_hits: List[str] = []
    long_action_hits: List[str] = []
    long_scene_hits: List[str] = []

    all_turns: List[Dict[str, object]] = []
    sentence_lengths: List[int] = []

    for idx, raw in enumerate(lines, start=1):
        ln = raw.strip()
        if not ln:
            continue
        if ln.startswith("【AI辅助创作声明】"):
            continue
        if ln.startswith("#"):
            # 允许前置标题，但正文中不推荐过多 Markdown 标题
            continue

        m_ep_s = EP_START_RE.match(ln)
        if m_ep_s:
            current_ep = int(m_ep_s.group(1))
            if current_ep not in episodes:
                episodes[current_ep] = {
                    "episode": current_ep,
                    "title": (m_ep_s.group(2) or "").strip(),
                    "turns": 0,
                    "spoken_chars": 0,
                    "closed": False,
                    "last_spoken_text": "",
                    "last_line_no": idx,
                }
            last_speaker = None
            continue

        m_ep_e = EP_END_RE.match(ln)
        if m_ep_e:
            ep_no = int(m_ep_e.group(1))
            if ep_no in episodes:
                episodes[ep_no]["closed"] = True
            last_speaker = None
            continue

        m_cont = CONT_TURN_RE.match(ln)
        m_turn = TURN_RE.match(ln)
        if m_turn or m_cont:
            if m_turn:
                speaker_raw = m_turn.group(1).strip()
                action_cue = m_turn.group(2).strip()
                spoken_text = m_turn.group(3).strip()
                last_speaker = speaker_raw
            else:
                speaker_raw = last_speaker or "连续角色"
                action_cue = m_cont.group(1).strip()  # type: ignore[union-attr]
                spoken_text = m_cont.group(2).strip()  # type: ignore[union-attr]

            if not action_cue:
                bad_format_lines.append(f"第{idx}行：括号内动作描写为空，AI生视频缺少表演指令。")
            else:
                if len(action_cue) > 22:
                    long_action_hits.append(f"第{idx}行：动作描述超过22字({len(action_cue)}字)：（{action_cue}）")
                m_mental = UNSHOOTABLE_MENTAL_RE.search(action_cue)
                if m_mental:
                    mental_action_hits.append(f"第{idx}行：不可拍心理虚词『{m_mental.group(1)}』，请改为眼神/手部等可拍动作。")
                m_multi = MULTI_ACTION_RE.search(action_cue)
                if m_multi:
                    multi_action_hits.append(f"第{idx}行：单回合堆砌多个先后动作『{m_multi.group(1)}』，请拆为一回合一动作。")

            if "“" in spoken_text or "”" in spoken_text:
                bad_format_lines.append(f"第{idx}行：单行内疑似嵌套多个引号，请拆成独立回合。")

            chars = cjk_len(spoken_text)
            if chars == 0:
                bad_format_lines.append(f"第{idx}行：双引号内纯台词为空。")
                continue

            # 按句末标点切分句子统计均句长
            parts = [p.strip() for p in re.split(r"[。！？!?；;]+", spoken_text) if cjk_len(p) > 0]
            if not parts:
                parts = [spoken_text]
            for p in parts:
                sentence_lengths.append(cjk_len(p))

            all_turns.append(
                {
                    "line": idx,
                    "episode": current_ep,
                    "speaker": speaker_raw,
                    "action": action_cue,
                    "text": spoken_text,
                    "chars": chars,
                }
            )
            if current_ep is not None and current_ep in episodes:
                episodes[current_ep]["turns"] = int(episodes[current_ep]["turns"]) + 1
                episodes[current_ep]["spoken_chars"] = int(episodes[current_ep]["spoken_chars"]) + chars
                episodes[current_ep]["last_spoken_text"] = spoken_text
                episodes[current_ep]["last_line_no"] = idx
            continue

        m_scene = SCENE_LINE_RE.match(ln)
        if m_scene and "：" not in ln and ":" not in ln and "“" not in ln:
            scene_txt = m_scene.group(1).strip()
            if len(scene_txt) > 16:
                long_scene_hits.append(f"第{idx}行：场景行超过16字({len(scene_txt)}字)：（{scene_txt}）")
            if current_ep is not None:
                has_scene_in_ep[current_ep] = True
            last_speaker = None
            continue

        # 未匹配到标准场景/集标记/对白行的其它非空行：判断是否裸句或格式损坏
        if "：" in ln or ":" in ln or "“" in ln or "”" in ln:
            bad_format_lines.append(f"第{idx}行：不符合『角色名：（动作）“台词”』四段式：{ln[:40]}")
        else:
            naked_lines.append(idx)

    # 汇总格式错误
    if not episodes:
        failures.append("未检测到任何『【第X集：...】』分集标题。")
    if len(naked_lines) >= 5:
        failures.append(f"检测到 {len(naked_lines)} 行无角色名的裸句台词（疑似顺口溜/散文旁白），首处见第 {naked_lines[:5]} 行。")
    elif naked_lines:
        warnings.append(f"存在少量未按标准格式书写的裸行：第 {naked_lines} 行。")

    if bad_format_lines:
        failures.extend(bad_format_lines[:10])
    if mental_action_hits:
        failures.extend(mental_action_hits[:10])
    if multi_action_hits:
        failures.extend(multi_action_hits[:8])
    if long_action_hits:
        warnings.extend(long_action_hits[:8])
    if long_scene_hits:
        warnings.extend(long_scene_hits[:6])

    # 2. 「反八字顺口溜」铁律监测：检测连续 >=10 个句子/回合是否落入极度整齐的 6-9 字快板节奏
    doggerel_windows: List[str] = []
    if len(all_turns) >= 10:
        turn_lens = [int(t["chars"]) for t in all_turns]
        for i in range(len(turn_lens) - 9):
            win = turn_lens[i : i + 10]
            avg_w = sum(win) / 10.0
            sd_w = statistics.pstdev(win)
            if 5.5 <= avg_w <= 9.5 and sd_w < 1.15:
                doggerel_windows.append(f"第{all_turns[i]['line']}~{all_turns[i+9]['line']}行（连续10句均长{avg_w:.1f}字、标准差{sd_w:.2f}）")
                break
    if doggerel_windows:
        failures.append(f"触发【反八字顺口溜铁律】拦截：{doggerel_windows[0]}，台词节奏过于机械像快板/打油诗！")

    # 3. 纯台词体量、均句长与分集切点校验
    total_spoken_chars = sum(int(t["chars"]) for t in all_turns)
    mean_sent_len = round(sum(sentence_lengths) / max(1, len(sentence_lengths)), 2) if sentence_lengths else 0.0
    if total_spoken_chars < 300:
        failures.append(f"双引号内纯口语台词总量过低（{total_spoken_chars} 字 < 300 字）。")
    if sentence_lengths and not (6.5 <= mean_sent_len <= 16.5):
        failures.append(f"全剧口语均句长 {mean_sent_len} 字不在自然对白区间 [6.5, 16.5]（过短像顺口溜，过长像书面论文）。")

    ep_list: List[Dict[str, object]] = []
    for ep_no in sorted(episodes.keys()):
        ep_info = episodes[ep_no]
        sc = int(ep_info["spoken_chars"])
        ep_list.append(
            {
                "episode": ep_no,
                "title": ep_info["title"],
                "turns": ep_info["turns"],
                "spoken_chars": sc,
                "closed": ep_info["closed"],
            }
        )
        if not ep_info["closed"]:
            failures.append(f"第 {ep_no} 集缺少结尾标记『（第{ep_no}集终）』。")
        if not has_scene_in_ep.get(ep_no, False):
            failures.append(f"第 {ep_no} 集缺少场景行『（地点·时间）』。")
        if sc < min_ep_chars:
            failures.append(f"第 {ep_no} 集纯台词仅 {sc} 字，低于下限 {min_ep_chars} 字（碎片集/内容缩水）。")
        elif sc > max_ep_chars:
            failures.append(f"第 {ep_no} 集纯台词 {sc} 字，超出上限 {max_ep_chars} 字（单集超载影响节奏）。")
        last_spoken = str(ep_info["last_spoken_text"])
        if last_spoken and last_spoken[-1] not in ("。", "！", "？", "!", "?", "…"):
            failures.append(f"第 {ep_no} 集第 {ep_info['last_line_no']} 行末尾疑似切断在半句内：『{last_spoken[-15:]}』")

    # 4. 广电 2026 合规红线与禁用原剧专有词校验
    for code, pat, msg in HIGH_RISK_NRTA:
        if re.search(pat, raw_text):
            failures.append(f"[{code}] {msg}")

    banned_hits: Dict[str, List[int]] = {}
    for term in (banned_terms or []):
        t = term.strip()
        if not t:
            continue
        hit_lines = [i + 1 for i, l in enumerate(lines) if t in l]
        if hit_lines:
            banned_hits[t] = hit_lines[:8]
            failures.append(f"检测到原剧禁碰外壳词残留『{t}』，出现在第 {hit_lines[:5]} 行。")

    # 5. 若传入原剧 TXT：4-gram 查重 + 滑窗局部查重 + 防 1:1 逐集字数同构克隆检测
    source_audit: Optional[Dict[str, object]] = None
    if source_path and source_path.exists():
        cand_cjk = normalize_cjk("".join(str(t["text"]) for t in all_turns))
        cand_4 = char_ngrams(cand_cjk, 4)

        src_text = source_path.read_text(encoding="utf-8", errors="replace")
        src_cjk = normalize_cjk(src_text)
        src_4 = char_ngrams(src_cjk, 4)

        union_sz = len(cand_4 | src_4) or 1
        jacc = round(len(cand_4 & src_4) / union_sz, 4)
        win_chk = max_window_overlap(cand_cjk, src_4, window_chars=180, step=60)

        if jacc >= 0.03:
            failures.append(f"全局 4-gram 查重 Jaccard={jacc} (>= 0.03 红线)，与原剧文本高度雷同！")
        if float(win_chk["max_ratio"]) >= 0.12:
            failures.append(
                f"180字局部滑窗最大重合率={win_chk['max_ratio']} (>= 0.12 红线)，疑似逐段换词洗稿，片段：{win_chk['worst_snippet']}"
            )

        src_metrics = analyze_source_file(source_path)
        src_ep_map: Dict[str, int] = src_metrics.get("episode_char_counts", {})  # type: ignore[assignment]
        ep_corr: Optional[float] = None
        if len(src_ep_map) >= 4 and len(src_ep_map) == len(ep_list):
            src_vec = [float(src_ep_map[k]) for k in sorted(src_ep_map.keys(), key=lambda x: int(x))]
            remake_vec = [float(e["spoken_chars"]) for e in ep_list]
            ep_corr = pearson_corr(src_vec, remake_vec)
            if ep_corr is not None and ep_corr > 0.92:
                failures.append(
                    f"触发【防 1:1 同构换皮】警告：翻版各集字数曲线与原剧皮尔逊相关性高达 r={ep_corr} (>0.92)，请打散重组节拍！"
                )

        source_audit = {
            "source_file": source_path.name,
            "global_4gram_jaccard": jacc,
            "max_180c_window_overlap": win_chk["max_ratio"],
            "episode_length_correlation": ep_corr,
        }

    status = "PASS" if not failures else "FAIL"
    return {
        "status": status,
        "script_file": script_path.name,
        "metrics": {
            "episode_count": len(ep_list),
            "total_turns": len(all_turns),
            "total_spoken_chars": total_spoken_chars,
            "mean_sentence_chars": mean_sent_len,
            "sentence_count": len(sentence_lengths),
        },
        "episodes": ep_list,
        "banned_term_hits": banned_hits,
        "source_anti_plagiarism_audit": source_audit,
        "failures": failures,
        "warnings": warnings,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="翻版剧本真代码硬核质检器")
    parser.add_argument("--script", required=True, help="待质检的翻版标准剧本路径 (.txt)")
    parser.add_argument("--source", help="可选：对照原剧文本路径，用于 4-gram 查重与防 1:1 同构检查")
    parser.add_argument("--banned-terms", default="", help="可选：逗号分隔的原剧禁碰外壳词（人名/标志道具/企业名）")
    parser.add_argument("--min-ep-chars", type=int, default=110, help="单集纯台词字数下限（默认 110）")
    parser.add_argument("--max-ep-chars", type=int, default=240, help="单集纯台词字数上限（默认 240）")
    parser.add_argument("--out-json", help="可选：输出质检 JSON 路径")
    args = parser.parse_args()

    banned = [x.strip() for x in args.banned_terms.split(",") if x.strip()]
    src_p = Path(args.source) if args.source else None
    report = verify_script(
        script_path=Path(args.script),
        source_path=src_p,
        banned_terms=banned,
        min_ep_chars=args.min_ep_chars,
        max_ep_chars=args.max_ep_chars,
    )
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out_json:
        out_p = Path(args.out_json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(rendered, encoding="utf-8")
    print(rendered)
    if report["status"] != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
