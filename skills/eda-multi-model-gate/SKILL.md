---
name: eda-multi-model-gate
description: 执行多模型交叉审图与硬规则校验，并在全部门禁项通过后安全调度嘉立创EDA专业版 CLI（lceda-pro / easyeda-pro）导出 Netlist、BOM 与 Gerber 生产文件。
---

# `eda-multi-model-gate` 多模型交叉审图与嘉立创EDA CLI 导出门禁规范

## 1. 设计原则

硬件生产导出（BOM / Gerber）具有不可逆成本。本技能禁止单一模型“自问自答后直接放行”，强制引入**静态硬规则引擎 + 多模型交叉审图 + 嘉立创EDA CLI 状态探测**三道门禁。

---

## 2. 五维硬性审图清单

在任何工程进入生产导出前，必须执行静态审计（可由 `python scripts/eprj3_parser.py --audit` 自动触发）：

| 编号 | 检查维度 | 硬性门禁条件 | 错误码 |
| :--- | :--- | :--- | :--- |
| **G1** | **供电与去耦** | 有源芯片（MCU / 运放）供电引脚必须连接有效电源网络且存在去耦电容 | `ERR_MISSING_DECOUPLING` |
| **G2** | **BOM 属性完整性** | 所有非测试点器件必须具备封装 `footprint` 与立创商城编号 `lcsc_part`（格式 `C\d+`） | `ERR_INCOMPLETE_BOM` |
| **G3** | **电源网络隔离** | 不允许电源轨之间直接短接（如 `VCC_3V3` 与 `GND` 串联于同一未限流二端器件） | `ERR_POWER_SHORT_RISK` |
| **G4** | **关键引脚连通性** | MCU 复位/调试引脚或运放输入/输出不得出现关键悬空 | `ERR_FLOATING_CRITICAL_PIN` |
| **G5** | **参数合理性** | 阻容感参数不得为负值、零值（除非标注 `0R` 跳线）或无法解析的占位符（如 `TBD`、`?`） | `ERR_INVALID_VALUE` |

---

## 3. 多模型交叉审图协议（Cross-Review Protocol）

1. **Primary Reviewer（模型 A，如 Google Gemini）**：运行 `eprj3_parser.py` 并生成结构化网表摘要与缺陷初审意见。
2. **Secondary Reviewer（模型 B，如 Anthropic Claude / 腾讯混元 WorkBuddy）**：基于同一份 `.eprj3` 提取摘要独立复核，重点核查模型 A 可能忽略的接口上拉、电平匹配与热功耗风险。
3. **Consensus Gate（门禁裁决）**：
   - 仅当 **静态硬规则 `error_count == 0`** 且 **模型 A 与模型 B 均给出 `PASS`** 时，门禁状态置为 `GATE_OPEN`。
   - 任意一方检出 `ERROR` 或静态审计失败，门禁状态锁定为 `GATE_BLOCKED`，并禁止调用任何生产导出命令。

---

## 4. 嘉立创EDA专业版 CLI 联动门禁

当门禁状态为 `GATE_OPEN` 时，按以下顺序验证并驱动本地嘉立创EDA专业版（`V4.1.70+`）CLI：

```bash
# 1. 环境与客户端健康检查
lceda-pro doctor

# 2. 打开本地工程会话
lceda-pro session open

# 3. 查询当前版本真实开放的 eda.* 接口（禁止硬编码猜接口）
lceda-pro doc api
```

### 导出阶段（门禁放行后执行）
通过 `eda.*` 扩展 API 或 CLI 会话依次执行：
1. 运行 PCB DRC 检查（确认零 DRC 违规）。
2. 导出网表（Netlist）并与 `eprj3_parser.py` 静态提取结果核对一致。
3. 导出 BOM 与 Gerber（`.zip`）至隔离输出目录。

### 本地 CLI 不可用时的降级策略
- 若本机尚未安装 `lceda-pro` / `easyeda-pro` CLI 或未开启专业版桌面端，门禁流程**不得伪造成功导出状态**，必须返回 `GATE_BLOCKED_CLI_UNAVAILABLE` 并输出前置静态审图报告与安装指引。
