---
name: aigc-short-drama-distiller
description: >-
  Clean-room viral short-drama feature distiller (10 empirical capsules across 5 major monetization
  sectors), 2026 NRTA-compliant cross-genre full-length (~1,000-line) script generator, pacing retention
  scorer, and multi-engine AIGC storyboard compiler (supporting 2D动态漫, 3D国漫, and AI真人短剧 across
  即梦/Seedance, 可灵/Kling, and ComfyUI pipelines). Activate whenever the user provides a viral
  short-drama TXT/ASR transcript to extract/distill its dramatic mechanics, wants to generate an original
  short drama across any genre without plagiarism/洗稿, audits a script for similarity/compliance/pacing,
  or compiles scripts into character assets and video-generation storyboard prompts.
---

# AIGC Short-Drama Distiller & Multi-Engine Compiler (v0.3)

Under the 2026 NRTA *Micro-Drama Management Measures* (《微短剧发展管理办法》) and platform anti-homogenization algorithms, **1:1 plot cloning ("换皮复刻 / 洗稿套壳")**—such as swapping character names or replacing "empty parachute pack" with "empty scuba tank" while keeping the event chain—triggers filing rejection and takedowns.

Always enforce the **Clean-Room Dual-Stage Architecture** calibrated by anonymized empirical telemetry ([empirical-corpus-telemetry.json](./references/empirical-corpus-telemetry.json), distilled from **`20` full-length multi-sector transcripts, `45,073` spoken lines, and `398,777` characters** via [train_corpus_telemetry.py](./scripts/train_corpus_telemetry.py) with zero copyrighted titles, entities, or text quotes):
1. **Extractor Stage**: Strip 100% of surface nouns, professions, props, settings, and literal phrasing from raw ASR transcripts; preserve **only** mathematical & dramatic invariants (decile tension curves, `p50 = 7–8` char subtitle cadence, `<= 12` char ratios, relational blind spots, and paywall cliffhanger schedules) in a portable **Viral DNA Capsule**.
2. **Generator & Compiler Stage**: Select or fuse capsules from the **5-Sector × 10-Capsule Library** ([capsules/INDEX.md](./capsules/INDEX.md)), remap onto an **orthogonal worldview**, generate full-length `900–1,150` line (`>= 6,800` CJK chars) 15-episode spoken `.txt` scripts via the **5-Act Relay Generation Protocol**, verify `< 3%` 4-gram overlap + `>= 80/100` viral pacing score, and compile into target **Visual Modality × Video Engine** storyboards.

---

## Step 1: Route the User's Intent & Sector Capsule

Classify the task into one of four execution modes:

1. **Mode A — Viral Transcript Distillation & Telemetry Calibration ("给你个爆款台词本，提取/蒸馏特征胶囊")**
   * Run [profile_asr_transcript.py](./scripts/profile_asr_transcript.py) on raw `.txt` files to auto-detect concatenated multi-drama boundaries, acoustic line cadence, and homophone entity clusters; when updating multi-drama sector priors, run [train_corpus_telemetry.py](./scripts/train_corpus_telemetry.py) to refresh [empirical-corpus-telemetry.json](./references/empirical-corpus-telemetry.json) in strict anonymized clean-room mode.
   * Follow [viral-capsule-schema.md](./references/viral-capsule-schema.md) to write a `75–100` line zero-entity-leakage capsule (with anonymized empirical provenance, `4–5` role blind-spot matrix, `4–5` quantified micro-knife operators + abstract rhetoric slots, and a full 15-episode paywall hook schedule) into `./capsules/<archetype-slug>.md` and register it in [capsules/INDEX.md](./capsules/INDEX.md).
