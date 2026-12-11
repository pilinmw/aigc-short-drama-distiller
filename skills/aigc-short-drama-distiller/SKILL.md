---
name: aigc-short-drama-distiller
description: >-
  Clean-room viral short-drama feature distiller, cross-genre compliant script generator,
  and multi-engine AIGC storyboard compiler (supporting 2D动态漫, 3D国漫, and AI真人短剧 across
  即梦/Seedance, 可灵/Kling, and ComfyUI pipelines). Activate whenever the user provides a viral
  short-drama TXT/ASR transcript to extract/distill its dramatic mechanics, wants to generate a
  2026 NRTA-compliant original short drama from distilled viral capsules without plagiarism/洗稿,
  audits a script for similarity/compliance risks, or compiles scripts into character assets and
  video-generation storyboard prompts.
---

# AIGC Short-Drama Distiller & Multi-Engine Compiler

Under the 2026 NRTA *Micro-Drama Management Measures* (《微短剧发展管理办法》) and platform anti-homogenization algorithms, **1:1 plot cloning ("换皮复刻 / 洗稿套壳")**—such as swapping character names or replacing "empty parachute pack" with "empty scuba tank" while keeping the event chain—triggers filing rejection and takedowns.

Always enforce the **Clean-Room Dual-Stage Architecture**:
1. **Extractor Stage**: Strip 100% of surface nouns, professions, props, settings, and literal phrasing from raw ASR transcripts; preserve **only** mathematical & dramatic invariants in a portable **Viral DNA Capsule**.
2. **Generator & Compiler Stage**: Remap the abstract capsule onto an **orthogonal worldview**, verify `< 8%` N-gram overlap and 2026 NRTA safety valves, and compile into target-specific **Visual Modality × Video Engine** storyboards.

---

## Step 1: Route the User's Intent & Target Profile

Classify the task into one of four execution modes:

1. **Mode A — Viral Transcript Distillation ("给你个爆款台词本，提取/蒸馏特征胶囊")**
   * Run [profile_asr_transcript.py](./scripts/profile_asr_transcript.py) on the raw `.txt` to auto-detect concatenated multi-drama boundaries, acoustic line cadence, and homophone entity clusters.
   * Follow [viral-capsule-schema.md](./references/viral-capsule-schema.md) to write a zero-entity-leakage capsule into `./capsules/<archetype-slug>.md`.
2. **Mode B — Clean-Room Original Script Generation ("用胶囊写一部新题材合规短剧")**
   * Read **only** the selected capsule in `./capsules/` (never load the raw source `.txt` into generation context).
   * Select an **orthogonal worldview** using the orthogonal domain rules in [viral-capsule-schema.md](./references/viral-capsule-schema.md).
   * Embed mandatory safety valves from [nrta-2026-compliance-redlines.md](./references/nrta-2026-compliance-redlines.md).
   * Validate the generated script against source transcripts using [cleanroom_compliance_audit.py](./scripts/cleanroom_compliance_audit.py).
3. **Mode C — Multi-Modality & Multi-Engine Storyboard Compilation ("转成角色资产库 + 即梦/可灵/ComfyUI 分镜")**
   * Consult [engine-modality-adapters.md](./references/engine-modality-adapters.md) to match **Visual Modality** $\times$ **Target Engine** (see the Target Routing Matrix below).
   * Output: (1) Locked **Character / Scene / Prop Asset Bible** (3-view anchor prompts), and (2) Shot-by-shot **Storyboard & Emotion-TTS Table / JSON**.
4. **Mode D — Anti-Plagiarism & 2026 Filing Audit ("检查这个剧本有没有洗稿痕迹或广电卡审风险")**
   * Run [cleanroom_compliance_audit.py](./scripts/cleanroom_compliance_audit.py) and audit against [nrta-2026-compliance-redlines.md](./references/nrta-2026-compliance-redlines.md).

---

## Step 2: Visual Modality × Downstream Engine Matrix

Whenever compiling assets or storyboards (or when choosing an orthogonal worldview in Mode B), select or combine presets from these two orthogonal axes. Full prompt syntax templates and JSON schemas live in [engine-modality-adapters.md](./references/engine-modality-adapters.md):

### Axis 1: Visual Modality (`--modality`)

| Modality ID | Target Form | Best Orthogonal Genres | Core Visual Strategy |
| :--- | :--- | :--- | :--- |
| `2d-anime` | **AI 2D 动态漫 / 国风二次元** | 都市奇幻、系统觉醒、民俗志怪、校园/职场逆袭 | High-contrast cel shading, split-panel reaction cuts, particle aura VFX, exaggerated pupil/micro-expression shifts; highest tolerance & lowest cost. |
| `3d-guoman` | **AI 3D 国漫 / UE5 修仙风** | 仙侠铸剑、玄幻宗门、古风权谋、机甲科幻 | Unreal Engine 5 PBR rendering, volumetric fog/god-rays, silk/hair physics, grand architectural scale (`9:16` vertical depth). |
| `live-action` | **AI 真人质感短剧** | 现代悬疑、非遗匠人、医疗律政、年代家庭 | 35mm/85mm cinema prime DOF, natural skin micro-texture, restrained physical blocking. **Strict Compliance**: Synthetic anchor faces only—zero celebrity/real-person likeness ("严禁盗脸"). |

