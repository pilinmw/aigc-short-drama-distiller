# AIGC Short-Drama Distiller (`aigc-short-drama-distiller` v0.2)

> **Clean-Room Viral Micro-Drama Feature Distiller (5 Major Sectors × 10 Capsules), 2026 NRTA-Compliant Script Generator, Pacing Scorer & Multi-Engine Storyboard Compiler**

Under the 2026 *Micro-Drama Management Measures* (《微短剧发展管理办法》) and platform anti-homogenization audits, naive 1:1 plot cloning (**换皮复刻 / 洗稿套壳**)—such as swapping character names or replacing an "empty parachute pack" with an "empty scuba tank" while copying the event chain—triggers filing rejection and takedowns.

**`aigc-short-drama-distiller`** implements a **Clean-Room Dual-Stage Pipeline** packaged as an Agent Skill (`SKILL.md`) + Antigravity Plugin (`plugin.json`):

1. **Stage 0 — Noisy ASR Transcript Profiler (`profile_asr_transcript.py`)**: Automatically splits concatenated multi-drama `.txt` dumps via lexical Jaccard divergence, measures acoustic subtitle cadence (`median chars/line`, `≤12-char ratio`), and clusters ASR homophone entity drift.
2. **Stage 1 — 5-Sector × 10-Capsule Viral DNA Library (`capsules/INDEX.md`)**: Strips 100% of surface nouns, settings, props, and literal phrasing, preserving mathematical & dramatic invariants across **5 major monetization sectors (2 capsules per sector)**:
   - **板块一 · 女频清醒断离与灵契清算**: `asymmetric-betrayal-sober-exit` | `spirit-contract-recall-elder-coda`
   - **板块二 · 男频末日囤货与系统倍率反杀**: `doomsday-fortress-resource-inversion` | `multiplier-system-silent-tycoon`
   - **板块三 · 规则怪谈与民俗百工禁忌悬疑**: `corrupted-rules-cognitive-breakout` | `folklore-craft-taboo-retribution`
   - **板块四 · 3D国漫仙侠修真与守阵退宗逆袭**: `shattered-meridian-ancient-inheritance` | `guardian-quits-sect-shield-collapses`
   - **板块五 · 双重生换牌反杀与年代实业搞钱**: `double-rebirth-fate-swap-trap` | `era-turning-point-craft-empire`
3. **Three-Gate Verification Firewall**:
   - **Anti-Plagiarism & NRTA 2026 Firewall (`cleanroom_compliance_audit.py`)**: Blocks global/local `4-gram` overlap (`< 0.03` / `< 0.12`), banned source entity leaks, and 2026 compliance redlines (vigilante killing, glorified self-harm, celebrity face/voice cloning, missing AIGC watermark).
   - **Viral Pacing & Golden 3s Hook Scorer (`score_script_pacing.py`)**: Scores scripts `0–100` on 3-second conflict/numeric hook density, `6–11` char vertical subtitle cadence, speaker turn velocity, and episode-end cliffhangers (`PASS >= 80/100`).
4. **Stage 2 — Multi-Engine Storyboard Compilation (2+ Complete Productions per Track)**:

| Visual Modality (`--modality`) | Downstream Engine (`--engine`) | Benchmark Productions in `productions/` |
| :--- | :--- | :--- |
| **`2d-anime`** (AI 2D 国风动态漫) | **`jimeng-seedance`** (即梦 / Seedance 2.0) | 1. `qingnang_herb_spirit` (医道灵契召回 · 94分)<br>2. `polar_shelter_rules` (零下70度末日囤货×红字规则 · 90分) |
| **`3d-guoman`** (AI 3D 国漫 / UE5风) | **`comfyui`** (`Flux+PuLID -> Wan2.2 -> IndexTTS`) | 1. `qingnang_herb_spirit` (`04_storyboard_3d_comfyui_manifest.json`)<br>2. `sect_array_master` (仙侠镇魔司卸印退宗 · 93分 + JSON 清单) |
| **`live-action`** (AI 真人质感短剧) | **`kling`** (可灵 Kling `Elements` 85mm流) | 1. `rebirth_fate_swap` (现代商战双重生换牌 · 91分)<br>2. `era_1992_precision` (1992年代精密车床逆袭 · 90分)<br>3. `qingnang_herb_spirit` (古装写实数字演员版) |

---

## Repository Structure

```text
aigc-short-drama-distiller/
├── plugin.json                                           # Antigravity Plugin manifest (v0.2.0)
├── README.md
├── LICENSE
├── skills/
│   └── aigc-short-drama-distiller/
│       ├── SKILL.md                                      # Main workflow, 5-sector router & 3-gate SOP
│       ├── scripts/
│       │   ├── profile_asr_transcript.py                 # Multi-drama ASR splitter & cadence analyzer
│       │   ├── cleanroom_compliance_audit.py             # Sliding-window 4-gram & 2026 NRTA redline firewall
│       │   ├── score_script_pacing.py                    # 0-100 viral 3s hook & subtitle cadence scorer
│       │   └── run_self_test.py                          # 6-stage positive + adversarial regression suite
│       ├── references/
│       │   ├── engine-modality-adapters.md               # 2D/3D/Live-Action × Jimeng/Kling/ComfyUI specs
│       │   ├── viral-capsule-schema.md                   # Desensitization rules & orthogonal domain matrix
│       │   └── nrta-2026-compliance-redlines.md          # 2026 filing & value-orientation safety valves
│       ├── capsules/                                     # 10 Clean-Room capsules across 5 major sectors
│       │   ├── INDEX.md                                  # Master routing matrix & hybrid fusion formulas
│       │   └── *.md                                      # 10 zero-source-text viral DNA capsules
│       └── examples/
│           └── multi-target-demo-ep1.md
└── productions/                                          # 5 full Clean-Room benchmark productions (all >=90/100)
    ├── qingnang_herb_spirit/                             # 板块一：东方医道灵契 (2D即梦 + 真人可灵 + 3D ComfyUI)
    ├── polar_shelter_rules/                              # 板块二×三：末日安全屋×红字规则怪谈 (2D即梦)
    ├── sect_array_master/                                # 板块四：仙侠守阵退宗大阵崩塌 (3D国漫 ComfyUI JSON)
    ├── rebirth_fate_swap/                                # 板块五A：现代商战双重生换牌反杀 (AI真人可灵)
    └── era_1992_precision/                               # 板块五B：1992年代精密机床实业逆袭 (AI真人可灵)
```

---

## Quick Verification

```bash
python3 skills/aigc-short-drama-distiller/scripts/run_self_test.py
```

---

## License

MIT