2. **Mode B — Clean-Room Original Full-Length Script Generation ("用胶囊写一部新题材合规短剧")**
   * Consult [capsules/INDEX.md](./capsules/INDEX.md) and [empirical-corpus-telemetry.json](./references/empirical-corpus-telemetry.json) to pick 1 primary capsule (or fuse 2 cross-sector capsules) across the **5 Major Sectors**:
     - **板块一（女频清醒断离/灵契清算，`s1_betrayal_spirit`）**: `asymmetric-betrayal-sober-exit` | `spirit-contract-recall-elder-coda`
     - **板块二（男频末日囤货/系统倍率反杀，`s2_doomsday_system`）**: `doomsday-fortress-resource-inversion` | `multiplier-system-silent-tycoon`
     - **板块三（规则怪谈/民俗百工禁忌悬疑，`s3_rules_folklore`）**: `corrupted-rules-cognitive-breakout` | `folklore-craft-taboo-retribution`
     - **板块四（3D国漫仙侠修真/退宗大比逆袭，`s4_xianxia_sect`）**: `shattered-meridian-ancient-inheritance` | `guardian-quits-sect-shield-collapses`
     - **板块五（双重生换牌反杀/年代实业搞钱，`s5_rebirth_era`）**: `double-rebirth-fate-swap-trap` | `era-turning-point-craft-empire`
   * Read **only** the selected capsule(s) (never load raw source `.txt` transcripts into generation context), apply orthogonal domain mapping, execute the **Full-Length `~1,000`-Line `.txt` 5-Act Relay Generation Protocol** below, embed [nrta-2026-compliance-redlines.md](./references/nrta-2026-compliance-redlines.md), and pass **both** [cleanroom_compliance_audit.py](./scripts/cleanroom_compliance_audit.py) and [score_script_pacing.py](./scripts/score_script_pacing.py) (`--full-drama`).
3. **Mode C — Multi-Modality & Multi-Engine Storyboard Compilation ("转成角色资产库 + 即梦/可灵/ComfyUI 分镜")**
   * Consult [engine-modality-adapters.md](./references/engine-modality-adapters.md) to compile: (1) Locked **3-View Asset Bible**, and (2) Shot-by-shot **Storyboard & Emotion-TTS Pack** (refer to complete multi-sector benchmarks in `../../productions/`).
4. **Mode D — Anti-Plagiarism, 2026 Filing & Pacing Audit ("检查这个剧本有没有洗稿风险、卡审点或节奏拖沓")**
   * Run [cleanroom_compliance_audit.py](./scripts/cleanroom_compliance_audit.py) + [score_script_pacing.py](./scripts/score_script_pacing.py) (add `--full-drama` when auditing full 15-episode deliverables).

---

## Step 2: Full-Length `~1,000`-Line `.txt` 5-Act Relay Generation Protocol (Mandatory for 15-Ep Deliverables)

> **ANTI-TRUNCATION MANDATE**: Full 15-episode short-drama `.txt` deliverables **MUST NEVER** be compressed into 30–80 line summaries, outlines, or abridged demo snippets. Single-shot LLM generation often truncates long transcripts prematurely; therefore, always generate full-length spoken `.txt` transcripts (`900–1,150` lines, `>= 6,800` CJK characters, median `7–8` chars/clause, `>= 80%` clauses `<= 12` chars) using **5 sequential relay `write_file` calls**:

1. **Relay Pass 1 — Act I (`Ep 1–3`, `p: 0.00–0.20`, `~200` lines, `write_file` with `Overwrite=True`)**:
   * Include the mandatory `【AI辅助创作声明】` header line, open with a 3-second countdown/asymmetry hook in lines 1–10, deliver all `Ep 1–2` conflict escalations, and hard-cut right at the **`Ep 3` Free-Trial Cliffhanger** (`免费试看终极钩子`).
2. **Relay Pass 2 — Act II (`Ep 4–6`, `p: 0.20–0.40`, `~200` lines, `write_file` with `Append=True`)**:
   * Immediately pay off the `Ep 3` cliffhanger via objective evidence or counter-move (no fake cliffhangers), escalate secondary stakes across `Ep 4–5`, and hard-cut at peak unresolved tension on the **`Ep 6` First Paywall Climax (`💰 首个核心付费卡点`)**.
3. **Relay Pass 3 — Act III (`Ep 7–9`, `p: 0.40–0.60`, `~200` lines, `write_file` with `Append=True`)**:
   * Redeem the `Ep 6` paywall expectation immediately in `Ep 7`, execute a "two steps forward, one step back" storm escalation with one brief emotional breathing scene, and set up the mid-series trap.
