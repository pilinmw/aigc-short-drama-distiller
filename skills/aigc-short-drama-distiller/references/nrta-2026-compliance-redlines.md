# 2026 NRTA Micro-Drama Filing & AIGC Compliance Redlines

Under the NRTA *Micro-Drama Management Measures* (《微短剧发展管理办法》, effective Sept 2026) and platform classification/filing audits ("分类分层审核、无号不上线"), every generated AIGC script and storyboard pack MUST satisfy the following five compliance gates.

---

## 1. Mandatory AIGC Creation Disclosure (显著标识合规)
* **Rule**: All AI-generated micro-dramas and dynamic comics must display a prominent `"画面由AI生成 / AI辅助创作"` identifier and declare AIGC usage during platform filing.
* **Implementation**: Always include `【合规标识】本剧画面与配音由AI辅助生成，人物均为原创虚拟形象` in the script header and `aigc_compliance_watermark` in `storyboard_manifest.json`.

## 2. Anti-Wash / Anti-Homogenization Gate (反同质化套壳与洗稿)
* **Rule**: Changing character names, swapping titles, or replacing a signature crisis prop with a near-synonym while keeping the scene-by-scene event sequence is classified as malicious re-skinning ("恶意改头换面/换皮复刻").
* **Implementation**:
  1. Never load raw viral reference `.txt` files during script drafting—draft strictly from desensitized `./capsules/*.md`.
  2. Enforce **Orthogonal Causal Domain Remapping** (change world rules, profession/system mechanics, and conflict physics).
  3. Pass `cleanroom_compliance_audit.py` (`char_4gram_jaccard < 0.03`, `max_local_window_4gram_overlap < 0.12`, `banned_entity_hits == 0`).

## 3. Portrait & Voice Copyright Gate (严禁“盗脸偷声”)
* **Rule**: Unauthorized synthesis of real actors, public figures, or unlicensed voice actors' timbres is strictly prohibited.
* **Implementation**:
  * In `live-action` Asset Bibles, describe **bone structure, age, temperament, and wardrobe** without naming any celebrity or existing film IP character.
  * In TTS voice specs, bind only licensed synthetic voice presets or emotion vectors (`female_calm_clear_02`), never celebrity voice clones.

## 4. Rule-of-Law & Anti-Vigilante Resolution (公权力与法治闭环)
* **Rule**: Criminal acts (attempted harm, fraud, sabotage, theft, framing) in realistic or urban settings MUST be investigated and punished by **police, courts, or legitimate institutional tribunals**—never via private kidnapping, illegal torture, or vigilante murder.
* **Implementation**:
  * In modern settings: explicitly stage surveillance/forensic evidence preservation, police arrest, and court sentencing (`依法移送司法机关 / 法院宣判`).
  * In xianxia/sci-fi settings: route judgment through formal institutional law (`仙盟戒律司 / 星际仲裁庭依律废黜收押`), never cruel sadistic torture.

## 5. Psychological Health & Grounded Value Orientation (正向心理与去悬浮拜金)
* **Anti-Self-Harm Valve**: Never portray suicide or self-mutilation as a romanticized way to win regret or atone for guilt. If a remorseful character acts recklessly, explicitly insert an authoritative intervention line (e.g., doctor/elder stating: *“伤害自己不能偿还对他人的亏欠，也不是承担责任的正确方式，必须接受正规心理干预与法律责任”*).
* **Anti-Extravagant Bankruptcy Valve**: Avoid absurd, anti-intellectual "trillion-dollar overnight global bankruptcy at a snap of fingers" tropes. Portray consequences realistically: loss of unearned luck/support, failed bids, institutional penalties, and having to face ordinary human setbacks on one's own merits.
* **Constructive Protagonist Endpoint**: Give the protagonist a dignified, socially constructive new chapter (community clinic, heritage craftsmanship, rescue education, academy founding) rather than petty endless gloating.
