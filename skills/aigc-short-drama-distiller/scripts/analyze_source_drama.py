#!/usr/bin/env python3
"""
原剧客观基线与禁碰外壳提取器 (analyze_source_drama.py)

用途：
  输入任意一部爆火原剧（支持「语音转写纯台词流 TXT」与「标准影视对白剧本」两种格式），
  不预设任何固定题材模板，纯基于代码统计其客观节奏特征、十分位情绪张力波形与高频专有词候选，
  为后续「保核换壳」翻版提供客观体量基线与原剧禁碰外壳词表。
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

DIALOGUE_STD_RE = re.compile(
    r"^([^\s：:（）()\[\]【】]{1,12}(?:（内心OS）|\(内心OS\)|（OS）|\(OS\))?)[：:]\s*"
    r"(?:（([^）]*)）|\(([^)]*)\))?\s*“([^”]*)”\s*$"
)
EP_MARKER_RE = re.compile(r"^(?:【\s*)?第\s*(\d+)\s*集")
SCENE_LINE_RE = re.compile(r"^（([^）]{2,20})）$")
CJK_ONLY_RE = re.compile(r"[\u4e00-\u9fff]+")
CJK_ALNUM_RE = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")

# 过滤常见虚词/代词，避免将日常高频连接词误判为原剧专有名词外壳
COMMON_STOPWORDS = {
    "我们", "你们", "他们", "她们", "自己", "什么", "怎么", "为什么", "不是", "没有", "不要",
    "就是", "还是", "但是", "可是", "因为", "所以", "如果", "虽然", "已经", "现在", "今天",
    "明天", "昨天", "时候", "东西", "地方", "这样", "那样", "这里", "那里", "多少", "可以",
    "不能", "必须", "应该", "知道", "觉得", "以为", "看见", "听见", "说话", "告诉", "出来",
    "进去", "回来", "下去", "起来", "过来", "这个", "那个", "这些", "那些", "一个", "一样",
    "一直", "一定", "一点", "一下", "这么", "那么", "只要", "只有", "为了", "而且", "然后",
    "不过", "其实", "根本", "真的", "难道", "居然", "竟然", "还是", "或者", "还是", "不会",
    "不想", "不敢", "不准", "别再", "赶紧", "立刻", "马上", "最后", "刚才", "当年", "以前",
}


def cjk_len(s: str) -> int:
    return len(CJK_ALNUM_RE.findall(s))


def percentile(sorted_vals: List[int], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    idx = (len(sorted_vals) - 1) * pct
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return float(sorted_vals[lo])
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (idx - lo)


def parse_source_text(text: str) -> Dict[str, object]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    std_matches = 0
    quote_lines = 0
    for ln in lines:
        if DIALOGUE_STD_RE.match(ln):
            std_matches += 1
        if "“" in ln and "”" in ln:
            quote_lines += 1

    detected_format = (
        "standard_script"
        if (std_matches >= 3 or (std_matches >= 2 and std_matches * 4 >= len(lines)) or quote_lines >= max(5, len(lines) // 4))
        else "asr_transcript"
    )

    turns: List[Dict[str, object]] = []
    speakers: collections.Counter = collections.Counter()
    ep_chars: collections.Counter = collections.Counter()
    current_ep: Optional[int] = None

    for ln in lines:
        if ln.startswith(("【AI辅助", "---", "#", "（第")) and ln.endswith(("）", "终）", "声明")) or re.match(r"^（第\s*\d+\s*集终）$", ln):
            continue
        m_ep = EP_MARKER_RE.match(ln)
        if m_ep:
            current_ep = int(m_ep.group(1))
            continue
        if detected_format == "standard_script" and SCENE_LINE_RE.match(ln):
            continue

        if detected_format == "standard_script":
            m_dlg = DIALOGUE_STD_RE.match(ln)
            if m_dlg:
                spk = re.sub(r"[（(].*?[）)]", "", m_dlg.group(1)).strip()
                spoken = m_dlg.group(4).strip()
                chars = cjk_len(spoken)
                if chars > 0:
                    turns.append({"episode": current_ep, "speaker": spk, "text": spoken, "chars": chars})
                    speakers[spk] += 1
                    if current_ep is not None:
                        ep_chars[current_ep] += chars
                continue
            # 兼容引号内台词片段
            quotes = re.findall(r"“([^”]+)”", ln)
            if quotes:
                joined = "".join(quotes)
                chars = cjk_len(joined)
                if chars > 0:
                    turns.append({"episode": current_ep, "speaker": "UNKNOWN", "text": joined, "chars": chars})
                    if current_ep is not None:
                        ep_chars[current_ep] += chars
        else:
            # 语音转写纯台词流（排除纯数字时间轴）
            if re.match(r"^\d{1,2}:\d{2}(?::\d{2})?$", ln):
                continue
            cleaned = re.sub(r"^[^\u4e00-\u9fffA-Za-z0-9“”\"']+|^[0-9]+[\.、]\s*", "", ln)
            chars = cjk_len(cleaned)
            if chars > 0:
                turns.append({"episode": current_ep, "speaker": "ASR_LINE", "text": cleaned, "chars": chars})
                if current_ep is not None:
                    ep_chars[current_ep] += chars

    return {
        "detected_format": detected_format,
        "turns": turns,
        "speakers": dict(speakers.most_common(15)),
        "episode_char_counts": {str(k): ep_chars[k] for k in sorted(ep_chars.keys())},
    }


def extract_sentence_stats(turns: List[Dict[str, object]]) -> Tuple[List[int], List[str]]:
    sentence_lengths: List[int] = []
    sentences: List[str] = []
    for t in turns:
        raw_text = str(t["text"])
        parts = [p.strip() for p in re.split(r"[。！？!?；;]+", raw_text) if cjk_len(p) > 0]
        if not parts:
            parts = [raw_text]
        for p in parts:
            sentence_lengths.append(cjk_len(p))
            sentences.append(p)
    return sentence_lengths, sentences


def compute_decile_curve(turns: List[Dict[str, object]]) -> List[Dict[str, object]]:
    if not turns:
        return []
    n = len(turns)
    curve: List[Dict[str, object]] = []
    for d in range(10):
        lo = int(d * n / 10)
        hi = int((d + 1) * n / 10)
        chunk = turns[lo:hi] if hi > lo else turns[lo : lo + 1]
        total_c = sum(int(t["chars"]) for t in chunk)
        exclam_q = sum(str(t["text"]).count("！") + str(t["text"]).count("!") + str(t["text"]).count("？") + str(t["text"]).count("?") for t in chunk)
        curve.append(
            {
                "decile": f"{d*10}%-{(d+1)*10}%",
                "turn_count": len(chunk),
                "spoken_chars": total_c,
                "avg_turn_chars": round(total_c / max(1, len(chunk)), 1),
                "high_arousal_punct_ratio": round(exclam_q / max(1, len(chunk)), 3),
            }
        )
    return curve


def extract_candidate_shell_terms(turns: List[Dict[str, object]], speakers: Dict[str, int], top_k: int = 25) -> List[str]:
    candidates: collections.Counter = collections.Counter()
    for spk in speakers:
        if spk not in ("UNKNOWN", "ASR_LINE") and len(spk) >= 2:
            candidates[spk] += speakers[spk] * 3

    full_cjk = " ".join("".join(CJK_ONLY_RE.findall(str(t["text"]))) for t in turns)
    for seg in full_cjk.split():
        for n in (2, 3):
            if len(seg) < n:
                continue
            for i in range(len(seg) - n + 1):
                gram = seg[i : i + n]
                if gram in COMMON_STOPWORDS:
                    continue
                if any(ch in gram for ch in "的是了我在有和就不人都一个上也说到要去你会着没有好"):
                    continue
                candidates[gram] += 1

    result: List[str] = []
    for term, cnt in candidates.most_common(top_k * 2):
        if cnt >= 3 and term not in result:
            result.append(term)
        if len(result) >= top_k:
            break
    return result


def analyze_source_file(input_path: Path) -> Dict[str, object]:
    text = input_path.read_text(encoding="utf-8", errors="replace")
    parsed = parse_source_text(text)
    turns: List[Dict[str, object]] = parsed["turns"]  # type: ignore[assignment]
    speakers: Dict[str, int] = parsed["speakers"]  # type: ignore[assignment]

    sentence_lengths, _ = extract_sentence_stats(turns)
    sorted_lens = sorted(sentence_lengths)
    total_chars = sum(int(t["chars"]) for t in turns)
    mean_sent = round(sum(sentence_lengths) / max(1, len(sentence_lengths)), 2)
    short_ratio = round(sum(1 for x in sentence_lengths if x <= 15) / max(1, len(sentence_lengths)), 3)

    report = {
        "source_file": input_path.name,
        "detected_format": parsed["detected_format"],
        "total_spoken_chars": total_chars,
        "total_turns": len(turns),
        "total_sentences": len(sentence_lengths),
        "mean_sentence_chars": mean_sent,
        "p10_sentence_chars": round(percentile(sorted_lens, 0.10), 1),
        "p50_sentence_chars": round(percentile(sorted_lens, 0.50), 1),
        "p90_sentence_chars": round(percentile(sorted_lens, 0.90), 1),
        "short_sentence_le15_ratio": short_ratio,
        "top_speakers": speakers,
        "episode_char_counts": parsed["episode_char_counts"],
        "decile_rhythm_curve": compute_decile_curve(turns),
        "candidate_shell_terms": extract_candidate_shell_terms(turns, speakers),
    }
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="原剧客观节奏基线与禁碰外壳词提取器")
    parser.add_argument("--input", required=True, help="原剧文本路径（支持纯ASR台词流或标准剧本）")
    parser.add_argument("--out-json", help="输出分析报告 JSON 路径")
    args = parser.parse_args()

    report = analyze_source_file(Path(args.input))
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out_json:
        out_p = Path(args.out_json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(rendered, encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
