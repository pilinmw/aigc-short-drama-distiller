#!/usr/bin/env python3
"""
Batch Empirical Corpus Profiler & Anonymized Telemetry Distiller.

Trains statistical pacing, cadence, and 10-decile dramatic tension curves across
a multi-sector directory of full-length short-drama .txt transcripts.
Outputs 100% anonymized quantitative telemetry (zero titles, zero character names,
zero raw text snippets) suitable for committing to public skill repositories.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
from pathlib import Path
from typing import Dict, List

LEXICON_BUCKETS = {
    "crisis_countdown": re.compile(r"(倒计时|最后|只剩|死|救|命|危|险|塌|炸|寒|毒|散|空|断|警报|失灵)"),
    "numeric_asymmetry": re.compile(r"([0-9]+|[一二三四五六七八九十百千万亿两]+(?:块|万|亿|千|百|十|秒|分钟|小时|刻|年|米|度|级|倍))"),
    "truth_evidence": re.compile(r"(监控|证据|记录|真相|原来|发现|鉴定|调查|账|碑|定位|合同|字据|录音)"),
    "reckoning_severance": re.compile(r"(不原谅|两清|断绝|不回|晚了|不配|算了|离开|再无|不欠|收回|代价|后悔)"),
    "lawful_warm_closure": re.compile(r"(警方|法院|判|收押|法办|救援|平安|好甜|安好|新|阳光|温暖|致富|传承)"),
}


def cjk_len(s: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", s))


def percentile(sorted_vals: List[int], q: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round(q * (len(sorted_vals) - 1)))))
    return float(sorted_vals[idx])


def analyze_file(path: Path) -> Dict[str, object]:
    raw_lines = [ln.strip() for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if cjk_len(ln) >= 2]
    lengths = [cjk_len(ln) for ln in raw_lines]
    n = len(raw_lines)
    deciles = []
    for d in range(10):
        s = int(d * n / 10)
        e = max(s + 1, int((d + 1) * n / 10))
        chunk = "\n".join(raw_lines[s:e])
        span_lines = max(1, e - s)
        deciles.append(
            {
                key: round(len(pat.findall(chunk)) / span_lines, 4)
                for key, pat in LEXICON_BUCKETS.items()
            }
        )
    return {
        "lines": n,
        "chars": sum(lengths),
        "lengths": lengths,
        "deciles": deciles,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Distill anonymized statistical telemetry from a local .txt drama corpus.")
    parser.add_argument("--corpus-dir", required=True, help="Root directory containing sector folders of .txt transcripts.")
    parser.add_argument("--out-json", required=True, help="Output path for anonymized empirical telemetry JSON.")
    args = parser.parse_args()

    root = Path(args.corpus_dir)
    sector_summaries = {}
    all_lengths: List[int] = []
    total_scripts = 0
    total_lines = 0
    total_chars = 0
    global_deciles = [{k: [] for k in LEXICON_BUCKETS} for _ in range(10)]

    for sec_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        txt_files = sorted(sec_dir.glob("*.txt"))
        if not txt_files:
            continue
        sec_lengths: List[int] = []
        sec_lines = 0
        sec_chars = 0
        sec_deciles = [{k: [] for k in LEXICON_BUCKETS} for _ in range(10)]

        for tf in txt_files:
            stats = analyze_file(tf)
            if stats["lines"] < 50:
                continue
            total_scripts += 1
            sec_lines += stats["lines"]
            sec_chars += stats["chars"]
            sec_lengths.extend(stats["lengths"])
            all_lengths.extend(stats["lengths"])
            for d in range(10):
                for k in LEXICON_BUCKETS:
                    sec_deciles[d][k].append(stats["deciles"][d][k])
                    global_deciles[d][k].append(stats["deciles"][d][k])

        sec_sorted = sorted(sec_lengths)
        total_lines += sec_lines
        total_chars += sec_chars
        sector_summaries[sec_dir.name] = {
            "full_scripts_analyzed": len(txt_files),
            "total_spoken_lines": sec_lines,
            "total_cjk_chars": sec_chars,
            "avg_lines_per_script": round(sec_lines / max(1, len(txt_files)), 1),
            "avg_chars_per_script": round(sec_chars / max(1, len(txt_files)), 1),
            "cadence_quantiles_chars": {
                "p10": percentile(sec_sorted, 0.10),
                "p25": percentile(sec_sorted, 0.25),
                "p50_median": percentile(sec_sorted, 0.50),
                "p75": percentile(sec_sorted, 0.75),
                "p90": percentile(sec_sorted, 0.90),
                "ratio_le_12_chars": round(sum(1 for x in sec_sorted if x <= 12) / max(1, len(sec_sorted)), 3),
                "ratio_le_15_chars": round(sum(1 for x in sec_sorted if x <= 15) / max(1, len(sec_sorted)), 3),
            },
            "normalized_10_decile_tension_curve": [
                {
                    "progress_window": f"{d/10:.1f}-{(d+1)/10:.1f}",
                    **{k: round(statistics.mean(sec_deciles[d][k]), 4) if sec_deciles[d][k] else 0.0 for k in LEXICON_BUCKETS},
                }
                for d in range(10)
            ],
        }

    all_sorted = sorted(all_lengths)
    report = {
        "telemetry_schema_version": "0.3.0",
        "privacy_and_copyright_mode": "strict_clean_room_anonymized (zero titles, zero entities, zero text quotes)",
        "global_corpus_scale": {
            "full_length_scripts_trained": total_scripts,
            "total_spoken_lines_analyzed": total_lines,
            "total_cjk_chars_analyzed": total_chars,
            "mean_lines_per_full_drama": round(total_lines / max(1, total_scripts), 1),
            "mean_chars_per_full_drama": round(total_chars / max(1, total_scripts), 1),
            "global_cadence_quantiles_chars": {
                "p10": percentile(all_sorted, 0.10),
                "p50_median": percentile(all_sorted, 0.50),
                "p90": percentile(all_sorted, 0.90),
                "ratio_le_12_chars": round(sum(1 for x in all_sorted if x <= 12) / max(1, len(all_sorted)), 3),
                "ratio_le_15_chars": round(sum(1 for x in all_sorted if x <= 15) / max(1, len(all_sorted)), 3),
            },
        },
        "global_10_decile_dramatic_curve": [
            {
                "progress_window": f"{d/10:.1f}-{(d+1)/10:.1f}",
                **{k: round(statistics.mean(global_deciles[d][k]), 4) if global_deciles[d][k] else 0.0 for k in LEXICON_BUCKETS},
            }
            for d in range(10)
        ],
        "sectors": sector_summaries,
    }

    out_path = Path(args.out_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[OK] Trained anonymized telemetry across {total_scripts} full-length dramas "
        f"({total_lines} lines / {total_chars} chars) -> {out_path}"
    )


if __name__ == "__main__":
    main()
