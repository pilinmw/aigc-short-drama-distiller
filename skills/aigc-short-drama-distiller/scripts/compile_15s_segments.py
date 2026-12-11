#!/usr/bin/env python3
"""
Zero-Drift Asset-Injected 15-Second Storyboard Compiler & Jianying Timeline Exporter (v2).

Replaces Xu Zong's 4 manual human-relay steps:
  [Manual Step 1: Send script to Doubao for character/scene prompts]
  [Manual Step 2: Copy prompts to GPT to generate reference images]
  [Manual Step 3: Send script + rules to GPT to tune storyboard style]
  [Manual Step 4: Chop every 15s of dialogue (~80 times/drama) into GPT for shot prompts]

In ONE automated pass (< 1 second local CPU execution), compiles a ~1,000-line full_transcript.txt
+ assets_bible.json into:
  1. ~75-85 x 15-second production blocks (`segments_15s.json`) with VERBATIM locked character
     & scene visual prompts hard-injected into EVERY block (0% context forgetting / face drift!).
  2. Tiered API routing (`HIGH_PRECISION_API` for Ep 1-3 & climax hooks vs `FAST_BATCH_BILIBILI` for routine dialog).
  3. Studio-ready Excel/Feishu table (`segments_15s_feishu.csv`).
  4. Jianying / CapCut Timeline Draft Spec (`jianying_timeline_draft.json`) with pre-aligned
     15s video slots, midlife TTS voice cues, and large yellow subtitles for 40-50yo viewers.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
from pathlib import Path
from typing import Dict, List, Optional


def cjk_count(s: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", s))


def match_characters(text: str, characters: List[Dict[str, object]]) -> List[Dict[str, object]]:
    matched = []
    for ch in characters:
        aliases = ch.get("aliases", [ch.get("name", "")])
        if any(a and a in text for a in aliases):
            matched.append(ch)
    if not matched and characters:
        matched.append(characters[0])
    return matched[:3]


def match_scene(text: str, marker: str, scenes: List[Dict[str, object]]) -> Optional[Dict[str, object]]:
    combined = f"{marker} {text}"
    best_scene = scenes[0] if scenes else None
    best_hits = -1
    for sc in scenes:
        kws = sc.get("keywords", [])
        hits = sum(1 for kw in kws if kw and kw in combined)
        if hits > best_hits:
            best_hits = hits
            best_scene = sc
    return best_scene


def chunk_into_15s_blocks(
    lines: List[str],
    assets: Optional[Dict[str, object]] = None,
    target_chars: int = 62,
) -> List[Dict[str, object]]:
    blocks: List[Dict[str, object]] = []
    buf: List[str] = []
    buf_chars = 0
    current_marker = "第1集：开篇冲突"
    current_ep = 1
    saw_explicit_ep = False
    ep_block_counter: Dict[int, int] = {}

    characters = (assets or {}).get("characters", [])
    scenes = (assets or {}).get("scenes", [])
    style_global = (assets or {}).get("style_global", "当代中国家庭写实短剧质感，自然暖光，竖屏9:16")

    def flush() -> None:
        nonlocal buf, buf_chars
        if not buf:
            return
        n = len(buf)
        c1 = max(1, n // 3)
        c2 = max(c1 + 1, (2 * n) // 3)
        sub_0_5 = "，".join(buf[:c1])
        sub_5_10 = "，".join(buf[c1:c2])
        sub_10_15 = "，".join(buf[c2:]) if c2 < n else buf[-1]

        block_idx = len(blocks) + 1
        ep_num = current_ep if saw_explicit_ep else min(15, ((block_idx - 1) // 9) + 1)
        ep_local_idx = ep_block_counter.get(ep_num, 0)
        ep_block_counter[ep_num] = ep_local_idx + 1
        full_dlg = "，".join(buf) + "。"

        matched_chars = match_characters(full_dlg, characters)
        matched_sc = match_scene(full_dlg, current_marker, scenes)

        char_ids = [c["id"] for c in matched_chars]
        char_names = [c["name"] for c in matched_chars]
        char_anchor_str = "；".join(f"【{c['name']}({c['id']})】{c['visual_prompt']}" for c in matched_chars)
        scene_id = matched_sc["id"] if matched_sc else "SCENE_DEFAULT"
        scene_name = matched_sc["name"] if matched_sc else current_marker
        scene_anchor_str = matched_sc["visual_prompt"] if matched_sc else f"写实室内外场景：{current_marker}"

        # Smart cost/quality routing (~15-18% flagship clips: Ep 1-3 hooks & Ep 6/10/15 climax turns; ~82-85% fast Bilibili batch)
        is_key_hook = (ep_num == 1 and ep_local_idx < 3) or (ep_num in (2, 3, 6, 10, 15) and ep_local_idx < 2)
        video_route = "精跑档(即梦Seedance/可灵API)" if is_key_hook else "走量档(B站AI视频直出)"

        # Build self-contained zero-amnesia 15s prompt ready for direct copy-paste or API submission
        combined_15s_prompt = (
            f"【绑定参考图】角色图={','.join(char_ids)} | 场景底图={scene_id}({scene_name})\n"
            f"【锁死角色外貌(防串脸)】{char_anchor_str or '按主角定妆图一致'}\n"
            f"【锁死场景光影】{scene_anchor_str}；{style_global}\n"
            f"【15秒三段连续运镜与表演】"
            f"0-5秒(近景起势)：围绕台词「{sub_0_5}」，切入{scene_name}环境与人物自然肢体起势；"
            f"5-10秒(正反打推进)：围绕台词「{sub_5_10}」，镜头推近捕捉人物眼神交锋与手部生活细节；"
            f"10-15秒(特写卡点)：围绕台词「{sub_10_15}」，定格人物情绪转折微表情或核心道具特写留悬念。"
        )

        blocks.append(
            {
                "block_id": f"SEG15S_{block_idx:03d}",
                "episode": ep_num,
                "scene_marker": current_marker,
                "video_engine_route": video_route,
                "bound_character_ids": char_ids,
                "bound_character_names": char_names,
                "bound_scene_id": scene_id,
                "bound_scene_name": scene_name,
                "char_count": buf_chars,
                "line_count": n,
                "subtitle_lines": list(buf),
                "dialogue_15s": full_dlg,
                "tts_voice_id": matched_chars[0].get("tts_voice", "zh_female_midlife_warm") if matched_chars else "zh_narrator",
                "shot_breakdown_15s": {
                    "00_05s_shot1": f"[0-5s 近景起势 | {scene_name}] 对应台词「{sub_0_5}」",
                    "05_10s_shot2": f"[5-10s 正反打推进] 对应台词「{sub_5_10}」",
                    "10_15s_shot3": f"[10-15s 特写卡点] 对应台词「{sub_10_15}」",
                },
                "self_contained_15s_video_prompt": combined_15s_prompt,
            }
        )
        buf = []
        buf_chars = 0

    for raw in lines:
        ln = raw.strip()
        if not ln or "AI辅助创作声明" in ln:
            continue
        if ln.startswith("【") and ln.endswith("】"):
            flush()
            current_marker = ln.strip("【】")
            ep_m = re.search(r"第\s*(\d+)\s*集", current_marker)
            if ep_m:
                current_ep = int(ep_m.group(1))
                saw_explicit_ep = True
            continue

        ln_chars = cjk_count(ln)
        if buf_chars + ln_chars > target_chars and buf_chars >= 42:
            flush()
        buf.append(ln)
        buf_chars += ln_chars

    flush()
    return blocks


def build_jianying_timeline(blocks: List[Dict[str, object]], title: str) -> Dict[str, object]:
    """Build microsecond-aligned timeline specification for Jianying / CapCut auto-draft assembly."""
    video_segments = []
    audio_segments = []
    subtitle_segments = []
    cursor_us = 0
    seg_dur_us = 15_000_000  # 15 seconds in microseconds

    for b in blocks:
        video_segments.append(
            {
                "block_id": b["block_id"],
                "material_placeholder": f"videos/{b['block_id']}.mp4",
                "target_timerange_us": {"start": cursor_us, "duration": seg_dur_us},
                "canvas_ratio": "9:16",
            }
        )
        audio_segments.append(
            {
                "block_id": b["block_id"],
                "tts_voice": b["tts_voice_id"],
                "audio_placeholder": f"audio/{b['block_id']}.mp3",
                "target_timerange_us": {"start": cursor_us, "duration": seg_dur_us},
            }
        )
        sub_lines = b["subtitle_lines"]
        per_line_us = seg_dur_us // max(1, len(sub_lines))
        for idx, sl in enumerate(sub_lines):
            subtitle_segments.append(
                {
                    "text": sl,
                    "font_style": "老年友好大号醒目黑边明黄字 (字号13, 底部安全区+18%)",
                    "target_timerange_us": {"start": cursor_us + idx * per_line_us, "duration": per_line_us},
                }
            )
        cursor_us += seg_dur_us

    return {
        "draft_name": title,
        "canvas_config": {"width": 1080, "height": 1920, "ratio": "9:16", "fps": 30},
        "total_duration_sec": len(blocks) * 15,
        "tracks": {
            "video_main_track": video_segments,
            "tts_dialogue_track": audio_segments,
            "elder_friendly_subtitle_track": subtitle_segments,
        },
    }


def main() -> None:
    t0 = time.perf_counter()
    parser = argparse.ArgumentParser(description="Compile full-length .txt script + Asset Bible into zero-drift 15s blocks.")
    parser.add_argument("--input", required=True, help="Path to full_transcript.txt")
    parser.add_argument("--assets-json", help="Optional path to assets_bible.json for zero-drift character/scene injection")
    parser.add_argument("--out-json", required=True, help="Output JSON path for 15s blocks")
    parser.add_argument("--out-csv", help="Optional Feishu/Excel CSV output path")
    parser.add_argument("--out-jianying", help="Optional Jianying auto-draft timeline JSON path")
    parser.add_argument("--target-chars", type=int, default=62, help="Target CJK chars per 15s block (default: 62)")
    args = parser.parse_args()

    raw_lines = Path(args.input).read_text(encoding="utf-8", errors="replace").splitlines()
    assets = json.loads(Path(args.assets_json).read_text(encoding="utf-8")) if args.assets_json else None
    blocks = chunk_into_15s_blocks(raw_lines, assets=assets, target_chars=args.target_chars)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

    key_api_count = sum(1 for b in blocks if "精跑档" in b["video_engine_route"])
    batch_bili_count = len(blocks) - key_api_count

    payload = {
        "project_title": (assets or {}).get("project_title", Path(args.input).parent.name),
        "source_transcript": str(Path(args.input).name),
        "compile_wall_time_ms": elapsed_ms,
        "segment_duration_sec": 15,
        "total_15s_blocks": len(blocks),
        "estimated_total_minutes": round(len(blocks) * 15 / 60.0, 1),
        "routing_summary": {
            "flagship_api_blocks_ep1_3_climax": key_api_count,
            "fast_bilibili_batch_blocks": batch_bili_count,
            "character_consistency_lock": "100% hard-injected per block" if assets else "text-only",
        },
        "three_platform_hooks": (assets or {}).get("three_platform_hooks", {}),
        "blocks": blocks,
    }

    out_j = Path(args.out_json)
    out_j.parent.mkdir(parents=True, exist_ok=True)
    out_j.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.out_csv:
        out_c = Path(args.out_csv)
        out_c.parent.mkdir(parents=True, exist_ok=True)
        with out_c.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "15秒小节ID",
                    "集数",
                    "场次标签",
                    "推荐视频通道",
                    "绑定角色定妆卡",
                    "绑定场景底图",
                    "字数",
                    "15秒配音台词",
                    "一键复制：防串脸15秒完整生视频提示词（可直接投喂B站/即梦/可灵）",
                ]
            )
            for b in blocks:
                writer.writerow(
                    [
                        b["block_id"],
                        f"第{b['episode']}集",
                        b["scene_marker"],
                        b["video_engine_route"],
                        " + ".join(b["bound_character_names"]),
                        f"{b['bound_scene_name']}({b['bound_scene_id']})",
                        b["char_count"],
                        b["dialogue_15s"],
                        b["self_contained_15s_video_prompt"],
                    ]
                )

    if args.out_jianying:
        out_jy = Path(args.out_jianying)
        out_jy.parent.mkdir(parents=True, exist_ok=True)
        jy = build_jianying_timeline(blocks, payload["project_title"])
        out_jy.write_text(json.dumps(jy, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"[OK] Compiled {len(blocks)} zero-drift 15s blocks in {elapsed_ms} ms "
        f"(Flagship API: {key_api_count} | Bilibili Batch: {batch_bili_count}) -> {out_j}"
    )


if __name__ == "__main__":
    main()
