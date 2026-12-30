# Agent Skills

可单独安装的 Skill，覆盖技术讲解动画、技术写作和后端编码规范。

| Skill | 用途 | 随附内容 |
| --- | --- | --- |
| [motion-explainer](skills/motion-explainer/SKILL.md) | 把源码、技术方案、操作过程或录屏做成讲解动画 | [关键帧推导](skills/motion-explainer/references/visual-reasoning.md)、[配音与同步](skills/motion-explainer/references/narration.md)、[案例分镜](skills/motion-explainer/references/play-agent.md)、[Canvas 制作指南](skills/motion-explainer/references/production.md)、[示例工程](skills/motion-explainer/assets/starter) |
| [technical-writing](skills/technical-writing/SKILL.md) | 撰写、改写和审阅技术文档、配图说明与口播稿 | [工作流与演进守则](skills/technical-writing/references/incremental-explanation.md)、[正反例对照库](skills/technical-writing/references/good-bad-cases.md)、[文档校验脚本](skills/technical-writing/scripts/lint_doc.py) |
| [coding-standards](skills/coding-standards/SKILL.md) | 实现、精简和评审后端代码 | 校验取舍示例、调用成本与写入风险、行为验证 |

## 安装到 Codex

在有仓库读取权限的设备上，用 GitHub CLI 克隆仓库。将需要的 Skill 目录完整复制到 `~/.codex/skills/`，保留其中的相对路径。下列命令会跳过已有的同名目录或符号链接。

```sh
gh repo clone lvdashuaibi/agent-skills
cd agent-skills
mkdir -p "$HOME/.codex/skills"
for name in motion-explainer technical-writing coding-standards; do
  dest="$HOME/.codex/skills/$name"
  if [ ! -e "$dest" ] && [ ! -L "$dest" ]; then
    cp -R "skills/$name" "$dest"
  fi
done
```

重启 Codex 后可在新对话中使用。

## 调用示例

- `$coding-standards` 帮我审阅这次改动，找出会误拒合法请求的校验，说明哪些权限检查必须保留。
- `$motion-explainer` 根据这份技术方案写一版动画脚本，标出每个镜头的画面变化、旁白和素材依据。
- `$technical-writing` 帮我审阅这份设计文档，检查技术逻辑、图文一致性和口播是否自然。
- `$technical-writing` 从读者熟悉的函数调用讲起，解释 Agent 怎样选择下一步，用同一条执行路径说明它与工作流的区别。
- `$motion-explainer` 沿用我写好的脚本，用现有豆包音轨和逐字时间戳制作动画，读到“查定义”时再展开第二条路径。

Canvas 示例默认导出无声视频。设置 `NARRATION_DIR` 可用现有音轨导出带字幕的视频。生成新配音是独立的可选步骤，调用火山方舟可能产生费用。仓库不包含个人项目素材或配音服务凭据。
