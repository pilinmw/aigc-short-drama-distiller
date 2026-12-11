#!/usr/bin/env python3
"""
ASR Short-Drama Transcript Profiler & Multi-Drama Segmenter.

Analyzes noisy, unpunctuated short-drama ASR .txt dumps:
1. Detects concatenated multi-drama boundaries via sliding-window lexical divergence.
2. Computes subtitle cadence metrics (chars/line, short-line ratio, estimated runtime).
3. Surfaces top recurring 2-3 char motifs/entities and likely ASR homophone variants
   (e.g., 小鹿/小洛/小路/小陆, 方宇/方玉/方予, 伞包/散包).
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import statistics
from pathlib import Path
from typing import Dict, List, Tuple

STOP_BIGRAMS = {
    "我们", "你们", "他们", "什么", "怎么", "不是", "没有", "可以", "就是", "已经",
    "现在", "知道", "自己", "一个", "不会", "不要", "还是", "只是", "因为", "所以",
    "如果", "这个", "那个", "这么", "那么", "这里", "那里", "时候", "事情", "出来",
    "回去", "回来", "下去", "过来", "起来", "进去", "出去", "今天", "明天", "昨天",
    "真的", "一定", "可能", "应该", "觉得", "看到", "看见", "听见", "告诉", "以为",
    "一下", "一点", "一起", "一直", "一样", "所有", "有人", "没人", "大家", "不能",
    "不想", "不敢", "不用", "不管", "不过", "不如", "不再", "对不", "不起", "是我",
    "是你", "是他", "是不", "是真", "是想", "这是", "的是", "也是", "我不", "我的",
    "你的", "他的", "她的", "也不", "你不", "他不", "我就", "我只", "我会", "我一",
    "不知", "我知", "个人", "的人", "需要", "只要", "以后", "以前", "一次", "来了",
    "都在", "还在", "不在", "在那", "在这", "给你", "给我", "让你", "让我", "道你",
    "你回", "还有", "再也", "再给", "为了", "只有", "直在", "都在", "先把", "他会",
}


def clean_line(line: str) -> str:
    return re.sub(r"\s+", " ", line.strip())


def extract_cjk_bigrams(lines: List[str]) -> collections.Counter:
    counter: collections.Counter = collections.Counter()
    for line in lines:
        cjk = "".join(re.findall(r"[\u4e00-\u9fff]+", line))
        for i in range(len(cjk) - 1):
            bg = cjk[i : i + 2]
            if bg not in STOP_BIGRAMS:
                counter[bg] += 1
    return counter


def detect_drama_boundaries(lines: List[str], window: int = 260, step: int = 25) -> List[int]:
    """
    Detect major story resets (concatenated transcripts) by requiring BOTH local window
    divergence AND global entity-set disjointness across the candidate split point
    (so temporary mid-drama hospital/flashback arcs do not false-split a single drama).
    """
    n = len(lines)
    if n < window * 2 + 80:
        return []

    candidates: List[Tuple[float, int]] = []
    for idx in range(window, n - window, step):
        left_local = {k for k, v in extract_cjk_bigrams(lines[max(0, idx - window) : idx]).most_common(45) if v >= 3}
        right_local = {k for k, v in extract_cjk_bigrams(lines[idx : min(n, idx + window)]).most_common(45) if v >= 3}
        if not left_local or not right_local:
            continue
        local_jaccard = len(left_local & right_local) / max(1, len(left_local | right_local))
        if local_jaccard > 0.04:
            continue

        # Verify global vocabulary disjointness across wider 550-line spans so recurring leads aren't shared
        left_wide = {k for k, v in extract_cjk_bigrams(lines[max(0, idx - 550) : idx]).most_common(50) if v >= 4}
        right_wide = {k for k, v in extract_cjk_bigrams(lines[idx : min(n, idx + 550)]).most_common(50) if v >= 4}
        wide_jaccard = len(left_wide & right_wide) / max(1, len(left_wide | right_wide))
        if wide_jaccard <= 0.03:
            candidates.append((wide_jaccard + local_jaccard, idx))

    splits: List[int] = []
    for _, idx in sorted(candidates, key=lambda x: x[0]):
        if all(abs(idx - prev) > window * 2 for prev in splits):
            best_line = idx
            best_score = 1e9
            left_vocab = {
                k for k, v in extract_cjk_bigrams(lines[max(0, idx - 500) : max(0, idx - step)]).most_common(60)
                if v >= 4
            }
            right_vocab = {
                k for k, v in extract_cjk_bigrams(lines[min(n, idx + step) : min(n, idx + 500)]).most_common(60)
                if v >= 4
            }
            for probe in range(max(1, idx - step), min(n - 1, idx + step)):
                l_slice = extract_cjk_bigrams(lines[max(0, probe - 30) : probe])
                r_slice = extract_cjk_bigrams(lines[probe : min(n, probe + 30)])
                cross_leak = sum(l_slice[k] for k in right_vocab - left_vocab) + sum(
                    r_slice[k] for k in left_vocab - right_vocab
                )
                direct_hit = sum(l_slice[k] for k in left_vocab - right_vocab) + sum(
                    r_slice[k] for k in right_vocab - left_vocab
                )
                ratio = (cross_leak + 1.0) / (direct_hit + 1.0)
                if ratio < best_score:
                    best_score = ratio
                    best_line = probe
            splits.append(best_line)

    return sorted(splits)


def find_variant_clusters(top_bigrams: List[Tuple[str, int]]) -> List[Dict[str, object]]:
    """
    Group recurring 2-char tokens that share a prefix or suffix character and appear
    frequently—classic symptom of ASR homophone drift (e.g., 小鹿/小洛/小路, 方宇/方玉, 伞包/散包).
    """
    tokens = [(tok, cnt) for tok, cnt in top_bigrams if cnt >= 3]
    visited = set()
    clusters = []

    for i, (t1, c1) in enumerate(tokens):
        if t1 in visited:
            continue
        group = [(t1, c1)]
        for j in range(i + 1, len(tokens)):
            t2, c2 = tokens[j]
            if t2 in visited:
                continue
            # Share first char (e.g. 小鹿/小洛/小路, 方宇/方玉, 星晚/星婉) or second char (伞包/散包/空包)
            if t1[0] == t2[0] or t1[1] == t2[1]:
                group.append((t2, c2))
        if len(group) >= 2 and group[0][1] >= 6:
            clusters.append(
                {
                    "anchor": t1,
                    "variants": [f"{tok}({cnt})" for tok, cnt in group[:6]],
                }
            )
            for tok, _ in group[:3]:
                visited.add(tok)
    return clusters[:12]


def profile_segment(lines: List[str], start_line_1based: int, segment_id: int) -> Dict[str, object]:
    lengths = [len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", ln)) for ln in lines if ln]
    total_chars = sum(lengths)
    bgs = extract_cjk_bigrams(lines).most_common(60)
    est_seconds = round(len(lines) * 1.45)

    return {
        "segment_id": segment_id,
        "line_range": [start_line_1based, start_line_1based + len(lines) - 1],
        "line_count": len(lines),
        "total_chars": total_chars,
        "cadence_metrics": {
            "mean_chars_per_line": round(statistics.mean(lengths), 2) if lengths else 0,
            "median_chars_per_line": statistics.median(lengths) if lengths else 0,
            "p90_chars_per_line": sorted(lengths)[int(0.9 * len(lengths))] if lengths else 0,
            "short_punchy_line_ratio_le_12": round(
                sum(1 for x in lengths if x <= 12) / max(1, len(lengths)), 3
            ),
            "estimated_total_duration_min": round(est_seconds / 60.0, 1),
            "estimated_episodes_at_90s": max(1, round(est_seconds / 90.0)),
        },
        "opening_hook_preview": lines[:8],
        "midpoint_turn_preview_p20": lines[int(len(lines) * 0.19) : int(len(lines) * 0.19) + 6],
        "climax_reckoning_preview_p72": lines[int(len(lines) * 0.72) : int(len(lines) * 0.72) + 6],
        "closing_resolution_preview": lines[-6:],
        "top_recurring_bigrams": [f"{k}({v})" for k, v in bgs[:25]],
        "candidate_asr_homophone_clusters": find_variant_clusters(bgs),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Profile & segment raw short-drama ASR .txt transcripts.")
    parser.add_argument("--input", required=True, help="Path to raw .txt transcript.")
    parser.add_argument("--out-json", help="Optional path to write JSON report.")
    args = parser.parse_args()

    raw_text = Path(args.input).read_text(encoding="utf-8", errors="replace")
    raw_lines = [clean_line(ln) for ln in raw_text.splitlines() if clean_line(ln)]

    splits = detect_drama_boundaries(raw_lines)
    boundaries = [0] + splits + [len(raw_lines)]

    segments = []
    for idx in range(len(boundaries) - 1):
        s, e = boundaries[idx], boundaries[idx + 1]
        segments.append(profile_segment(raw_lines[s:e], start_line_1based=s + 1, segment_id=idx + 1))

    report = {
        "source_file": str(Path(args.input).resolve()),
        "total_non_empty_lines": len(raw_lines),
        "detected_drama_count": len(segments),
        "split_boundaries_1based": [sp + 1 for sp in splits],
        "segments": segments,
    }

    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out_json:
        out_path = Path(args.out_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload, encoding="utf-8")
        print(f"[OK] Wrote transcript profile ({len(segments)} drama segment(s)) -> {out_path}")
    else:
        print(payload)


if __name__ == "__main__":
    main()
