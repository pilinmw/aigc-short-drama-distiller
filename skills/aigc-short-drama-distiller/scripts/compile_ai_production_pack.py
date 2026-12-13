#!/usr/bin/env python3
"""
AI颜值锁脸三视图 & 剧情真实动作驱动 15秒分镜编译器 (compile_ai_production_pack.py)

彻底消灭旧版“每段分镜复制同一句复读机运镜词”的缺陷：
1. 严格解析标准对白剧本中的【第X集】、（地点·时间）、角色名：（真实可拍动作）“台词”结构；
2. 按每段约 15 秒口语容量（48–72 字）且严格尊重分集与换场边界切分镜头，绝不跨集/跨场硬拼；
3. 将 `assets_bible.json` 中的【锁脸三视图锚点 + 颜值高光卖点 (`visual_appeal_focus`)】
   与剧本每一回合真实的括号表演动作 (`action_cue`) 动态编排为 0-5秒 / 5-10秒 / 10-15秒连续分镜指令；
4. 自动分流 `精跑档(即梦Seedance/可灵API)` 与 `走量档(B站AI视频直出)`，导出 JSON、飞书 CSV 与剪映草稿。
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
from pathlib import Path
from typing import Dict, List, Optional

EP_START_RE = re.compile(r"^【\s*第\s*(\d+)\s*集(?:[：:]([^】]*))?\s*】$")
EP_END_RE = re.compile(r"^（\s*第\s*\d+\s*集终\s*）$")
SCENE_LINE_RE = re.compile(r"^（([^）]+)）$")
TURN_RE = re.compile(
    r"^([^\s：:（）()\[\]【】]{1,12}(?:（内心OS）|（OS）)?)[：:]\s*"
    r"（([^）]*)）\s*“([^”]*)”\s*$"
)
CONT_TURN_RE = re.compile(r"^（接）\s*（([^）]*)）\s*“([^”]*)”\s*$")
CJK_ALNUM_RE = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")

# 颜值/荷尔蒙与高张力微表情关键词：触发 85mm 近景/面部特写与精跑高精模型分流
CHARISMA_CLOSEUP_RE = re.compile(
    r"(眼神|对视|抬眸|垂眸|俯身|凑近|耳尖|喉结|金丝眼镜|鼻梁|轻笑|冷笑|"
    r"指尖|袖口|擦肩|挡在|护在|推门|撕碎|拍桌|亮出|盯住|僵住|红了眼)"
)


def cjk_len(s: str) -> int:
    return len(CJK_ALNUM_RE.findall(s))


def parse_script_turns(script_text: str) -> List[Dict[str, object]]:
    turns: List[Dict[str, object]] = []
    current_ep = 1
    current_ep_title = "第1集"
    current_scene = "主场景·日"
    last_speaker = "角色"

    for raw in script_text.splitlines():
        ln = raw.strip()
        if not ln or ln.startswith(("【AI辅助", "#")) or EP_END_RE.match(ln):
            continue

        m_ep = EP_START_RE.match(ln)
        if m_ep:
            current_ep = int(m_ep.group(1))
            current_ep_title = (m_ep.group(2) or f"第{current_ep}集").strip()
            continue

        m_turn = TURN_RE.match(ln)
        m_cont = CONT_TURN_RE.match(ln)
        if m_turn or m_cont:
            if m_turn:
                spk_raw = m_turn.group(1).strip()
                is_os = ("内心OS" in spk_raw) or ("（OS）" in spk_raw)
                speaker = re.sub(r"（内心OS）|（OS）", "", spk_raw).strip()
                action_cue = m_turn.group(2).strip()
                spoken = m_turn.group(3).strip()
                last_speaker = speaker
            else:
                speaker = last_speaker
                is_os = False
                action_cue = m_cont.group(1).strip()  # type: ignore[union-attr]
                spoken = m_cont.group(2).strip()  # type: ignore[union-attr]

            chars = cjk_len(spoken)
            if chars > 0:
                turns.append(
                    {
                        "episode": current_ep,
                        "episode_title": current_ep_title,
                        "scene_header": current_scene,
                        "speaker": speaker,
                        "is_os": is_os,
                        "action_cue": action_cue,
                        "spoken_text": spoken,
                        "chars": chars,
                    }
                )
            continue

        m_scene = SCENE_LINE_RE.match(ln)
        if m_scene and "：" not in ln and "“" not in ln:
            current_scene = m_scene.group(1).strip()

    return turns


def match_characters(seg_turns: List[Dict[str, object]], characters: List[Dict[str, object]]) -> List[Dict[str, object]]:
    names_in_seg = {str(t["speaker"]) for t in seg_turns}
    combined_text = " ".join(f"{t['speaker']} {t['action_cue']} {t['spoken_text']}" for t in seg_turns)
    matched: List[Dict[str, object]] = []
    for ch in characters:
        ch_name = str(ch.get("name", ""))
        aliases = [str(a) for a in ch.get("aliases", [ch_name]) if a]
        if ch_name in names_in_seg or any(a in combined_text for a in aliases):
            matched.append(ch)
    if not matched and characters:
        matched.append(characters[0])
    return matched[:4]


def match_scene(scene_header: str, seg_text: str, scenes: List[Dict[str, object]]) -> Optional[Dict[str, object]]:
    if not scenes:
        return None
    best_sc = scenes[0]
    best_score = -1
    clean_header = scene_header.replace("·续", "").replace("・续", "")
    for sc in scenes:
        score = 0
        sc_name = str(sc.get("name", ""))
        if sc_name and (sc_name in clean_header or clean_header.split("·")[0] in sc_name):
            score += 5
        for kw in sc.get("keywords", []):
            if kw and (str(kw) in clean_header or str(kw) in seg_text):
                score += 2
        if score > best_score:
            best_score = score
            best_sc = sc
    return best_sc


def detect_voice_emotion(seg_turns: List[Dict[str, object]]) -> str:
    joined = " ".join(f"{t['action_cue']} {t['spoken_text']}" for t in seg_turns)
    if any(k in joined for k in ("冷笑", "嘲讽", "算账", "别装", "滚", "打脸")):
        return "锋利讥讽/硬气冷幽默"
    if any(k in joined for k in ("耳尖", "俯身", "凑近", "笑", "护", "紧张", "轻声")):
        return "高甜拉扯/微撩暧昧"
    if any(k in joined for k in ("怒", "拍桌", "撕", "报警", "曝光", "红了眼")):
        return "爆发质问/情绪压迫"
    if any(bool(t["is_os"]) for t in seg_turns):
        return "清醒内心OS/冷静克制"
    return "自然生活口语交锋"


def format_beat_action(turn: Dict[str, object], shot_label: str) -> str:
    spk = str(turn["speaker"])
    act = str(turn["action_cue"])
    snippet = str(turn["spoken_text"])[:18]
    os_tag = "（画外音内心OS）" if turn["is_os"] else ""
    return f"{shot_label}，{spk}：{act}{os_tag}，口型/声线配合「{snippet}」"


def build_dynamic_motion_timeline(seg_turns: List[Dict[str, object]], scene_name: str, has_charisma_cue: bool) -> str:
    n = len(seg_turns)
    lead_shot = "85mm人脸高光特写" if has_charisma_cue else f"中景切入【{scene_name}】"
    if n == 1:
        t0 = seg_turns[0]
        parts = [p.strip() for p in re.split(r"[，,。！？!?]+", str(t0["spoken_text"])) if p.strip()]
        p1 = parts[0] if parts else str(t0["spoken_text"])
        p2 = parts[len(parts) // 2] if len(parts) >= 2 else p1
        p3 = parts[-1] if parts else p1
        return (
            f"0-5秒({lead_shot})：{t0['speaker']}{t0['action_cue']}，起势说「{p1}」；"
            f"5-10秒(慢推近至肩上微表情)：镜头顺视线推进，持续定格表情细节「{p2}」；"
            f"10-15秒(眼神/道具卡点定格)：情绪落点停在「{p3}」，留白承接下一镜。"
        )
    if n == 2:
        t0, t1 = seg_turns[0], seg_turns[1]
        mid_shot = "切过肩正反打抓颜值侧颜" if has_charisma_cue else "切对方正反打接戏"
        return (
            f"0-5秒({lead_shot})：{format_beat_action(t0, '入画')}；"
            f"5-10秒({mid_shot})：{format_beat_action(t1, '反打')}；"
            f"10-15秒(双人同框呼吸张力)：镜头微推定格双方眼神僵持/嘴角微弧。"
        )
    t_first = seg_turns[0]
    t_mid = seg_turns[n // 2]
    t_last = seg_turns[-1]
    end_shot = "极近景高光微表情卡点" if has_charisma_cue else "特写卡点留悬念"
    return (
        f"0-5秒({lead_shot})：{format_beat_action(t_first, '开镜起势')}；"
        f"5-10秒(跟拍正反打推进)：{format_beat_action(t_mid, '对手接招')}；"
        f"10-15秒({end_shot})：{format_beat_action(t_last, '末尾定格')}。"
    )


def group_turns_into_15s_blocks(turns: List[Dict[str, object]], target_chars: int = 58, max_chars: int = 76) -> List[List[Dict[str, object]]]:
    blocks: List[List[Dict[str, object]]] = []
    buf: List[Dict[str, object]] = []
    buf_chars = 0

    for t in turns:
        t_chars = int(t["chars"])
        if buf:
            same_ep = t["episode"] == buf[0]["episode"]
            same_sc = t["scene_header"] == buf[0]["scene_header"]
            would_exceed = (buf_chars >= 42 and buf_chars + t_chars > max_chars) or buf_chars >= target_chars
            if not same_ep or not same_sc or would_exceed:
                blocks.append(buf)
                buf = []
                buf_chars = 0
        buf.append(t)
        buf_chars += t_chars

    if buf:
        blocks.append(buf)
    return blocks


def compile_production_pack(script_path: Path, bible_path: Path, out_dir: Path) -> Dict[str, object]:
    script_text = script_path.read_text(encoding="utf-8", errors="replace")
    assets = json.loads(bible_path.read_text(encoding="utf-8"))
    characters = assets.get("characters", [])
    scenes = assets.get("scenes", [])
    style_global = assets.get("style_global", "电影级竖屏9:16实拍短剧质感，精准人物皮肤质感与自然情绪打光")

    turns = parse_script_turns(script_text)
    raw_blocks = group_turns_into_15s_blocks(turns)

    # 计算每集总块数以识别每集收尾高光卡点镜
    ep_block_totals: Dict[int, int] = {}
    for blk in raw_blocks:
        ep = int(blk[0]["episode"])
        ep_block_totals[ep] = ep_block_totals.get(ep, 0) + 1

    ep_seen_idx: Dict[int, int] = {}
    compiled_blocks: List[Dict[str, object]] = []
    high_precision_count = 0

    for idx, blk in enumerate(raw_blocks, start=1):
        ep = int(blk[0]["episode"])
        ep_title = str(blk[0]["episode_title"])
        scene_header = str(blk[0]["scene_header"])
        local_idx = ep_seen_idx.get(ep, 0) + 1
        ep_seen_idx[ep] = local_idx
        is_ep_closing = local_idx == ep_block_totals[ep]

        full_dlg = " ".join(f"{t['speaker']}：“{t['spoken_text']}”" for t in blk)
        actions_summary = " | ".join(f"{t['speaker']}：{t['action_cue']}" for t in blk)
        total_c = sum(int(t["chars"]) for t in blk)

        matched_chars = match_characters(blk, characters)
        matched_sc = match_scene(scene_header, full_dlg, scenes)

        char_ids = [str(c["id"]) for c in matched_chars]
        char_names = [str(c["name"]) for c in matched_chars]
        char_lock_lines = []
        for c in matched_chars:
            appeal = c.get("visual_appeal_focus", "")
            appeal_str = f"；颜值卖点：{appeal}" if appeal else ""
            char_lock_lines.append(f"【{c['name']}({c['id']})】{c['visual_prompt']}{appeal_str}")

        sc_id = str(matched_sc["id"]) if matched_sc else "SCENE_DEFAULT"
        sc_name = str(matched_sc["name"]) if matched_sc else scene_header
        sc_prompt = str(matched_sc["visual_prompt"]) if matched_sc else f"写实场景：{scene_header}"

        def _default_ref_name(aid: str, aname: str, obj: Optional[Dict[str, object]]) -> str:
            if obj and obj.get("locked_image_file"):
                return str(obj["locked_image_file"])
            safe_n = re.sub(r"[\\/:*?\"<>|\s]+", "_", aname or "asset")
            return f"{aid}_{safe_n}.png"

        required_ref_files = [_default_ref_name(str(c["id"]), str(c["name"]), c) for c in matched_chars]
        required_ref_files.append(_default_ref_name(sc_id, sc_name, matched_sc))
        all_locked = all(bool(c.get("approved", False)) for c in matched_chars) and (
            bool(matched_sc.get("approved", False)) if matched_sc else False
        )

        has_charisma_cue = bool(CHARISMA_CLOSEUP_RE.search(actions_summary + " " + full_dlg))
        is_hook_or_climax = (ep <= 3 and local_idx == 1) or is_ep_closing or has_charisma_cue
        video_route = "精跑档(即梦Seedance/可灵API)" if is_hook_or_climax else "走量档(B站AI视频直出)"
        if is_hook_or_climax:
            high_precision_count += 1

        voice_emotion = detect_voice_emotion(blk)
        motion_timeline = build_dynamic_motion_timeline(blk, scene_header, has_charisma_cue)
        combined_prompt = (
            f"【绑定参考图】角色ID={','.join(char_ids)} | 场景底图={sc_id}（{scene_header}）\n"
            f"【锁死角色颜值与服化(防串脸)】{'；'.join(char_lock_lines)}\n"
            f"【锁死场景与氛围光影】{sc_prompt}；{style_global}\n"
            f"【剧情真实动作分镜(0-15秒)】{motion_timeline}"
        )

        compiled_blocks.append(
            {
                "block_id": f"SEG_{idx:03d}",
                "episode": ep,
                "episode_title": ep_title,
                "scene_header": scene_header,
                "duration_sec": 15,
                "dialogue_chars": total_c,
                "video_route": video_route,
                "is_charisma_closeup": has_charisma_cue,
                "active_character_ids": char_ids,
                "active_characters": char_names,
                "scene_id": sc_id,
                "scene_name": sc_name,
                "required_reference_files": required_ref_files,
                "assets_human_locked": all_locked,
                "voice_emotion": voice_emotion,
                "actual_actions": actions_summary,
                "dialogue_lines": [f"{t['speaker']}{'（内心OS）' if t['is_os'] else ''}：“{t['spoken_text']}”" for t in blk],
                "motion_timeline": motion_timeline,
                "combined_15s_prompt": combined_prompt,
            }
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    seg_json_p = out_dir / "segments_15s.json"
    feishu_csv_p = out_dir / "segments_15s_feishu.csv"
    jy_json_p = out_dir / "jianying_timeline_draft.json"

    seg_json_p.write_text(json.dumps(compiled_blocks, ensure_ascii=False, indent=2), encoding="utf-8")

    with feishu_csv_p.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "分镜序号", "集数", "场景头", "秒数", "字数", "调度模型分流",
                "出场角色锁脸ID", "场景底图ID", "本镜必传定妆垫图文件", "配音情绪", "出场台词",
                "15秒真实动作运镜(可直接投喂可灵/即梦/B站)", "人工定妆校验"
            ]
        )
        for b in compiled_blocks:
            writer.writerow(
                [
                    b["block_id"],
                    f"第{b['episode']}集",
                    b["scene_header"],
                    "15s",
                    b["dialogue_chars"],
                    b["video_route"],
                    ",".join(b["active_character_ids"]),
                    b["scene_id"],
                    " + ".join(b["required_reference_files"]),
                    b["voice_emotion"],
                    " / ".join(b["dialogue_lines"]),
                    b["combined_15s_prompt"],
                    "已人工锁定" if b.get("assets_human_locked") else "待确认",
                ]
            )

    # 剪映时间轴草稿导出
    jy_tracks: Dict[str, List[Dict[str, object]]] = {"video": [], "audio_tts": [], "subtitle": []}
    cursor_ms = 0
    dur_ms = 15000
    for b in compiled_blocks:
        jy_tracks["video"].append(
            {
                "block_id": b["block_id"],
                "start_ms": cursor_ms,
                "duration_ms": dur_ms,
                "route": b["video_route"],
                "char_refs": b["active_character_ids"],
                "scene_ref": b["scene_id"],
                "prompt": b["combined_15s_prompt"],
            }
        )
        jy_tracks["audio_tts"].append(
            {
                "block_id": b["block_id"],
                "start_ms": cursor_ms,
                "duration_ms": dur_ms,
                "emotion": b["voice_emotion"],
                "text": " ".join(b["dialogue_lines"]),
            }
        )
        jy_tracks["subtitle"].append(
            {
                "block_id": b["block_id"],
                "start_ms": cursor_ms,
                "duration_ms": dur_ms,
                "style": {"font_size": 16, "color": "#FFE600", "stroke": "#000000"},
                "lines": b["dialogue_lines"],
            }
        )
        cursor_ms += dur_ms

    jy_payload = {
        "project_title": assets.get("project_title", script_path.stem),
        "generated_at": int(time.time()),
        "total_blocks": len(compiled_blocks),
        "total_duration_min": round(len(compiled_blocks) * 15 / 60, 1),
        "high_precision_blocks": high_precision_count,
        "batch_blocks": len(compiled_blocks) - high_precision_count,
        "tracks": jy_tracks,
    }
    jy_json_p.write_text(json.dumps(jy_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "status": "OK",
        "total_turns": len(turns),
        "total_blocks": len(compiled_blocks),
        "high_precision_blocks": high_precision_count,
        "batch_blocks": len(compiled_blocks) - high_precision_count,
        "unique_motion_ratio": round(len({b["motion_timeline"] for b in compiled_blocks}) / max(1, len(compiled_blocks)), 3),
        "outputs": {
            "segments_json": str(seg_json_p),
            "feishu_csv": str(feishu_csv_p),
            "jianying_draft": str(jy_json_p),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="AI颜值锁脸三视图与真实动作驱动 15秒分镜编译器")
    parser.add_argument("--script", required=True, help="标准对白翻版剧本路径 (.txt)")
    parser.add_argument("--bible", required=True, help="角色颜值与场景锁死配置 (assets_bible.json)")
    parser.add_argument("--out-dir", required=True, help="输出目录")
    args = parser.parse_args()

    res = compile_production_pack(Path(args.script), Path(args.bible), Path(args.out_dir))
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
