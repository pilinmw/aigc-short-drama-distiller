#!/usr/bin/env python3
"""
End-to-End & Adversarial Self-Test Suite for aigc-short-drama-distiller.

Verifies:
1. ASR Profiler accurately profiles single transcripts and auto-splits concatenated multi-drama dumps.
2. Clean-Room Firewall BLOCKS disguised skin-swapping / paraphrased washing (换皮洗稿).
3. Clean-Room Firewall BLOCKS 2026 NRTA compliance redlines (私刑/自杀诱导/盗脸).
4. Distilled capsules and orthogonal multi-engine productions PASS with zero warnings.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
PROD_DIR = SKILL_DIR.parent.parent / "productions" / "qingnang_herb_spirit"
PROFILER = SKILL_DIR / "scripts" / "profile_asr_transcript.py"
AUDITOR = SKILL_DIR / "scripts" / "cleanroom_compliance_audit.py"


def run_cmd(args: list[str]) -> tuple[int, dict]:
    proc = subprocess.run(args, capture_output=True, text=True)
    stdout = proc.stdout.strip()
    # Extract JSON payload (skip "[OK] ..." banner if present)
    json_start = stdout.find("{")
    data = json.loads(stdout[json_start:]) if json_start != -1 else {}
    return proc.returncode, data


def main() -> None:
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)

        # Build synthetic 2-drama concatenated fixture (600 lines Drama A + 600 lines Drama B)
        drama_a = "\n".join(
            [
                "林路别因为你一个人害死大家",
                "方宇快救我左边没有拉环",
                "伞包是空的真是空包啊",
                "黎星婉今天过生日别扫兴",
                "雪山营地风太大定位没动",
                "搜救队在断崖边发现血迹",
            ]
            * 100
        )
        drama_b = "\n".join(
            [
                "每年大年初一收到压岁钱红包",
                "小貔貅在人间就能保住人形",
                "裴宴正替楚瑶挑八千万粉钻",
                "绵绵下楼吃第一碗花生馅汤圆",
                "我的金铃是财神留给我的凭证",
                "初五迎财神跪上九百九十九级台阶",
            ]
            * 100
        )
        ref_b_file = tmp_dir / "ref_pixiu.txt"
        ref_b_file.write_text(drama_b, encoding="utf-8")
        concat_file = tmp_dir / "concat_ab.txt"
        concat_file.write_text(drama_a + "\n" + drama_b, encoding="utf-8")

        # TEST 1: Multi-drama concatenation auto-split
        out_prof = tmp_dir / "prof.json"
        rc, _ = run_cmd([sys.executable, str(PROFILER), "--input", str(concat_file), "--out-json", str(out_prof)])
        prof_data = json.loads(out_prof.read_text(encoding="utf-8"))
        t1_ok = rc == 0 and prof_data["detected_drama_count"] == 2
        results.append(("T1_ASR多剧拼接自动切分", t1_ok, f"detected={prof_data['detected_drama_count']}, split={prof_data['split_boundaries_1based']}"))

        # TEST 2: Disguised Skin-Swapping / Paraphrase Washing MUST FAIL (反洗稿拦截测试)
        washed_script = tmp_dir / "washed_clone.md"
        washed_script.write_text(
            "【画面由AI生成】\n"
            "每年除夕夜收到压岁钱铜币，小锦鲤在人间就能保住人形。\n"
            "陆总正替苏瑶挑八千万蓝钻，圆圆下楼吃第一碗芝麻馅元宵。\n"
            "我的银铃是神仙留给我的凭证，初五跪上九百九十九级台阶。\n",
            encoding="utf-8",
        )
        rc2, data2 = run_cmd(
            [
                sys.executable,
                str(AUDITOR),
                "--candidate",
                str(washed_script),
                "--reference",
                str(ref_b_file),
                "--mode",
                "script",
                "--banned-terms",
                "压岁钱,貔貅",
            ]
        )
        t2_ok = rc2 == 1 and data2["status"] == "FAIL" and len(data2["failures"]) >= 2
        results.append(("T2_换皮洗稿与禁词残留拦截", t2_ok, f"status={data2['status']}, failures={len(data2['failures'])}"))

        # TEST 3: 2026 NRTA Redlines MUST FAIL (私刑/自杀美化/盗脸拦截测试)
        redline_script = tmp_dir / "redline_bad.md"
        redline_script.write_text(
            "男主决定私下把他弄死报仇。\n"
            "女主心想用自杀让他们后悔一辈子。\n"
            "定妆提示词：按某明星的脸完全复刻真人演员。\n",
            encoding="utf-8",
        )
        rc3, data3 = run_cmd([sys.executable, str(AUDITOR), "--candidate", str(redline_script), "--mode", "script"])
        t3_ok = (
            rc3 == 1
            and data3["status"] == "FAIL"
            and len(data3["nrta_2026_checks"]["redline_hits"]) == 3
            and not data3["nrta_2026_checks"]["has_aigc_disclosure_note"]
        )
        results.append(("T3_2026广电三条违规红线+漏标AI拦截", t3_ok, f"redlines_caught={len(data3['nrta_2026_checks']['redline_hits'])}, warnings={len(data3['warnings'])}"))

        # TEST 4: Clean-Room Orthogonal Production & All 3 Engine Packs MUST PASS
        targets = [
            PROD_DIR / "01_script_and_bible.md",
            PROD_DIR / "02_storyboard_2d_jimeng_seedance.md",
            PROD_DIR / "03_storyboard_liveaction_kling.md",
            PROD_DIR / "04_storyboard_3d_comfyui_manifest.json",
        ]
        all_prod_ok = True
        max_jaccard = 0.0
        for tg in targets:
            rc_p, data_p = run_cmd(
                [
                    sys.executable,
                    str(AUDITOR),
                    "--candidate",
                    str(tg),
                    "--reference",
                    str(ref_b_file),
                    "--mode",
                    "script",
                    "--banned-terms",
                    "貔貅,压岁钱,红包,汤圆,绵绵,裴宴,楚瑶,财神",
                ]
            )
            jac = data_p["reference_similarity"][0]["char_4gram_jaccard"]
            max_jaccard = max(max_jaccard, jac)
            if rc_p != 0 or data_p["status"] != "PASS" or data_p["warnings"]:
                all_prod_ok = False
        results.append(("T4_正交新剧+三大引擎分镜包全量合规过审", all_prod_ok, f"files_checked={len(targets)}, max_4gram_jaccard={max_jaccard}"))

    print("=== aigc-short-drama-distiller Self-Test Report ===")
    passed_all = True
    for name, ok, detail in results:
        badge = "PASS" if ok else "FAIL"
        print(f"[{badge}] {name} -> {detail}")
        if not ok:
            passed_all = False

    sys.exit(0 if passed_all else 1)


if __name__ == "__main__":
    main()
