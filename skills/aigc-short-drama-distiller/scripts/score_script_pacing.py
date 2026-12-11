#!/usr/bin/env python3
"""
Viral Short-Drama Pacing & Retention Hook Scorer (0-100 Quantitative Gate).

Evaluates generated short-drama scripts across 4 empirically distilled viral metrics:
1. Golden 3-Second Hook Score (25 pts): Immediate countdown, numeric contrast, or high-stakes conflict in first 12 lines.
2. Acoustic Subtitle Cadence Score (30 pts): Median spoken line length in [6, 11] chars & >=82% lines <= 15 chars.
3. Visual Turn & Cut Density Score (25 pts): Fast speaker alternation & action/flashback stage cues; penalizes >6-line walls.
4. Episode Cliffhanger Score (20 pts): High-tension ending hooks across episode/scene boundaries.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path
from typing import Dict, List

HOOK_TRIGGERS = re.compile(
    r"(倒计时|最后|只剩|重生|规则|禁忌|不接|退婚|除名|百亿|十万|八千万|一文|一块|零下|灾变|空空|散魂|死局|契约|警告)"
)
CLIFFHANGER_TRIGGERS = re.compile(
    r"(倒计时|归零|留不住|再无|死寂|骤变|破门|亮出|显影|捕头|收押|红字|从来不是|好甜|不回|立契|启动|炸裂)"
)
DIALOGUE_LINE_RE = re.compile(r"^([^\s：:（）()\[\]【】]{1,10})[：:]\s*(?:（[^）]*）|\([^)]*\))?\s*(.+)$")


def extract_spoken_lines(text: str) -> Dict[str, object]:
    """
    Extract spoken dialogue/narration lines from fenced script blocks or structured script lines,
    ignoring Markdown tables, headings, and metadata headers.
    """
    in_code = False
    has_code_blocks = "```" in text
    spoken_lengths: List[int] = []
    raw_script_lines: List[str] = []
    stage_cue_count = 0
    speakers: List[str] = []

    for raw in text.splitlines():
        ln = raw.strip()
        if ln.startswith("```"):
            in_code = not in_code
            continue
        if has_code_blocks and not in_code:
            continue
        if not ln or ln.startswith(("#", "|", ">", "---", "- **", "* **")):
            continue

        if ln.startswith(("（", "(", "【", "[场")):
            stage_cue_count += 1
            raw_script_lines.append(ln)
            continue

        m = DIALOGUE_LINE_RE.match(ln)
        if m:
            speaker, content = m.group(1), m.group(2)
            if "（" in raw or "【" in raw:
                stage_cue_count += 1
            # Split on subtitle cut boundaries (commas & sentence stops, matching vertical video 1-clause/frame subtitles)
            clauses = [c.strip() for c in re.split(r"[，,、。！？!?；;…—]+", content) if normalize_len(c) > 0]
            for cl in clauses:
                spoken_lengths.append(normalize_len(cl))
            speakers.append(speaker)
            raw_script_lines.append(ln)
        else:
            c_len = normalize_len(ln)
            if 2 <= c_len <= 28:
                spoken_lengths.append(c_len)
                speakers.append("NARRATOR")
                raw_script_lines.append(ln)

    return {
        "spoken_lengths": spoken_lengths,
        "raw_script_lines": raw_script_lines,
        "stage_cue_count": stage_cue_count,
        "speakers": speakers,
    }


def normalize_len(s: str) -> int:
    s_clean = re.sub(r"（[^）]*）|\([^)]*\)|【[^】]*】", "", s)
    return len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", s_clean))


def score_script(text: str) -> Dict[str, object]:
    parsed = extract_spoken_lines(text)
    lengths: List[int] = parsed["spoken_lengths"]
    script_lines: List[str] = parsed["raw_script_lines"]
    speakers: List[str] = parsed["speakers"]
    cues: int = parsed["stage_cue_count"]

    if len(lengths) < 8:
        return {
            "status": "FAIL",
            "total_score": 0,
            "reason": "Too few spoken script lines detected (< 8). Include dialogue blocks.",
        }

    # 1. Golden 3s Hook (25 pts)
    opening_window = "\n".join(script_lines[:14])
    hook_hits = set(HOOK_TRIGGERS.findall(opening_window))
    has_digits = bool(re.search(r"[0-9一二三四五六七八九十百千万亿两半刻秒小时度]+", opening_window))
    hook_score = min(25, 10 + len(hook_hits) * 4 + (5 if has_digits else 0))

    # 2. Acoustic Cadence (30 pts)
    med = statistics.median(lengths)
    short_ratio = sum(1 for x in lengths if x <= 15) / len(lengths)
    if 5.5 <= med <= 11.5:
        med_pts = 15
    elif 4.5 <= med <= 14.0:
        med_pts = 10
    else:
        med_pts = 4
    ratio_pts = min(15, round(short_ratio * 16.5))
    cadence_score = med_pts + ratio_pts

    # 3. Turn & Visual Cut Density (25 pts)
    max_streak = 1
    cur_streak = 1
    switches = 0
    for i in range(1, len(speakers)):
        if speakers[i] == speakers[i - 1]:
            cur_streak += 1
            max_streak = max(max_streak, cur_streak)
        else:
            switches += 1
            cur_streak = 1
    cue_density = cues / max(1, len(script_lines))
    streak_pts = 13 if max_streak <= 6 else (9 if max_streak <= 9 else 4)
    cue_pts = min(12, round(cue_density * 45) + (4 if switches >= 4 else 0))
    turn_score = min(25, streak_pts + cue_pts)

    # 4. Cliffhanger Ending Hook (20 pts)
    tail_window = "\n".join(script_lines[-10:])
    cliff_hits = set(CLIFFHANGER_TRIGGERS.findall(tail_window))
    cliff_score = min(20, 10 + len(cliff_hits) * 4)

    total = hook_score + cadence_score + turn_score + cliff_score
    return {
        "status": "PASS" if total >= 80 else "FAIL",
        "total_score": total,
        "pass_threshold": 80,
        "subscores": {
            "hook_3s_score_max25": hook_score,
            "cadence_score_max30": cadence_score,
            "turn_cut_density_max25": turn_score,
            "cliffhanger_score_max20": cliff_score,
        },
        "telemetry": {
            "spoken_clause_count": len(lengths),
            "median_chars_per_clause": round(med, 2),
            "short_clause_ratio_le15": round(short_ratio, 3),
            "max_same_speaker_streak": max_streak,
            "stage_cue_count": cues,
            "opening_hook_triggers": sorted(hook_hits),
            "closing_cliffhanger_triggers": sorted(cliff_hits),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score AIGC short-drama script pacing & viral retention hooks.")
    parser.add_argument("--input", required=True, help="Path to generated script (.md or .txt).")
    parser.add_argument("--min-score", type=int, default=80, help="Minimum passing score (default: 80).")
    parser.add_argument(
        "--full-drama",
        action="store_true",
        help="Enforce full-length 15-episode transcript scale (>= 900 spoken clauses & >= 6,800 CJK chars).",
    )
    parser.add_argument("--min-lines", type=int, default=900, help="Min spoken clauses when --full-drama is set.")
    parser.add_argument("--min-chars", type=int, default=6800, help="Min CJK chars when --full-drama is set.")
    args = parser.parse_args()

    text = Path(args.input).read_text(encoding="utf-8", errors="replace")
    report = score_script(text)
    cjk_total = len(re.findall(r"[\u4e00-\u9fff]", text))
    report.setdefault("telemetry", {})["total_cjk_chars"] = cjk_total
    report["pass_threshold"] = args.min_score

    scale_failures = []
    if args.full_drama:
        clauses = report.get("telemetry", {}).get("spoken_clause_count", 0)
        if clauses < args.min_lines:
            scale_failures.append(f"Full-drama line scale insufficient: {clauses} < {args.min_lines} required lines.")
        if cjk_total < args.min_chars:
            scale_failures.append(f"Full-drama char scale insufficient: {cjk_total} < {args.min_chars} required CJK chars.")
    report["scale_failures"] = scale_failures
    report["status"] = (
        "PASS" if (report.get("total_score", 0) >= args.min_score and not scale_failures) else "FAIL"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if report["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
