# 跨宿主架构与接入协议

本文件定义 `quality-gate` 如何在不同 AI Coding Agent 宿主中保持完全一致的质量标尺与物理阻断效力。

---

## 一、三层解耦职责

1. **领域标尺层（Domain Plugin Layer）**：位于各业务 Skill 内部（如 `technical-writing`、`motion-explainer`、`coding-standards`），提供两部分只读资产：
   - 领域确定性校验脚本（语法、代码执行、计算机视觉像素检测、黄金样章定量分布基线）；
   - 领域分解盲审量表 `references/critic-rubric.md`（全部拆为可客观证伪的布尔检查项，禁止 `1～10` 笼统印象打分）。
2. **通行证与见证内核（Attestation Engine · `gate_engine.py`）**：
   - 计算待交付正文的**规范化指纹（`canonical_prose_sha256`）**：将上传前本地图片路径（如 `imgs/ch08-01.png`）与上传后远端临时引用（如 `file-upload://...` 或 `notion-file-block://...`）统一归并为有序槽位标记 `<IMG_SLOT_k>`，同时对正文一字一句、标题、公式、表格、代码块、图注、`<embed>` 与 `<page>` 完整哈希。这样既允许先通过盲审再上传图片附件，又能保证盲审通过后只要篡改正文任意一个字符，通行证立即失效。
   - 校验**生成者与盲审者物理分离**：拒绝 `critic_session == writer_session`；在存在宿主会话日志的环境中，直接扫描宿主内核落盘的子代理日志（Antigravity `brain/<id>/.system_generated/logs/transcript.jsonl` 或 Claude Code `subagents/agent-*.jsonl`），核实该子代理真实读取了本次待审目标路径或接触表预览图。
3. **跨宿主发布拦截钩子（Universal Hook · `pre_publish_hook.py`）**：
   - 自动识别三类主流宿主传入 `stdin` 的事件载荷结构，并按对应协议格式输出阻断指令：
     - **Antigravity / Gemini CLI**（`hookEventName == "PreToolUse"`，拦截 `call_mcp_tool` 下的 `notion-update-page` / `notion-create-pages`）：未验签输出 `{"decision": "deny", "reason": "..."}`。
     - **Claude Code**（`hook_event_name == "PreToolUse"`，拦截 `mcp__*__notion-update-page` / `notion-create-pages`）：未验签输出 `{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "..."}}`。
     - **Cursor**（`hook_event_name == "beforeMCPExecution"`，拦截 `notion-update-page` / `notion-create-pages`）：未验签输出 `{"permission": "deny", "user_message": "...", "agent_message": "..."}`。
   - **Codex CLI 与 CI 环境**：通过 `install_hooks.py` 同步 Skill 至 `~/.codex/skills/`，并在工作流中使用 `gate_engine.py run-cli-critic` 拉起 `codex exec -s read-only` 独立只读进程完成盲审与通行证签发。

---

## 二、通行证注册表布局

双签通过后，`verify_and_pack.py` 或 `gate_engine.py` 会将最终通行证同步写入两个位置：
- 当前任务产物目录下的 `verified_upload_manifest.json`（供本地脚本与流水线读取）；
- 用户级中心注册表 `~/.cache/agent-quality-gate/manifests/<canonical_prose_sha256>.json`（供 `pre_publish_hook.py` 在拦截 MCP 调用时以 `O(1)` 复杂度在 `5ms` 内完成哈希查验）。
