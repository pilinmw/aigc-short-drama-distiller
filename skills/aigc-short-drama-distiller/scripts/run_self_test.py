#!/usr/bin/env python3
"""
End-to-End & Adversarial Self-Test Suite for aigc-short-drama-distiller (v0.2).

Verifies:
1. ASR Profiler accurately splits concatenated multi-drama transcripts.
2. Clean-Room Firewall BLOCKS disguised skin-swapping / paraphrased washing (换皮洗稿).
3. Clean-Room Firewall BLOCKS 2026 NRTA compliance redlines (私刑/自杀诱导/盗脸).
4. All 10 Clean-Room Capsules across the 5 Major Sectors pass zero-leakage compliance checks.
5. All 5 Multi-Engine Benchmark Productions (covering 2D×Jimeng, 3D×ComfyUI, LiveAction×Kling)
   pass BOTH Clean-Room Compliance AND >=80/100 Viral Pacing Retention Scorer.
6. Pacing Scorer accurately rejects slow/bloated non-viral exposition drafts.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
PROD_ROOT = SKILL_DIR.parent.parent / "productions"
CAPSULE_DIR = SKILL_DIR / "capsules"
PROFILER = SKILL_DIR / "scripts" / "profile_asr_transcript.py"
AUDITOR = SKILL_DIR / "scripts" / "cleanroom_compliance_audit.py"
SCORER = SKILL_DIR / "scripts" / "score_script_pacing.py"

BANNED_SOURCE_TERMS = "跳伞,降落伞,伞包,林路,黎星婉,方宇,谢池,貔貅,小皮兄,压岁钱,绵绵,裴宴,楚瑶,财神,百福披肩"


def run_cmd(args: list[str]) -> tuple[int, dict]:
    proc = subprocess.run(args, capture_output=True, text=True)
    stdout = proc.stdout.strip()
    json_start = stdout.find("{")
    data = json.loads(stdout[json_start:]) if json_start != -1 else {}
    return proc.returncode, data


def main() -> None:
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)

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

        # T1: Multi-drama auto-split
        out_prof = tmp_dir / "prof.json"
        rc1, _ = run_cmd([sys.executable, str(PROFILER), "--input", str(concat_file), "--out-json", str(out_prof)])
        prof_data = json.loads(out_prof.read_text(encoding="utf-8"))
        results.append(
            (
                "T1_ASR多剧拼接自动切分",
                rc1 == 0 and prof_data["detected_drama_count"] == 2,
                f"detected={prof_data['detected_drama_count']}, split={prof_data['split_boundaries_1based']}",
            )
        )

        # T2: Skin-swapping plagiarism block
        washed = tmp_dir / "washed.md"
        washed.write_text(
            "【画面由AI生成】\n每年除夕夜收到压岁钱铜币，小锦鲤在人间就能保住人形。\n"
            "陆总正替苏瑶挑八千万蓝钻，圆圆下楼吃第一碗芝麻馅元宵。\n",
            encoding="utf-8",
        )
        rc2, d2 = run_cmd(
            [sys.executable, str(AUDITOR), "--candidate", str(washed), "--reference", str(ref_b_file), "--banned-terms", "压岁钱,貔貅"]
        )
        results.append(("T2_换皮洗稿与禁词拦截", rc2 == 1 and d2["status"] == "FAIL", f"failures={len(d2['failures'])}"))

        # T3: 2026 NRTA Redlines block
        redline = tmp_dir / "redline.md"
        redline.write_text(
            "男主决定私下把他弄死报仇。\n女主心想用自杀让他们后悔一辈子。\n按某明星的脸完全复刻真人演员。\n",
            encoding="utf-8",
        )
        rc3, d3 = run_cmd([sys.executable, str(AUDITOR), "--candidate", str(redline), "--mode", "script"])
        results.append(
            (
                "T3_2026广电红线+漏标AI拦截",
                rc3 == 1 and len(d3["nrta_2026_checks"]["redline_hits"]) == 3,
                f"redlines={len(d3['nrta_2026_checks']['redline_hits'])}, warnings={len(d3['warnings'])}",
            )
        )

        # T4: Verify all 10 Clean-Room Capsules across 5 Major Sectors
        capsule_files = sorted(p for p in CAPSULE_DIR.glob("*.md") if p.name != "INDEX.md")
        cap_ok = len(capsule_files) == 10
        for cf in capsule_files:
            rc_c, dc = run_cmd(
                [sys.executable, str(AUDITOR), "--candidate", str(cf), "--mode", "capsule", "--banned-terms", BANNED_SOURCE_TERMS]
            )
            if rc_c != 0 or dc["status"] != "PASS":
                cap_ok = False
        results.append(("T4_五大板块10枚净室胶囊零残留校验", cap_ok, f"capsules_verified={len(capsule_files)}"))

        # T5: Verify all 5 Multi-Engine Productions (Compliance + JSON + Pacing >= 80)
        prod_scripts = [
            PROD_ROOT / "qingnang_herb_spirit" / "01_script_and_bible.md",
            PROD_ROOT / "polar_shelter_rules" / "01_script_and_jimeng_pack.md",
            PROD_ROOT / "sect_array_master" / "01_script_and_bible.md",
            PROD_ROOT / "rebirth_fate_swap" / "01_script_and_kling_pack.md",
            PROD_ROOT / "era_1992_precision" / "01_script_and_kling_pack.md",
        ]
        json_manifests = [
            PROD_ROOT / "qingnang_herb_spirit" / "04_storyboard_3d_comfyui_manifest.json",
            PROD_ROOT / "sect_array_master" / "02_comfyui_3d_manifest.json",
        ]

        prod_ok = True
        scores_summary = []
        for ps in prod_scripts:
            rc_a, da = run_cmd(
                [
                    sys.executable,
                    str(AUDITOR),
                    "--candidate",
                    str(ps),
                    "--reference",
                    str(ref_b_file),
                    "--mode",
                    "script",
                    "--banned-terms",
                    BANNED_SOURCE_TERMS,
                ]
            )
            rc_s, ds = run_cmd([sys.executable, str(SCORER), "--input", str(ps), "--min-score", "80"])
            scores_summary.append(f"{ps.parent.name}:{ds.get('total_score')}")
            if rc_a != 0 or da["status"] != "PASS" or da["warnings"] or rc_s != 0:
                prod_ok = False
                print(f"  [DEBUG FAIL] {ps}: audit_rc={rc_a} warnings={da.get('warnings')} pacing={ds}")

        for jm in json_manifests:
            parsed_j = json.loads(jm.read_text(encoding="utf-8"))
            if not parsed_j.get("shots"):
                prod_ok = False

        results.append(
            (
                "T5_五部全赛道样片合规+节奏评分(>=80)+JSON校验",
                prod_ok,
                ", ".join(scores_summary),
            )
        )

        # T6: Slow/bloated non-viral script MUST FAIL pacing gate
        bloated = tmp_dir / "bloated_slow.md"
        bloated.write_text(
            "```\n"
            + "\n".join(
                [
                    "路人甲：今天天气真不错啊我们坐在公园的长椅上慢慢聊一聊人生的哲学与理想吧不要着急慢慢说。"
                ]
                * 12
            )
            + "\n```\n",
            encoding="utf-8",
        )
        rc6, d6 = run_cmd([sys.executable, str(SCORER), "--input", str(bloated), "--min-score", "80"])
        results.append(("T6_拖沓水词剧本节奏门禁拦截", rc6 == 1 and d6["status"] == "FAIL", f"bloated_score={d6.get('total_score')}"))

    print("=== aigc-short-drama-distiller v0.2 Self-Test Report ===")
    passed_all = True
    for name, ok, detail in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name} -> {detail}")
        if not ok:
            passed_all = False

    sys.exit(0 if passed_all else 1)


if __name__ == "__main__":
    main()
