# AIGC Short-Drama Distiller (`aigc-short-drama-distiller` v0.3)

> **Clean-Room Viral Micro-Drama Feature Distiller (`45,073`-Line Empirical Corpus $\rightarrow$ 10 Sector Capsules), Full-Length `~1,000`-Line `.txt` Script Generator & Multi-Engine Storyboard Compiler**

Under the 2026 *Micro-Drama Management Measures* (《微短剧发展管理办法》) and platform anti-homogenization audits, naive 1:1 plot cloning (**换皮复刻 / 洗稿套壳**)—such as swapping character names or replacing signature props while copying the event chain—triggers filing rejection and takedowns.

**`aigc-short-drama-distiller`** implements a **Clean-Room Dual-Stage Pipeline** trained empirically across **20 full-length vertical short-drama & genre transcripts (`45,073` spoken clauses / `398,777` characters across 5 major monetization sectors, 100% anonymized into statistical curves with zero source text retention)**:

1. **Empirical Corpus Profiler & Telemetry Distiller (`profile_asr_transcript.py`, `train_corpus_telemetry.py`)**:
   - Auto-splits concatenated multi-drama `.txt` dumps, clusters ASR homophone drift, and extracts anonymized 10-decile dramatic tension curves ([empirical-corpus-telemetry.json](./skills/aigc-short-drama-distiller/references/empirical-corpus-telemetry.json)).
2. **5 Major Sectors × 2 Deep Capsules = 10 Empirical Viral DNA Capsules ([capsules/INDEX.md](./skills/aigc-short-drama-distiller/capsules/INDEX.md))**:
   - **板块一 · 女频清醒断离与灵契清算**: `asymmetric-betrayal-sober-exit` | `spirit-contract-recall-elder-coda`
   - **板块二 · 男频末日囤货与系统倍率反杀**: `doomsday-fortress-resource-inversion` | `multiplier-system-silent-tycoon`
   - **板块三 · 规则怪谈与民俗百工禁忌悬疑**: `corrupted-rules-cognitive-breakout` | `folklore-craft-taboo-retribution`
   - **板块四 · 3D国漫仙侠修真与守阵退宗逆袭**: `shattered-meridian-ancient-inheritance` | `guardian-quits-sect-shield-collapses`
   - **板块五 · 双重生换牌反杀与年代实业搞钱**: `double-rebirth-fate-swap-trap` | `era-turning-point-craft-empire`
3. **Full-Length `~1,000`-Line `.txt` 5-Act Relay Generation & Three-Gate Firewall**:
   - Eliminates LLM short-summary truncation via a **5-Act Relay Protocol (`~200` lines/act)** enforced by `score_script_pacing.py --full-drama` (`>= 900` spoken clauses, `>= 6,800` CJK chars, `>= 80/100` retention score) and `cleanroom_compliance_audit.py` (`< 0.03` 4-gram Jaccard, zero source entity leakage, 2026 NRTA legal/value safety valves).

---

## Six Full-Length 15-Episode `.txt` Benchmark Productions (`5,958` Spoken Lines / `51,373` Chars)

Every benchmark in `productions/` includes a **complete, unpadded `~1,000`-line (`~8,500`-char) 15-episode pure `.txt` spoken transcript** (`>99.3%` unique lines) paired with locked 3-View Asset Bibles and downstream engine storyboards:

| Production Folder | Sector & Capsule | Full `.txt` Scale | Target Modality × Engine Pack |
| :--- | :--- | :--- | :--- |
| `productions/qingnang_herb_spirit/` | 板块一 · 东方医道灵契召回 | **`1,025` lines / `8,342` chars** | `2d-anime × jimeng-seedance` + `live-action × kling` + `3d-guoman × comfyui` |
| `productions/polar_shelter_rules/` | 板块二×三 · 零下70度安全舱红字守则 | **`981` lines / `8,842` chars** | `2d-anime × jimeng-seedance` |
| `productions/folklore_taboo_carpenter/` | 板块三 · 非遗木作鲁班尺三不接 | **`996` lines / `8,463` chars** | `2d-anime × jimeng-seedance` |
| `productions/sect_array_master/` | 板块四 · 仙侠镇魔司卸印退宗 | **`991` lines / `8,588` chars** | `3d-guoman × comfyui` (`02_comfyui_3d_manifest.json`) |
| `productions/rebirth_fate_swap/` | 板块五A · 现代商战双重生换牌 | **`989` lines / `8,641` chars** | `live-action × kling` (`Elements` 85mm流) |
| `productions/era_1992_precision/` | 板块五B · 1992年代精密车床逆袭 | **`976` lines / `8,497` chars** | `live-action × kling` (90年代怀旧胶片流) |

---

## Quick Verification

```bash
# Run the 7-stage positive, full-scale (~6,000-line TXT) & adversarial firewall test suite:
python3 skills/aigc-short-drama-distiller/scripts/run_self_test.py
```

---

## License

MIT
