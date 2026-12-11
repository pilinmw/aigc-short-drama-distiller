# Multi-Modality × Multi-Engine Storyboard Adapters

Use this specification in **Mode C** (and when planning visual hooks in **Mode B**) so every target visual style and video generation tool gets native, production-tested prompt syntax rather than generic prose.

---

## Part 1: Visual Modality Presets (`--modality`)

Always lock **one Visual Modality** in the project's `Asset Bible` before generating shots. Every shot prompt inherits the modality's `Global Style Suffix` and `Consistency Anchor Rules`.

### 1. `2d-anime` — AI 2D 动态漫 / 高张力国风二次元
* **Best Fit**: 都市奇幻（灵宠/气运/规则怪谈）、系统逆袭、现代豪门情绪爽剧（用夸张光影化解真人恐怖谷）。
* **Asset Bible 3-View Lock (`定妆三视图`)**:
  * Prompt Header: `角色设定三视图（正面、侧面、背面全身立绘），纯浅灰背景，无文字水印，统一平涂赛璐璐厚涂结合画风`
  * Lock 4 immutable visual hooks per character: `[发色与发型轮廓] + [瞳色与眼型] + [标志性单品/配饰颜色] + [身形比例]`（例：`墨黑微卷长发配暗红发带，琥珀色清冷眼眸，深青色立领工装风衣，左腕系一枚裂纹古铜铃`）。
* **Dramatic Visual Tricks**:
  * Use **双色调冷暖对冲** for flashbacks/contrast (`暖金烛光回忆滤镜` vs `青灰冷雨现实滤镜`).
  * Use **漫画分格/特写切镜** (`竖屏上下二分格特写：上方男主冷漠侧脸，下方女主指尖发白松开信物`) to compress two reactions into one `9:16` frame.
* **Global Style Suffix**:
  * CN: `高品质国风2D动画电影质感，线条锐利干净，赛璐璐分层光影，戏剧化冷暖对比，竖屏9:16构图，电影级景深虚化`
  * EN: `high-budget modern Chinese 2D anime film style, crisp lineart, dramatic cel-shaded rim lighting, rich atmospheric particles, vertical 9:16 framing, anime key visual masterpiece`

### 2. `3d-guoman` — AI 3D 国漫 / UE5 仙侠玄幻制作风
* **Best Fit**: 仙侠断契、玄幻宗门、古风机关炼器、末日废土机甲（大场面粒子与法宝破碎极具付费转化力）。
* **Asset Bible 3-View Lock (`定妆三视图`)**:
  * Prompt Header: `3D国漫角色资产三视图（正视、侧视、背视T-pose/A-pose），虚幻引擎5渲染质感，PBR次世代材质细节，纯色暗灰背景`
  * Lock material & silhouette tokens: `[发冠/发饰材质] + [服饰主布料暗纹与金属护甲] + [本命器物发光色温]`.
* **Dramatic Visual Tricks**:
  * Translate internal emotional damage into **visible physical aura decay**（如：`神魂金芒如碎瓷般剥落化作金色微尘消散于风雪`）。
* **Global Style Suffix**:
  * CN: `顶尖3D国漫电影画质（追光/玄机质感），Unreal Engine 5渲染，次表面散射真实肌肤，丝绸刺绣与金属微磨损PBR材质，体积光与丁达尔雾气，竖屏9:16史诗纵深构图`
  * EN: `AAA Chinese 3D donghua cinema, Unreal Engine 5.4 render, subsurface scattering skin, intricate silk embroidery and brushed bronze PBR textures, volumetric god rays, vertical 9:16 cinematic depth`

### 3. `live-action` — AI 真人质感短剧 / 电影级微表情流
* **Best Fit**: 现代情感悬疑、非遗匠心传承、医疗/律政职场、年代亲情。
* **2026 Compliance Guardrail (严禁盗脸)**:
  * NEVER reference real actors, celebrities, or influencers in prompts or FaceID reference images.
  * Generate 100% synthetic original base faces first (`合成原生数字演员定妆照`), save fixed `Char_Ref_01.png`, and include `"本剧角色均为AI原生合成虚拟形象"` in project metadata.
* **Asset Bible 3-View Lock (`数字演员定妆卡`)**:
  * Lock realistic, non-exaggerated markers: `[准确年龄段 + 骨相特征（如清瘦鹅蛋脸/下颌线清晰）] + [真实自然发质发型] + [符合职业身份的克制服装材质与色系] + [固定生理细节（如眉尾淡痣/左手旧疤）]`.
