---
name: aigc-short-drama-distiller
description: >-
  Clean-room viral short-drama feature distiller (10 capsules across 5 major monetization sectors),
  2026 NRTA-compliant cross-genre script generator, pacing retention scorer, and multi-engine AIGC
  storyboard compiler (supporting 2D动态漫, 3D国漫, and AI真人短剧 across 即梦/Seedance, 可灵/Kling,
  and ComfyUI pipelines). Activate whenever the user provides a viral short-drama TXT/ASR transcript
  to extract/distill its dramatic mechanics, wants to generate an original short drama across any genre
  without plagiarism/洗稿, audits a script for similarity/compliance/pacing, or compiles scripts into
  character assets and video-generation storyboard prompts.
---

# AIGC Short-Drama Distiller & Multi-Engine Compiler (v0.2)

Under the 2026 NRTA *Micro-Drama Management Measures* (《微短剧发展管理办法》) and platform anti-homogenization algorithms, **1:1 plot cloning ("换皮复刻 / 洗稿套壳")**—such as swapping character names or replacing "empty parachute pack" with "empty scuba tank" while keeping the event chain—triggers filing rejection and takedowns.

Always enforce the **Clean-Room Dual-Stage Architecture**:
1. **Extractor Stage**: Strip 100% of surface nouns, professions, props, settings, and literal phrasing from raw ASR transcripts; preserve **only** mathematical & dramatic invariants in a portable **Viral DNA Capsule**.
2. **Generator & Compiler Stage**: Select or fuse capsules from the **5-Sector × 10-Capsule Library** ([capsules/INDEX.md](./capsules/INDEX.md)), remap onto an **orthogonal worldview**, verify `< 3%` 4-gram overlap + `>= 80/100` viral pacing score, and compile into target **Visual Modality × Video Engine** storyboards.

---

## Step 1: Route the User's Intent & Sector Capsule

Classify the task into one of four execution modes:

1. **Mode A — Viral Transcript Distillation ("给你个爆款台词本，提取/蒸馏特征胶囊")**
   * Run [profile_asr_transcript.py](./scripts/profile_asr_transcript.py) on the raw `.txt` to auto-detect concatenated multi-drama boundaries, acoustic line cadence, and homophone entity clusters.
   * Follow [viral-capsule-schema.md](./references/viral-capsule-schema.md) to write a zero-entity-leakage capsule into `./capsules/<archetype-slug>.md` and register it in [capsules/INDEX.md](./capsules/INDEX.md).
2. **Mode B — Clean-Room Original Script Generation ("用胶囊写一部新题材合规短剧")**
   * Consult [capsules/INDEX.md](./capsules/INDEX.md) to pick 1 primary capsule (or fuse 2 cross-sector capsules) across the **5 Major Sectors**:
     - **板块一（女频清醒断离/灵契清算）**: `asymmetric-betrayal-sober-exit` | `spirit-contract-recall-elder-coda`
     - **板块二（男频末日囤货/系统倍率反杀）**: `doomsday-fortress-resource-inversion` | `multiplier-system-silent-tycoon`
     - **板块三（规则怪谈/民俗百工禁忌悬疑）**: `corrupted-rules-cognitive-breakout` | `folklore-craft-taboo-retribution`
     - **板块四（3D国漫仙侠修真/退宗大比逆袭）**: `shattered-meridian-ancient-inheritance` | `guardian-quits-sect-shield-collapses`
     - **板块五（双重生换牌反杀/年代实业搞钱）**: `double-rebirth-fate-swap-trap` | `era-turning-point-craft-empire`
   * Read **only** the selected capsule(s) (never load raw source `.txt` transcripts into generation context), apply orthogonal domain mapping, embed [nrta-2026-compliance-redlines.md](./references/nrta-2026-compliance-redlines.md), and pass **both** [cleanroom_compliance_audit.py](./scripts/cleanroom_compliance_audit.py) and [score_script_pacing.py](./scripts/score_script_pacing.py).
3. **Mode C — Multi-Modality & Multi-Engine Storyboard Compilation ("转成角色资产库 + 即梦/可灵/ComfyUI 分镜")**
   * Consult [engine-modality-adapters.md](./references/engine-modality-adapters.md) to compile: (1) Locked **3-View Asset Bible**, and (2) Shot-by-shot **Storyboard & Emotion-TTS Pack** (refer to complete multi-sector benchmarks in `../../productions/`).
4. **Mode D — Anti-Plagiarism, 2026 Filing & Pacing Audit ("检查这个剧本有没有洗稿风险、卡审点或节奏拖沓")**
   * Run [cleanroom_compliance_audit.py](./scripts/cleanroom_compliance_audit.py) + [score_script_pacing.py](./scripts/score_script_pacing.py).

---

## Step 2: Visual Modality × Downstream Engine Matrix

Full prompt templates and JSON schemas live in [engine-modality-adapters.md](./references/engine-modality-adapters.md):

| Track Preset | Modality (`--modality`) | Engine (`--engine`) | Best Sectors & Benchmark Productions (`../../productions/`) |
| :--- | :--- | :--- | :--- |
| **Track 1** | `2d-anime` (AI 2D国风动态漫) | `jimeng-seedance` (即梦 Seedance 2.0) | 灵契奇幻、规则怪谈、末日囤货 (`qingnang_herb_spirit`, `polar_shelter_rules`) |
| **Track 2** | `3d-guoman` (AI 3D国漫/UE5风) | `comfyui` (ComfyUI 自动化 JSON) | 仙侠断契、守阵退宗、修真大比 (`qingnang_herb_spirit`, `sect_array_master`) |
| **Track 3** | `live-action` (AI 真人质感短剧) | `kling` (可灵 Kling `Elements`) | 双重生换牌、年代实业逆袭、民俗匠心 (`rebirth_fate_swap`, `era_1992_precision`) |

---

## Step 3: Three-Gate Verification Pipeline

### Gate 1 — Profile Raw ASR Transcripts (Mode A)
```bash
python3 aigc-short-drama/skills/aigc-short-drama-distiller/scripts/profile_asr_transcript.py \
  --input "/path/to/raw_transcript.txt" \
  --out-json "/path/to/profile_report.json"
```

### Gate 2 — Clean-Room Anti-Plagiarism & NRTA 2026 Firewall (Modes B, C, D)
```bash
python3 aigc-short-drama/skills/aigc-short-drama-distiller/scripts/cleanroom_compliance_audit.py \
  --candidate "/path/to/new_script.md" \
  --mode script
```
* **Pass Criteria**: `char_4gram_jaccard < 0.03`, `max_local_window_4gram_overlap < 0.12`, `banned_entity_hits == 0`, `redline_hits == 0`, and explicit `"AI辅助生成"` disclosure present.

### Gate 3 — Viral Pacing & Golden 3s Hook Gate (Modes B, D)
```bash
python3 aigc-short-drama/skills/aigc-short-drama-distiller/scripts/score_script_pacing.py \
  --input "/path/to/new_script.md" \
  --min-score 80
```
* **Pass Criteria**: `total_score >= 80/100` (verifies immediate 3-second conflict/countdown hook, `6–11` char median subtitle cadence, fast speaker switching, and episode-end cliffhanger).
