# 扣子（Coze）可视化工作流画布连线指南

直接在 `https://www.coze.cn`（扣子国内版）工作空间新建工作流 **`short_drama_auto_pipeline`**，按下面 6 个节点从左到右拖曳连线即可跑通：

```text
[开始 Start] ➔ [大模型: 爆款胶囊编剧] ➔ [代码(Python): 合规质检+防串脸注入] ➔ [批处理: 图像生成(即梦生图)] ➔ [插件: 视频生成/语音合成] ➔ [结束 End]
```

## 逐节点参数配置（复制粘贴即用）

1. **`开始 (Start)` 节点**
   * 输入变量名：`story_idea`（类型：`String`，必填）
   * 试运行示例值：`50岁退休国营丝绸厂打版师周慧兰，在儿子婚房寿宴做了十二道菜却被亲家母嫌油烟味赶去阳台小板凳，还被逼签字把唯一养老绣坊过户给小舅子，她当场停卡收回老宅重做非遗旗袍。`

2. **`大模型 (LLM)` 节点**（重命名为 `爆款胶囊编剧大脑`）
   * 模型：`豆包·1.5-pro` 或 `DeepSeek-V3`
   * **系统提示词**：完整复制 [node2_llm_drama_writer_prompt.md](./node2_llm_drama_writer_prompt.md)
   * **用户提示词**：`{{story_idea}}`
   * 输出格式：`JSON`（变量名 `output`）

3. **`代码 (Code)` 节点**（重命名为 `合规门禁与防串脸注入`）
   * 语言：`Python`
   * 输入变量：`llm_output` (`String`) $\leftarrow$ 引用 `爆款胶囊编剧大脑.output`
   * 代码：完整复制 [node3_coze_python_code.py](./node3_coze_python_code.py)
   * 输出变量（**类型务必选对**）：
     * `character_image_prompts` — `Array<String>`
     * `scene_image_prompts` — `Array<String>`
     * `video_15s_prompts` — `Array<String>`
     * `tts_lines` — `Array<String>`
     * `audit_report` — `String`

4. **`批处理 (Batch)` + `图像生成` 节点**（生成角色三视图定妆照）
   * 批处理遍历数组：`合规门禁与防串脸注入.character_image_prompts`
   * 内部放 Coze 官方 **`图像生成`** 节点，提示词引用当前遍历项 `{{item}}`，比例选 `9:16`
   * 批处理输出：`char_images` (`Array<Image>`)

5. **下游视频与配音节点（可选插件 / 按需接入）**
   * **视频插件**：在 Coze 插件市场搜索官方 **`即梦视频生成` / `Seedance` / `可灵`**，在 `批处理` 中传入 `合规门禁与防串脸注入.video_15s_prompts`（也可先接前 1–2 段省算力测试）。
   * **配音节点**：添加 Coze 官方 **`语音合成`** 节点，传入 `tts_lines` 第一段试听中年女声配音效果。

6. **`结束 (End)` 节点**
   * 输出变量：绑定 `audit_report`、`char_images`、`video_15s_prompts`、`tts_lines`。
   * 点击右上角 **「试运行」** 即可在画布上亲眼看到每个节点变绿跑通、直接出角色三视图与防串脸 15 秒分镜！

---

## 怎么让徐总 10 个 0 技术员工每天用？
工作流在 Coze 调试满意点击「发布」后，打开 **飞书多维表格** $\rightarrow$ 添加一列自动化按钮/捷径，直接绑定这个 Coze 工作流 ID：
* 员工在飞书填一句话 $\rightarrow$ 自动触发 Coze 跑出剧本 + 角色图写回表格 $\rightarrow$ 员工点 2 次勾选确认 $\rightarrow$ 导出进 B 站 / 剪映成片！