* **Dramatic Visual Tricks**:
  * Avoid large erratic limb fighting (prone to AI limb morphing); maximize **85mm 近景/特写微表情** (`喉结滚动`、`眼眶泛红但忍住不落泪`、`手指缓缓抽回文件`) + **前景遮挡窥视构图** (`透过半掩百叶窗/门缝前景虚化拍摄`).
* **Global Style Suffix**:
  * CN: `电影级真人实拍质感，ARRI Alexa摄影机色彩科学，85mm定焦大光圈浅景深，真实皮肤毛孔与自然眼神光，克制写实室内外自然光影，竖屏9:16短剧特写构图`
  * EN: `photorealistic cinema shot on ARRI Alexa Mini LF, 85mm f/1.4 prime lens, shallow depth of field, natural skin micro-texture, subtle film grain, moody naturalistic lighting, vertical 9:16 framing`

---

## Part 2: Downstream Video/Image Engine Adapters (`--engine`)

Once a modality is chosen, compile every shot into the target engine's native syntax:

### Adapter A: `jimeng-seedance` (即梦 AI / Seedance 2.0 专用适配器)
**Core Advantage**: Strongest native Chinese temporal instruction following, multi-reference binding (`@图1` `@图2`), seamless `首尾帧` transitions, and nuanced Eastern emotional acting.

* **Prompt Formula**:
  ```text
  【参考绑定】@角色ID图 (@道具ID图 / @场景底图)
  【画面与时序提示词】[景别+机位角度]，[环境光影简述]。画面中@角色A（复述核心穿搭锚点）[0-2秒起势动作与微表情]，随后[2-5秒情绪转折或物理交互落点]。[环境伴随动态：如风吹发丝/雪粒飘落/光斑游移]。[明确运镜指令：缓慢推进特写 / 固定机位微呼吸感 / 焦点从前景道具切至人物眼神]，[拼接对应 Modality 的中文 Global Style Suffix]。
  【配音与字幕】角色A（[情绪标签：平静克制 / 冷笑嘲讽 / 颤抖求救]，语速1.1x）：“台词正文（严格 ≤ 12 字）”
  ```
* **Ready-to-Use Example (`2d-anime × jimeng-seedance`)**:
  > **【参考绑定】** `@女主沈青辞定妆图` `@裂纹青铜剑穗图`
  > **【画面与时序提示词】** 竖屏9:16近景特写，冷青色风雪夜的铸剑台石阶。画面中`@女主沈青辞`（墨黑长发束暗红发带，深青劲装）低头看着掌心`@裂纹青铜剑穗`，前2秒指尖轻轻拂过剑穗上的旧裂痕、眼神平静无波；后3秒她松开五指任由剑穗滑落石阶，抬眸直视前方，嘴角浮现一丝释然的淡笑。风雪吹动她额前碎发与暗红发带。镜头从掌心剑穗缓慢上摇推进至她清冷坚定的双眼特写，高品质国风2D动画电影质感，赛璐璐分层冷暖光影。
  > **【配音与字幕】** 沈青辞（平静疏离，语速0.95x）：“剑骨已还，从此两清。”

---

### Adapter B: `kling` (可灵 AI / Kling Elements 专用适配器)
**Core Advantage**: Superior physical inertia, cloth/fluid collision realism, and lifelike `live-action` micro-muscle facial acting via `Elements 多图参考` + `相机运动控制`.

* **Prompt Formula**:
  ```text
  [Elements 绑定]: Subject_1 = <Char_A_Sheet.png>, Object_1 = <Prop_Sheet.png>
  [Camera Control]: <运镜预设: Slow Push-In / Rack Focus / Static Handheld Micro-Shake> (Intensity: 3/10)
  [Positive Prompt]: [Shot Size & Lens] + [Subject_1 anchor description] + [Physical Action Cause -> Visible Consequence] + [Micro-Facial Muscle Detail] + [Environment & Lighting] + [Modality Style Suffix]
  [Negative Prompt]: 变形的手指，多余肢体，夸张鬼脸，口型乱动，字幕水印，画面闪烁，卡通感（真人模式下），名人明星脸
  [Audio/TTS Cue]: Role | Emotion | Line (≤12 chars) | SFX
  ```