### Axis 2: Downstream Video/Image Engine (`--engine`)

| Engine ID | Target Platform | Prompt Architecture & Consistency Mechanism |
| :--- | :--- | :--- |
| `jimeng-seedance` | **即梦 AI / Seedance 2.0** | **Native Chinese Temporal Syntax**: `@主体参考图` + `[景别/机位]` + `[前2秒起势动作 -> 后3秒情绪/物理落点]` + `[光影色调]` + `[运镜指令]`. Excels at Eastern aesthetics, subtle emotional acting, and first/last-frame (`首尾帧`) transitions. |
| `kling` | **可灵 AI (Kling)** | **Physics & Subject-Binding Syntax**: `Elements 多图主体绑定 [角色ID + 核心道具ID]` + `[Camera Motion]` + `[Subject Anchor]` + `[Cause-and-Effect Physical Motion]` + `[Lens & Lighting]` + explicit `Negative Prompt`. Excels at `live-action` facial tension and realistic physics dynamics. |
| `comfyui` | **ComfyUI 自动化工业流** | **Structured Batch JSON (`storyboard_manifest.json`)**: Machine-readable payload specifying `char_lora / pulid_ref`, `seed`, `keyframe_prompt_en` (Flux/SDXL), `i2v_motion_prompt_en` (Wan2.1/Wan2.2/CogVideoX), `camera_lora`, and `tts_payload` (CosyVoice/IndexTTS emotion vector + pause ms). |

> **Default Selection Rule**: If the user has not locked a single target, output a **Modality-Agnostic Asset Bible** plus **side-by-side adapter blocks** (or ask which preset pair to lock for bulk episode batching, e.g., `2d-anime × jimeng-seedance`, `live-action × kling`, or `3d-guoman × comfyui`).

---

## Step 3: Standard Execution Pipeline & Verification Gates

### 3.1 Stage 0 — Profile & Segment Raw ASR Transcripts
Raw short-drama `.txt` files often concatenate multiple dramas without punctuation and contain severe ASR homophone noise (e.g., `伞包/工人包/散包`, `林路/小鹿/小洛`). Always profile first:

```bash
python3 aigc-short-drama/skills/aigc-short-drama-distiller/scripts/profile_asr_transcript.py \
  --input "/path/to/raw_transcript.txt" \
  --out-json "/path/to/profile_report.json"
```

Inspect `estimated_segments` (multi-drama split points), `cadence_metrics` (median chars/line, target pace), and `repeated_short_ngrams` before distilling.

### 3.2 Stage 1 — Distill Clean-Room Viral Capsule
Follow [viral-capsule-schema.md](./references/viral-capsule-schema.md) to extract:
1. **Relational Asymmetry Matrix** (`1 + N + 1 + 1` role slots & blind-spot differentiation).
2. **Contrast Ratio & Micro-Knife Formula** (e.g., `>10^5 : 1` resource asymmetry + *"remembers habits yet dismisses survival plea"*).
3. **Normalized 5-Act Timeline (`p: 0.00 -> 1.00`)** with paywall/retention hook timestamps.
4. **Anti-Scapegoat & Reckoning Rhetoric Slots** (stripping away *"the rival tricked me"* excuses).
5. **Embedded 2026 Compliance Valves** (lawful police/court resolution, anti-self-harm framing, grounded consequences).

Check existing capsules in [capsules/](./capsules/) (such as [asymmetric-betrayal-sober-exit.md](./capsules/asymmetric-betrayal-sober-exit.md)) before creating duplicates.

### 3.3 Stage 2 — Run Clean-Room & NRTA Compliance Firewall
After generating any new script (and whenever auditing a user's draft), run the automated firewall check:

```bash
python3 aigc-short-drama/skills/aigc-short-drama-distiller/scripts/cleanroom_compliance_audit.py \
  --candidate "/path/to/new_script.md" \
  --reference "/path/to/source_viral.txt" \
  --banned-terms "跳伞,降落伞,貔貅,压岁钱,林路,黎星婉,裴宴,楚瑶"
```

**Mandatory Pass Criteria**:
* `char_4gram_jaccard < 0.03` and `line_trigram_overlap < 0.08` against every reference transcript.
* `banned_entity_hits == 0` (zero carry-over of source names, signature props, or crisis vehicles).
* `compliance_warnings == 0` (passes 2026 NRTA checks: includes `"AI生成/AI创作"` watermark metadata note, lawful accountability, zero uncriticized self-harm or vigilante violence).
