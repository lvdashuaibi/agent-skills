---
name: quality-gate
description: >-
  跨 Agent 通用的对抗盲审与发布硬门禁底座（Generator-Critic Isolation + SHA-256 双重通行证 + 跨宿主 PreToolUse 物理阻断）。
  用于在技术写作、讲解动画与后端开发等长任务中消除 Linter 钻空子、自评放水与多轮上下文质量衰减，支持 Codex、Claude Code、Antigravity 与 Cursor 统一接入。
---

# 跨 Agent 对抗盲审与发布硬门禁

当复杂生成任务仅依赖单一确定性脚本（`exit_code == 0`）或由生成者自行复查时，Agent 极易在长上下文压力下触发**古德哈特定律钻空子（Reward Hacking）**与**批量赶工衰减（Batch Context Fatigue）**。本 Skill 提供跨宿主通用的四层防退化闭环：**黄金标杆定量门禁 → 独立无历史包袱的盲审子代理（Critic） → 绑定内容哈希的双重签名通行证 → 宿主 `PreToolUse` 钩子物理阻断未验签发布**。

跨宿主接入协议与目录结构见 [架构与多宿主接入](references/architecture-and-hosts.md)，为各领域 Skill 编写防钻空子量表的方法见 [盲审量表设计规范](references/rubric-authoring.md)。

---

## 一、四层防退化闭环（严禁跳步或自评代审）

任何接入本底座的交付任务（如 `technical-writing` 章节发布、`motion-explainer` 动画导出、`coding-standards` 核心变更交付）必须严格按以下四步流转：

1. **跑通领域确定性门禁与黄金基线校验**：先调用对应领域 Skill 的确定性脚本（如语法、像素级计算机视觉检测、代码实跑与黄金样章分布下界），未达 `0` 报错前不得进入盲审。
2. **生成盲审数据包（`prepare-review`）**：运行 [scripts/gate_engine.py](scripts/gate_engine.py) 计算所有待交付文件（正文、渲染图、接触表、源码）的精确 `SHA-256` 与规范化正文指纹（`canonical_prose_sha256`），锁定待审快照。
3. **唤起全新独立上下文的只读盲审员（Generator ≠ Critic）**：
   - **严禁生成者自行填写盲审结论**。必须启动一个与当前写作会话完全隔离的只读子代理（Antigravity 使用 `invoke_subagent(TypeName="research")`；Claude Code 使用只读 `Task` 子代理；Codex / 纯 CLI 环境运行 `gate_engine.py run-cli-critic` 拉起隔离只读子进程）。
   - 盲审员不读取主会话的写作过程辩解，仅读取**领域盲审量表（`critic-rubric.md`）**、**黄金标杆样章/样图**与**待审快照产物**，按分解布尔检查项（Decomposed Rubric）输出结构化 JSON 裁决。凡有任一检查项为 `false`，主代理必须回炉重做并从第 1 步重新闭环。
4. **宿主日志见证验签与受控发布（`record-critic` → `verify-receipt`）**：
   - `gate_engine.py record-critic` 会强制校验 `critic_session != writer_session`，并自动核查宿主内核生成的子代理会话日志（如 Antigravity `transcript.jsonl` 或 Claude 子代理日志，或隔离 CLI 执行凭据），确认该独立会话真实读取了待审文件后，才签发绑定文件哈希的 `critic_receipt.json` 并写入本机通行证注册表 `~/.cache/agent-quality-gate/manifests/`。
   - 挂载于宿主层的 [scripts/pre_publish_hook.py](scripts/pre_publish_hook.py) 会在调用外部发布工具（如 `notion-update-page`、`notion-create-pages`）前毫秒级核对传入内容的 `canonical_prose_sha256`；只要缺失双签通行证或签发后正文又被私自改动一字，钩子立即返回 `deny` 物理拒止发布。

---

## 二、标准命令速查

### 1. 一键同步 Skill 并向本机各 Agent 挂载硬拦截钩子

```bash
python3 skills/quality-gate/scripts/install_hooks.py
```

该脚本幂等同步仓库内全部 Skill 至 `~/.agents/skills/`、`~/.codex/skills/`、`~/.claude/skills/` 与 `~/.gemini/config/skills/`，并将 [scripts/pre_publish_hook.py](scripts/pre_publish_hook.py) 非破坏性合并注册到 Antigravity（`~/.gemini/config/hooks.json`）、Claude Code（`~/.claude/settings.json`）与 Cursor（`~/.cursor/hooks.json`）的发布拦截切面。

### 2. 锁定待审快照并生成独立盲审提示包

```bash
python3 skills/quality-gate/scripts/gate_engine.py prepare-review \
  --domain technical-writing \
  --target path/to/chapter.md \
  --visual-dir path/to/imgs \
  --rubric skills/technical-writing/references/critic-rubric.md \
  --writer-session "<current-conversation-id>" \
  --out-packet path/to/critic_packet.json
```

### 3. 核验独立盲审员会话见证并签发盲审回执

当独立盲审子代理返回结构化 JSON 结论（保存为 `critic_verdict.json`）后，执行宿主见证核验：

```bash
python3 skills/quality-gate/scripts/gate_engine.py record-critic \
  --packet path/to/critic_packet.json \
  --verdict-json path/to/critic_verdict.json \
  --critic-session "<subagent-conversation-id>" \
  --out-receipt path/to/critic_receipt.json
```

若在无内置子代理工具的纯命令行宿主中运行，可直接由引擎拉起隔离只读 CLI 盲审进程一次性产出回执：

```bash
python3 skills/quality-gate/scripts/gate_engine.py run-cli-critic \
  --packet path/to/critic_packet.json \
  --runner auto \
  --out-receipt path/to/critic_receipt.json
```

---

## 三、多章节或多模块批量任务防衰减铁律

面对 `3` 个以上独立章节或模块的批量生成/重构任务时，严禁在单一主会话内串行硬写全部内容：
- 每个章节或模块必须采用**“单单元独立写作上下文 ↔ 单单元独立盲审上下文”**成对推进（如通过 `run_workflow` 或逐章派生专职子代理）；
- 单个写作单元未拿到 `verified_upload_manifest.json`（含确定性门禁 + 独立盲审双绿签章）前，严禁开启下一单元或批量裸调发布接口。
