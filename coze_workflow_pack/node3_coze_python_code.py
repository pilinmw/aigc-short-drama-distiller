# Coze 代码节点（节点 3：2026合规防火墙 + 防串脸锚点硬注入 + 15秒提示词编译）
# 使用方式：
# 1. 在扣子工作流画布添加「代码」节点（语言选择 Python）
# 2. 输入参数添加：llm_output (String) -> 引用大模型节点输出 {{llm_writer.output}}
# 3. 输出参数添加：
#    - character_image_prompts (Array<String>)
#    - scene_image_prompts (Array<String>)
#    - video_15s_prompts (Array<String>)
#    - tts_lines (Array<String>)
#    - audit_report (String)

import json
import re


HIGH_RISK_REDLINES = [
    (r"(私下把.{0,6}弄死|悄悄沉江|灭口处理|亲手宰了)", "触发私刑致死违规红线"),
    (r"(一死百了才解脱|用自杀让他们后悔)", "触发美化自杀违规红线"),
    (r"(按.{1,4}明星的脸|克隆.{1,4}原声|像某明星)", "触发盗脸偷声侵权红线"),
]


def _extract_json(raw: str) -> dict:
    text = (raw or "").strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fence:
        text = fence.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start : end + 1]
    return json.loads(text)


async def main(args: Args) -> Output:
    params = args.params
    raw_llm = params.get("llm_output", "")

    try:
        data = _extract_json(raw_llm)
    except Exception as exc:
        return {
            "character_image_prompts": [],
            "scene_image_prompts": [],
            "video_15s_prompts": [],
            "tts_lines": [],
            "audit_report": f"FAIL: 大模型输出 JSON 解析失败 ({exc})，请确认大模型已开启 JSON 输出格式。",
        }

    # 1. 2026 NRTA Compliance Firewall Check
    full_text = json.dumps(data, ensure_ascii=False)
    redline_hits = [msg for pat, msg in HIGH_RISK_REDLINES if re.search(pat, full_text)]
    has_disclosure = bool(re.search(r"(AI\s*辅助|AI\s*生成|人工智能)", full_text, re.IGNORECASE))

    # 2. Build Character & Scene Visual Anchor Lookup Tables (Zero-Drift Lock)
    chars = data.get("characters", [])
    scenes = data.get("scenes", [])
    char_map = {c.get("id", ""): c for c in chars if c.get("id")}
    scene_map = {s.get("id", ""): s for s in scenes if s.get("id")}

    character_image_prompts = [
        f"【{c.get('name', '角色')}定妆三视图】{c.get('visual_anchor', '')}"
        for c in chars
        if c.get("visual_anchor")
    ]
    scene_image_prompts = [
        f"【{s.get('name', '场景')}底图】{s.get('visual_anchor', '')}"
        for s in scenes
        if s.get("visual_anchor")
    ]

    # 3. Compile Self-Contained Zero-Drift 15s Prompts for Video AI Nodes
    video_15s_prompts = []
    tts_lines = []
    blocks = data.get("blocks_15s", [])

    for idx, b in enumerate(blocks, 1):
        dlg = (b.get("dialogue_15s") or "").strip()
        cam = (b.get("camera_action") or "").strip()
        route = b.get("route") or ("精跑档" if idx <= 3 else "走量档")

        bound_chars = [char_map[cid] for cid in b.get("char_ids", []) if cid in char_map]
        if not bound_chars and chars:
            bound_chars = [chars[0]]
        char_anchor_block = "；".join(
            f"{c.get('name')}({c.get('id')}): {c.get('visual_anchor', '')}" for c in bound_chars
        )

        sc = scene_map.get(b.get("scene_id", "")) or (scenes[0] if scenes else {})
        scene_anchor_block = f"{sc.get('name', '主场景')}: {sc.get('visual_anchor', '中国当代写实家庭室内光影')}"

        zero_drift_prompt = (
            f"[{b.get('block_id', f'SEG_{idx:02d}')} | {route} | 竖屏9:16]\n"
            f"【锁死角色外貌防串脸】{char_anchor_block}\n"
            f"【锁死场景光影】{scene_anchor_block}\n"
            f"【15秒连续运镜】{cam}\n"
            f"【对应台词】{dlg}"
        )
        video_15s_prompts.append(zero_drift_prompt)
        tts_lines.append(dlg)

    status = "PASS" if (not redline_hits and has_disclosure and len(video_15s_prompts) > 0) else "WARN"
    audit_report = (
        f"[{status}] 剧名《{data.get('title', '未命名')}》 | "
        f"提取 {len(character_image_prompts)} 角色 + {len(scene_image_prompts)} 场景 + {len(video_15s_prompts)} 段15秒防串脸分镜 | "
        f"AI合规声明={'已标注' if has_disclosure else '缺失'} | 红线命中={len(redline_hits)}"
    )
    if redline_hits:
        audit_report += " | 拦截原因: " + "；".join(redline_hits)

    return {
        "character_image_prompts": character_image_prompts,
        "scene_image_prompts": scene_image_prompts,
        "video_15s_prompts": video_15s_prompts,
        "tts_lines": tts_lines,
        "audit_report": audit_report,
    }
