# AIGC Short-Drama Distiller (`aigc-short-drama-distiller`)

> **Clean-Room Viral Micro-Drama Feature Distiller, 2026 NRTA-Compliant Script Generator & Multi-Engine Storyboard Compiler**

Under the 2026 *Micro-Drama Management Measures* (《微短剧发展管理办法》) and platform anti-homogenization audits, naive 1:1 plot cloning (**换皮复刻 / 洗稿套壳**)—such as swapping character names or replacing an "empty parachute pack" with an "empty scuba tank" while copying the event chain—triggers filing rejection and takedowns.

**`aigc-short-drama-distiller`** implements a **Clean-Room Dual-Stage Pipeline** packaged as an Agent Skill (`SKILL.md`) + Antigravity Plugin (`plugin.json`):

1. **Stage 0 — Noisy ASR Transcript Profiler (`profile_asr_transcript.py`)**: Automatically splits concatenated multi-drama `.txt` dumps via lexical Jaccard divergence, measures acoustic subtitle cadence (`median chars/line`, `≤12-char ratio`), and clusters ASR homophone entity drift.
2. **Stage 1 — Clean-Room Viral DNA Capsule Distillation**: Strips 100% of surface nouns, settings, props, and literal phrasing from source transcripts, preserving only mathematical & dramatic invariants:
   - Relational Asymmetry Matrix (`1 + N + 1 + 1` differentiated blind spots)
   - Extreme Resource Contrast (`≥ 10^5 : 1`) & *"Remembers Micro-Habits Yet Dismisses Survival Plea"* mechanics
   - Normalized 5-Act Timeline (`p: 0.00 -> 1.00`) & `DE_SCAPEGOAT` anti-excuse operators
3. **Clean-Room Anti-Plagiarism & Compliance Firewall (`cleanroom_compliance_audit.py`)**: Blocks global/sliding-window `4-gram` overlap (`< 0.03` / `< 0.12`), zero-tolerance source entity leakage, and 2026 NRTA compliance redlines (vigilante violence, glorified self-harm, celebrity face/voice cloning, missing AIGC disclosure).
4. **Stage 2 — Orthogonal Worldview Remapping & Multi-Engine Storyboard Compilation**: Compiles scripts into locked **3-View Asset Bibles** and native prompts across **3 Visual Modalities × 3 Downstream Engines**:

| Visual Modality (`--modality`) | Recommended Engine (`--engine`) | Output Format |
| :--- | :--- | :--- |
| **`2d-anime`** (AI 2D 国风动态漫) | **`jimeng-seedance`** (即梦 / Seedance 2.0) | `@定妆图` multi-reference binding + split-panel warm/cold contrast + native Chinese temporal motion (`0-2s -> 2-5s`) |
| **`live-action`** (AI 真人质感短剧) | **`kling`** (可灵 Kling `Elements`) | 100% synthetic non-celebrity actor cards + `Elements` binding + `85mm` micro-expression acting + `Negative Prompt` |
| **`3d-guoman`** (AI 3D 国漫 / UE5风) | **`comfyui`** (ComfyUI 自动化工业流) | Batch-ready `storyboard_manifest.json` (`Flux.1 + PuLID` keyframe $\rightarrow$ `Wan2.2 I2V` camera motion $\rightarrow$ `IndexTTS` emotion vector) |

---

## Repository Structure

```text
aigc-short-drama-distiller/
├── plugin.json                                           # Antigravity Plugin manifest
├── README.md
├── LICENSE
├── skills/
│   └── aigc-short-drama-distiller/
│       ├── SKILL.md                                      # Main workflow & Modality × Engine router
│       ├── scripts/
│       │   ├── profile_asr_transcript.py                 # Multi-drama ASR splitter & cadence analyzer
│       │   ├── cleanroom_compliance_audit.py             # Sliding-window 4-gram & 2026 NRTA redline firewall
│       │   └── run_self_test.py                          # Positive + adversarial self-test suite
│       ├── references/
│       │   ├── engine-modality-adapters.md               # 2D/3D/Live-Action × Jimeng/Kling/ComfyUI specs
│       │   ├── viral-capsule-schema.md                   # Desensitization rules & orthogonal domain matrix
│       │   └── nrta-2026-compliance-redlines.md          # 2026 filing & value-orientation safety valves
│       ├── capsules/                                     # Clean-Room distilled viral DNA capsules (zero source text)
│       │   ├── asymmetric-betrayal-sober-exit.md
│       │   └── spirit-contract-recall-elder-coda.md
│       └── examples/
│           └── multi-target-demo-ep1.md                  # Side-by-side 3-target compilation reference
└── productions/
    └── qingnang_herb_spirit/                             # Complete Clean-Room sample IP: 《青囊药灵：封炉三刻》
        ├── 01_script_and_bible.md
        ├── 02_storyboard_2d_jimeng_seedance.md
        ├── 03_storyboard_liveaction_kling.md
        └── 04_storyboard_3d_comfyui_manifest.json
```

---

## Quick Start & Self-Test

### 1. Mount as an Agent Skill (Antigravity / Claude Code / Cursor)
Add to `.agents/skills.json` (or copy `skills/aigc-short-drama-distiller` into `.agents/skills/`):

```json
{
  "entries": [
    { "path": "aigc-short-drama-distiller/skills" }
  ]
}
```

Example prompts:
- *"把这个爆款短剧 `.txt` 台词本清洗并蒸馏成一枚净室特征胶囊"*
- *"用 `#spirit-contract-recall-elder-coda` 胶囊写一部非遗匠心/国风仙侠原创短剧，按 `2d-anime × jimeng-seedance` 出定妆卡和前 3 集分镜"*
- *"帮我审计这篇剧本有没有洗稿痕迹或 2026 微短剧备案风险"*

### 2. Run CLI Tools & Adversarial Self-Tests

```bash
# Run the 4-stage positive & adversarial firewall self-test suite:
python3 skills/aigc-short-drama-distiller/scripts/run_self_test.py

# Profile & auto-split a noisy ASR short-drama transcript:
python3 skills/aigc-short-drama-distiller/scripts/profile_asr_transcript.py \
  --input /path/to/raw_asr.txt \
  --out-json ./profile_report.json

# Audit a candidate script against source transcripts & 2026 NRTA redlines:
python3 skills/aigc-short-drama-distiller/scripts/cleanroom_compliance_audit.py \
  --candidate ./productions/qingnang_herb_spirit/01_script_and_bible.md \
  --mode script
```

---

## License

MIT
