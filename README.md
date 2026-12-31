# Agent Skills

可单独或整套安装的跨 Agent 工程 Skill 套件，覆盖跨宿主对抗盲审硬门禁、技术写作与几何图解、技术讲解动画以及后端编码规范。

| Skill | 用途 | 随附内容 |
| --- | --- | --- |
| [quality-gate](skills/quality-gate/SKILL.md) | 跨 Agent 通用的独立上下文盲审、哈希双签通行证与宿主 `PreToolUse` 发布硬拦截底座 | [跨宿主接入架构](skills/quality-gate/references/architecture-and-hosts.md)、[盲审量表设计](skills/quality-gate/references/rubric-authoring.md)、[通行证见证引擎](skills/quality-gate/scripts/gate_engine.py)、[跨宿主拦截钩子](skills/quality-gate/scripts/pre_publish_hook.py)、[一键挂载器](skills/quality-gate/scripts/install_hooks.py) |
| [technical-writing](skills/technical-writing/SKILL.md) | 撰写、重构和审阅技术文档、零方框几何配图、动图与口播稿 | [工作流与演进守则](skills/technical-writing/references/incremental-explanation.md)、[正反例对照库](skills/technical-writing/references/good-bad-cases.md)、[第 10 章黄金基线](skills/technical-writing/references/golden-benchmark.json)、[独立盲审量表](skills/technical-writing/references/critic-rubric.md)、[几何原语库](skills/technical-writing/scripts/viz_geo.cjs)、[校验与打包门禁](skills/technical-writing/scripts/verify_and_pack.py) |
| [motion-explainer](skills/motion-explainer/SKILL.md) | 把源码、技术方案、操作过程或录屏做成讲解动画 | [关键帧推导](skills/motion-explainer/references/visual-reasoning.md)、[配音与同步](skills/motion-explainer/references/narration.md)、[案例分镜](skills/motion-explainer/references/play-agent.md)、[Canvas 制作指南](skills/motion-explainer/references/production.md)、[独立盲审量表](skills/motion-explainer/references/critic-rubric.md)、[示例工程](skills/motion-explainer/assets/starter) |
| [coding-standards](skills/coding-standards/SKILL.md) | 实现、精简和评审后端代码 | [后端工程规范](skills/coding-standards/references/backend-engineering.md)、[Go 正反例](skills/coding-standards/references/good-bad-cases.md)、[独立盲审量表](skills/coding-standards/references/critic-rubric.md) |

## 一键安装到本机全部 Agent（Codex / Claude Code / Antigravity / Cursor）

克隆仓库后运行统一挂载脚本，自动将四个 Skill 软链至 `~/.agents/skills/`、`~/.codex/skills/`、`~/.claude/skills/` 与 `~/.gemini/config/skills/`，并将 `pre_publish_hook.py` 非破坏性合并进已安装宿主的 `PreToolUse / beforeMCPExecution` 钩子配置：

```sh
gh repo clone lvdashuaibi/agent-skills
cd agent-skills
python3 skills/quality-gate/scripts/install_hooks.py
```

也可按需单独复制某个 Skill 目录到 `~/.codex/skills/`。重启对应客户端后生效。

## 离线自检

```sh
python3 checks/skills.py
```

## 调用示例

- `$quality-gate` 对当前待发布章节执行第 10 章确定性基线校验，拉起独立只读盲审代理逐项核验后签发发布通行证。
- `$coding-standards` 帮我审阅这次改动，找出会误拒合法请求的校验，说明哪些权限检查必须保留。
- `$motion-explainer` 根据这份技术方案写一版动画脚本，标出每个镜头的画面变化、旁白和素材依据。
- `$technical-writing` 从读者熟悉的函数调用讲起，解释 Agent 怎样选择下一步，用同一条执行路径说明它与工作流的区别。

Canvas 示例默认导出无声视频。设置 `NARRATION_DIR` 可用现有音轨导出带字幕的视频。生成新配音是独立的可选步骤，调用火山方舟可能产生费用。仓库不包含个人项目素材或配音服务凭据。