4. **Relay Pass 4 — Act IV (`Ep 10–12`, `p: 0.60–0.80`, `~200` lines, `write_file` with `Append=True`)**:
   * Land the **`Ep 10` Mid-Paywall Reversal (`💰 中段付费大反转卡点`)**, trigger core micro-knife operators (e.g., `DE_SCAPEGOAT`, mother-patent/master-art suppression, or third-path rule exploit), and push into the `Ep 11–12` storm showdown.
5. **Relay Pass 5 — Act V (`Ep 13–15`, `p: 0.80–1.00`, `~200` lines, `write_file` with `Append=True`)**:
   * Complete the `Ep 13` ultimate public reckoning, then close `Ep 14–15` with **official legal/institutional adjudication**, grounded realistic consequences, and warm forward-looking emotional resonance (`900–1,150` pure spoken dialogue/cue lines total).

---

## Step 3: Visual Modality × Downstream Engine Matrix

Full prompt templates and JSON schemas live in [engine-modality-adapters.md](./references/engine-modality-adapters.md):

| Track Preset | Modality (`--modality`) | Engine (`--engine`) | Best Sectors & Benchmark Productions (`../../productions/`) |
| :--- | :--- | :--- | :--- |
| **Track 1** | `2d-anime` (AI 2D国风动态漫) | `jimeng-seedance` (即梦 Seedance 2.0) | 灵契奇幻、规则怪谈、末日囤货 (`qingnang_herb_spirit`, `polar_shelter_rules`) |
| **Track 2** | `3d-guoman` (AI 3D国漫/UE5风) | `comfyui` (ComfyUI 自动化 JSON) | 仙侠断契、守阵退宗、修真大比 (`qingnang_herb_spirit`, `sect_array_master`) |
| **Track 3** | `live-action` (AI 真人质感短剧) | `kling` (可灵 Kling `Elements`) | 双重生换牌、年代实业逆袭、民俗匠心 (`rebirth_fate_swap`, `era_1992_precision`) |

---

## Step 4: Three-Gate Verification Pipeline

### Gate 1 — Profile Raw ASR Transcripts & Refresh Anonymized Corpus Telemetry (Mode A)
```bash
python3 aigc-short-drama/skills/aigc-short-drama-distiller/scripts/profile_asr_transcript.py \
  --input "/path/to/raw_transcript.txt" \
  --out-json "/path/to/profile_report.json"

python3 aigc-short-drama/skills/aigc-short-drama-distiller/scripts/train_corpus_telemetry.py \
  --out-json "aigc-short-drama/skills/aigc-short-drama-distiller/references/empirical-corpus-telemetry.json"
```

### Gate 2 — Clean-Room Anti-Plagiarism & NRTA 2026 Firewall (Modes A, B, C, D)
```bash
python3 aigc-short-drama/skills/aigc-short-drama-distiller/scripts/cleanroom_compliance_audit.py \
  --candidate "/path/to/new_script_or_capsule" \
  --mode script
```
* **Pass Criteria**: `char_4gram_jaccard < 0.03`, `max_local_window_4gram_overlap < 0.12`, `banned_entity_hits == 0`, `redline_hits == 0`, and explicit `"AI辅助生成"` disclosure present (use `--mode capsule` when auditing `./capsules/*.md`).

### Gate 3 — Viral Pacing, Golden 3s Hook & Full-Length Scale Gate (Modes B, D)
```bash
python3 aigc-short-drama/skills/aigc-short-drama-distiller/scripts/score_script_pacing.py \
  --input "/path/to/full_15ep_transcript.txt" \
  --min-score 80 \
  --full-drama
```
* **Pass Criteria**: `total_score >= 80/100`, and under `--full-drama`: `spoken_clause_count >= 900` (`900–1,150` target) and `total_cjk_chars >= 6,800` (verifies 3-second opening hook, `6–11` char median subtitle cadence, fast speaker alternation, and cliffhanger density without truncation).
