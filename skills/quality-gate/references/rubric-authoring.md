# 防钻空子盲审量表（Rubric）设计规范

单一总分（如“给这篇文章打 1～10 分，8 分以上通过”）在多模型评测中极易退化为宽松放水。为各个领域 Skill 编写 `references/critic-rubric.md` 时，必须遵守以下四条准则：

---

## 1. 正交布尔拆解与一票否决（Zero Holistic Averaging）

将质量要求拆解为 `5～8` 项彼此正交的布尔断言（`pass: true | false`），**任意一项为 `false` 则总裁决 `verdict` 必须为 `"FAIL"`**，不允许用“其他方面写得不错”折抵放行。

## 2. 强制黄金基准对照（Golden Reference Side-by-Side）

盲审指令必须显式指定一份已获人工认可的**黄金样本**（例如 `technical-writing` 固定锚定第 10 章的认知推导密度与几何图解标准），要求盲审员先读黄金样本切片建立标尺，再审待测产物，而不是凭空想象“什么是好文档”。

## 3. 专门针对高频偷懒模式的反作弊探针（Anti-Shortcut Probes）

每份量表必须把历史踩坑过的钻空子手法直接列为显式否决项：
- **技术文档与配图**：重点抓“把矩形拍扁成宽胶囊条塞半句话”、“抹掉文字后看不出比例/角度/网格/流带差异”、“动图只有两三帧静态 PPT 跳切”、“跳过直觉笨办法为何失效的铺垫直接空降术语公式”、“把所有真实协议报文和代码全藏在章末折叠块里”。
- **技术讲解动画**：重点抓“画面塞满说明性长句沦为动态 PPT”、“旁白与画面各说各话”、“镜头切换无共享视觉锚点硬切”。
- **后端代码与重构**：重点抓“不查调用链上游就在下游堆防御性空判断补丁”、“误拦合法边界输入的过度校验”、“未核实外部写入幂等与事务边界”。

## 4. 固定结构化 JSON 输出契约

盲审员最终必须输出可由 `gate_engine.py` 严格校验的 JSON 结构：

```json
{
  "verdict": "PASS",
  "benchmark_compared": "Chapter 10 Golden Reference",
  "checks": {
    "visual_blur_isomorphism": { "pass": true, "evidence": "核查全部接触表，含热力网格、二维矢量、下三角矩阵、桑基带与多轨时间轴，零宽胶囊伪框图" },
    "gif_continuous_motion": { "pass": true, "evidence": "3 张动图均具连续游标推进与平滑状态过渡" },
    "cognitive_ladder_no_jargon_drop": { "pass": true, "evidence": "全章贯通同一日常实例，所有新机制先证常规直觉失效再推演结构" },
    "inline_concrete_payloads": { "pass": true, "evidence": "主干正文原位穿插 5 处真实协议报文与最小源码切片" },
    "zero_ai_tone_and_crosstalk": { "pass": true, "evidence": "零导游串词、零后端术语串台比喻、零感叹号" }
  },
  "blocking_issues": []
}
```

当 `verdict == "FAIL"` 时，`blocking_issues` 必须精确列出需返工的图号或小节标题及具体重做要求。