* **Ready-to-Use Example (`live-action × kling`)**:
  > **[Elements 绑定]**: `Subject_1 = Char_LinXi_3View.png`, `Object_1 = Prop_EquityTransferDoc.png`
  > **[Camera Control]**: `Rack Focus + Subtle Push-In (Intensity: 2/10)`
  > **[Positive Prompt]**: 竖屏9:16中近景过肩镜头，85mm f/1.4浅景深，温暖克制的社区工坊午后自然窗光。`Subject_1`（24岁清瘦东亚女性，齐肩黑直发低马尾，米白亚麻衬衫）面对桌上的`Object_1`股权转让书，右手食指将文件夹平静地推回男方一侧，指节稳定无颤抖；她抬起视线，眼底毫无恨意也无波澜，礼貌而疏离地微微颔首后转身走向阳光明亮的工作台。电影级真人实拍质感，ARRI色彩，真实皮肤纹理与自然呼吸起伏。
  > **[Negative Prompt]**: 夸张哭闹，五官扭曲，手指穿模，多余手掌，背景路人乱入，频闪，网红滤镜磨皮，字幕条。
  > **[Audio/TTS Cue]**: 林夕 | 冷静淡然 | “补偿不是通行证，请回吧。” | SFX: 纸张轻推桌面摩擦声

---

### Adapter C: `comfyui` (ComfyUI 批量节点工业流 JSON 适配器)
**Core Advantage**: Zero manual copy-pasting; feeds directly into automated Python/ComfyUI batch runners (`Flux.1 + PuLID/LoRA` keyframe $\rightarrow$ `Wan2.2 / CogVideoX` I2V $\rightarrow$ `CosyVoice2 / IndexTTS` audio muxing).

* **Standard `storyboard_manifest.json` Schema**:
  ```json
  {
    "project_meta": {
      "title": "剑灵断契",
      "modality": "3d-guoman",
      "aspect_ratio": "9:16",
      "resolution": [1080, 1920],
      "fps": 24,
      "aigc_compliance_watermark": "画面由AI辅助生成 · 原创备案剧本"
    },
    "character_registry": {
      "CHAR_PROTAG": {
        "name": "沈青辞",
        "lora_or_pulid_ref": "assets/characters/shen_qingci_3view.png",
        "trigger_tokens_en": "shen_qingci, 22yo female swordsmith, ink-black high ponytail with dark-red ribbon, amber eyes, slate-cyan martial tunic",
        "fixed_seed": 402918
      }
    },
    "shots": [
      {
        "episode": 1,
        "shot_id": "EP01_S04",
        "normalized_beat_p": 0.04,
        "duration_sec": 3.5,
        "character_ids": ["CHAR_PROTAG"],
        "keyframe_t2i": {
          "model_family": "flux1-dev",
          "ip_adapter_weight": 0.82,
          "positive_prompt_en": "vertical 9:16 close-up shot, shen_qingci kneeling on frost-covered obsidian forge platform, translucent golden soul-cracks glowing faintly along her collarbone, holding a cracked bronze sword tassel, cold blue blizzard lighting contrasting warm furnace embers behind, AAA Chinese 3D donghua cinema, Unreal Engine 5.4 render",
          "negative_prompt_en": "bad hands, extra fingers, text, watermark, 2d flat sketch, blurry face"
        },
        "video_i2v": {
          "model_family": "wan2.2-i2v-14b",
          "camera_motion": "slow_dolly_in",
          "motion_prompt_en": "subtle shivering breath in cold wind, golden light particles slowly drifting away from her fingertips into the snow, snow flurries blowing across foreground, camera slowly pushes into her calm resolute amber eyes"
        },
        "audio_tts": {
          "engine": "indextts-v2",
          "voice_id": "female_calm_clear_02",
          "emotion_vector": {"calm": 0.85, "sadness": 0.15, "anger": 0.0},
          "speed": 0.96,
          "line_cn": "最后半刻钟，我不等了。",
          "sfx_cue": "wind_blizzard_soft + metallic_chime_fade"
        }
      }
    ]
  }
  ```

---

## Part 3: Recommended Default Pairings Cheat-Sheet

When the user asks *"帮我选最稳的落地方案"* without specifying tools:

1. **最快日更冲量方案（单人低成本高完播）**: `2d-anime × jimeng-seedance` — 角色不崩脸、闪回冷暖分格成本极低、奇幻/系统/情绪爽剧视觉表现力最强。
2. **高客单精品漫剧方案（仙侠/玄幻/科幻大场面）**: `3d-guoman × comfyui`（配合即梦/可灵补关键打斗特写）— 批量锁死角色资产，特效粒子拉满黄金前 3 秒留存。
3. **写实情感/悬疑爆款方案（对标真人付费短剧）**: `live-action × kling` — 利用可灵 `Elements` 锁死原生合成数字演员骨相，主打 85mm 近景微表情对峙与细节刀道具特写。
