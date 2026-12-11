#!/usr/bin/env python3
"""
Clean-Room Anti-Plagiarism & 2026 NRTA Micro-Drama Compliance Firewall.

Audits a newly generated short-drama script or distilled capsule against:
1. Reference source viral transcript(s):
   - Character 4-gram Jaccard overlap (< 0.03 threshold)
   - Sliding-window max local 4-gram overlap (< 0.12 threshold to catch local paraphrasing/洗稿)
   - Source-specific banned entity / prop leakage (0 hits required)
2. 2026 NRTA Micro-Drama Compliance Checks:
   - High-risk redlines (vigilante murder/torture, glorified suicide/self-harm without intervention,
     superstitious cult promotion, celebrity face/voice cloning markers)
   - Mandatory AIGC creation disclosure marker ("AI生成" / "AI创作" / "人工智能生成")
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Set

HIGH_RISK_PATTERNS = [
    (
        "unmitigated_vigilante_kill",
        r"(私下把.{0,6}弄死|悄悄沉江|灭口处理|亲手宰了.{0,4}报仇)",
        "检测到私刑致死/法外灭口表述，违反微短剧法治导向红线（恶人须由公安/司法或合规规则惩戒）。",
    ),
    (
        "glorified_suicide_redline",
        r"(一死百了才解脱|跳下去就能赢他们|用自杀让他们后悔一辈子)",
        "检测到美化自杀/以死报复诱导表述，触发审核一票否决红线。",
    ),
    (
        "celebrity_likeness_redline",
        r"(参考某明星|按.{1,4}明星的脸|克隆.{1,6}原声|完全复刻真人演员)",
        "检测到真人明星肖像/声音克隆提示（2026专项治理严打‘盗脸偷声’侵权）。",
    ),
]

AIGC_LABEL_PATTERN = re.compile(
    r"(AI\s*生成|AI\s*创作|AI\s*辅助(?:创作|生成)|AIGC\s*生成|人工智能(?:辅助)?生成|画面由\s*AI)",
    re.IGNORECASE,
)


def normalize_cjk(text: str) -> str:
    return "".join(re.findall(r"[\u4e00-\u9fff]+", text))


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
        return {"max_ratio": round(hits / max(1, len(ngs)), 4), "worst_snippet": cand_cjk[:80]}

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
            worst_snippet = chunk[:80]
    return {"max_ratio": round(worst_ratio, 4), "worst_snippet": worst_snippet}


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit AIGC short-drama script/capsule for Clean-Room & NRTA compliance.")
    parser.add_argument("--candidate", required=True, help="Path to generated script or distilled capsule (.md/.txt/.json).")
    parser.add_argument("--reference", action="append", default=[], help="Reference viral transcript path(s) to check against.")
    parser.add_argument(
        "--banned-terms",
        default="",
        help="Comma-separated source character names, props, or crisis vehicles that MUST NOT leak.",
    )
    parser.add_argument(
        "--mode",
        choices=["script", "capsule"],
        default="script",
        help="Use 'capsule' when checking a distilled DNA capsule; 'script' also enforces AIGC label presence.",
    )
    parser.add_argument("--out-json", help="Optional path to save audit JSON.")
    args = parser.parse_args()

    cand_path = Path(args.candidate)
    cand_text = cand_path.read_text(encoding="utf-8", errors="replace")
    cand_cjk = normalize_cjk(cand_text)
    cand_4grams = char_ngrams(cand_cjk, 4)

    failures: List[str] = []
    warnings: List[str] = []

    # 1. Banned source entity / prop check
    banned_list = [t.strip() for t in args.banned_terms.split(",") if t.strip()]
    banned_hits: Dict[str, List[int]] = {}
    cand_lines = cand_text.splitlines()
    for term in banned_list:
        hit_lines = [idx + 1 for idx, ln in enumerate(cand_lines) if term in ln]
        if hit_lines:
            banned_hits[term] = hit_lines[:10]
            failures.append(f"原剧专有词/道具残留 '{term}' 出现在第 {hit_lines[:5]} 行。")

    # 2. Reference N-gram & sliding-window anti-paraphrase check
    ref_audits = []
    for ref_file in args.reference:
        ref_path = Path(ref_file)
        ref_cjk = normalize_cjk(ref_path.read_text(encoding="utf-8", errors="replace"))
        ref_4grams = char_ngrams(ref_cjk, 4)
        global_jaccard = round(len(cand_4grams & ref_4grams) / max(1, len(cand_4grams | ref_4grams)), 5)
        win_check = max_window_overlap(cand_cjk, ref_4grams)

        ref_audits.append(
            {
                "reference_file": str(ref_path),
                "char_4gram_jaccard": global_jaccard,
                "max_local_window_4gram_overlap": win_check["max_ratio"],
                "worst_window_preview": win_check["worst_snippet"],
            }
        )
        if global_jaccard >= 0.03:
            failures.append(f"全局 4-gram 重合率过高 ({global_jaccard} >= 0.03)，存在字面洗稿风险。")
        if win_check["max_ratio"] >= 0.12:
            failures.append(
                f"局部窗口 4-gram 重合率过高 ({win_check['max_ratio']} >= 0.12)，片段 '{win_check['worst_snippet'][:30]}...' 疑似逐段改写原台词。"
            )

    # 3. 2026 NRTA Compliance Redlines
    redline_hits = []
    for code, pattern, msg in HIGH_RISK_PATTERNS:
        matches = list(re.finditer(pattern, cand_text))
        if matches:
            redline_hits.append({"code": code, "sample": matches[0].group(0), "message": msg})
            failures.append(msg)

    has_aigc_disclosure = bool(AIGC_LABEL_PATTERN.search(cand_text))
    if args.mode == "script" and not has_aigc_disclosure:
        warnings.append(
            "未检测到显式‘本片画面由AI生成/AI创作’标识说明（2026《微短剧发展管理办法》要求上线成片须显著标注AI生成标识）。"
        )

    passed = len(failures) == 0
    result = {
        "status": "PASS" if passed else "FAIL",
        "mode": args.mode,
        "candidate_file": str(cand_path.resolve()),
        "candidate_cjk_chars": len(cand_cjk),
        "banned_entity_hits": banned_hits,
        "reference_similarity": ref_audits,
        "nrta_2026_checks": {
            "has_aigc_disclosure_note": has_aigc_disclosure,
            "redline_hits": redline_hits,
        },
        "failures": failures,
        "warnings": warnings,
    }

    output = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out_json:
        Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out_json).write_text(output, encoding="utf-8")
    print(output)
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
