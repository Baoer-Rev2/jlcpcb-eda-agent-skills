---
name: eda-sim-doctor
description: 解析嘉立创EDA专业版（.eprj3）模拟电路（有源滤波、运算放大、信号调理）网表与器件参数，执行标称值换算、拓扑识别及阻容容差敏感度分析，输出结构化诊断报告。
---

# `eda-sim-doctor` 模拟电路参数解析与容差仿真诊断技能

## 1. 技能定位与适用范围

本技能面向**有源滤波（Sallen-Key / MFB）、运算放大与信号调理电路**，通过 `scripts/eprj3_parser.py` 从 `.eprj3` 工程中提取结构化网表与器件属性，完成以下自动化诊断：

1. **单位标准化解析**：自动识别电阻（`Ω` / `R` / `k` / `M`）、电容（`pF` / `nF` / `uF` / `μF`）、电感（`nH` / `uH` / `mH`）与容差标称（`±1%`、`±5%`、`±10%`）。
2. **拓扑结构识别**：根据运放引脚与 RC 连接关系，识别二阶 Sallen-Key 低通/高通滤波器、反相/同相比例放大器及电阻分压调理网络。
3. **容差边界分析（Worst-Case Corner Analysis）**：结合器件精度计算截止频率 $f_c$、品质因数 $Q$ 与直流增益 $A_v$ 的标称值及最坏上下界 $[f_{c,\min}, f_{c,\max}]$。
4. **供电与退耦核查**：核查运放电源轨去耦电容（通常要求 `100nF` 就近放置）与参考电压/偏置网络完整性。

---

## 2. 标准调用流程

### 步骤 1：解包与提取工程网表
```bash
python scripts/eprj3_parser.py --input examples/case1_active_filter/active_filter.eprj3 --analyze-filter --pretty
```

### 步骤 2：参数校验与容差诊断规则
Agent 在读取解析输出的 JSON 后，必须逐项执行以下检查：

| 检查项 | 判据 / 计算公式 | 告警等级 | 处置建议 |
| :--- | :--- | :--- | :--- |
| **截止频率计算** | Sallen-Key（等值 $R,C$）：$f_c = \frac{1}{2\pi R C}$，一般式：$f_c = \frac{1}{2\pi \sqrt{R_1 R_2 C_1 C_2}}$ | `INFO` / `WARN` | 若偏离设计目标 $>10\%$，建议调整 E24/E96 阻容组合 |
| **容差漂移边界** | $f_{c,\min} = \frac{1}{2\pi \sqrt{R_{1,\max} R_{2,\max} C_{1,\max} C_{2,\max}}}$，$f_{c,\max}$ 同理取下界 | `WARN` | 若电容容差 $\ge 10\%$（如 X7R/Y5V）导致 $f_c$ 漂移过大，建议改用 `C0G/NP0 ±5%` 电容 |
| **品质因数 $Q$ 稳定性** | $Q = \frac{\sqrt{R_1 R_2 C_1 C_2}}{C_2(R_1+R_2) + R_1 C_1 (1-K)}$（单位增益 $K=1$） | `WARN` / `ERROR` | 若 $Q > 5$ 且电容容差 $>5\%$，提示自激/过冲风险 |
| **运放去耦缺失** | 检查运放 `VCC`/`VDD` 引脚所在电源网络是否挂载 $\le 1\mu\text{F}$ 陶瓷电容 | `ERROR` | 阻断放行，提示补充 `100nF` 去耦电容 |
| **器件属性缺失** | `footprint` 或 `lcsc_part` 为空 | `WARN` / `ERROR` | 禁止直接导出生产 BOM |

---

## 3. 输出规范

Agent 必须输出两部分内容：
1. **人类可读诊断摘要（Markdown）**：列出拓扑类型、关键位号、标称 $f_c$、容差边界 $[f_{c,\min}, f_{c,\max}]$、去耦与 BOM 审计结论。
2. **结构化 JSON 报告**：供 `eda-multi-model-gate` 门禁技能消费，必须包含：
   - `status`: `"PASS"` | `"WARN"` | `"FAIL"`
   - `topology`: 识别出的电路拓扑
   - `nominal_fc_hz`、`fc_min_hz`、`fc_max_hz`
   - `issues`: `[{"severity": "ERROR|WARN", "code": "...", "message": "..."}]`

---

## 4. 嘉立创EDA专业版 CLI 实时诊断与画布自动回写（已实测）

当本地已打开嘉立创EDA专业版（`V4.1.128+`）原理图画布时，可直接运行 [cli_filter_diagnose_tune.js](../../scripts/cli_filter_diagnose_tune.js) 执行真实画布闭环：

```bash
# 通过 Git Bash（或 PowerShell 配合 | Out-String）执行诊断、E24 阻值匹配与画布实时回写
lceda-pro invoke --session <sessionId> \
  --code-file scripts/cli_filter_diagnose_tune.js \
  --args '{"targetFcHz":1000,"rTol":0.05,"cTol":0.10,"applyFix":true}'

# 紧接着执行 0-ERC 门禁复检，确认无悬空引脚、无 ATTRMATCHCODE 料号不一致
lceda-pro invoke --session <sessionId> \
  --code-file scripts/cli_gate_check.js
```

### 核心工程闭环能力
1. **防呆体检**：自动识别运放型号（拦截 `LM386` 等音频功放误用于精密滤波）并核查电源去耦电容（如 `C2 100nF`）。
2. **E24 标准阻值匹配**：保持电容 `C1` 不变，反推目标 $f_c$ 所需理想阻值并自动匹配最接近的 E24 标准阻值（如 `1000 Hz` 匹配 `16kΩ`，误差 `-0.53%`）。
3. **BOM/料号一致性同步（消除 `ATTRMATCHCODE`）**：在线检索对应阻值的真实立创商城 0603 器件并在原坐标与旋转角度下原地替换（离线时回退为 `otherProperty` 快照安全改值），同时更新画布顶部蓝色设计参数注释并保存。

---

## 5. 异常与容错约定

- 若 `.eprj3` 损坏或缺少 RC/运放连接，必须直接返回解析模块的中文错误提示，严禁脑补未在网表中出现的阻容值。
- 若器件未标注容差，默认按保守工程容差（电阻 `±1%`、电容 `±10%`）并在报告中显式注明“使用默认容差假设”。
