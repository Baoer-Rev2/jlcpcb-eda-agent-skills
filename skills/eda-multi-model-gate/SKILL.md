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

## 4. 嘉立创EDA专业版 CLI 真实闭环联动（已实测）

当连接本地运行中的嘉立创EDA专业版客户端（`V4.1.128+`）时，优先使用本仓库提供的两个真实 CLI 闭环脚本直接作用于客户端活跃图形会话。

> **Windows PowerShell 输出捕获避坑**：`lceda-pro.exe` 为 Electron 入口，在 PowerShell 中直接执行不会输出到控制台，必须使用 `| Out-String` 管道或在 Git Bash（`bash.exe`）中调用，且每次调用后必须同时校验顶层 `ok` 与 `value` 业务字段。

### 步骤 A：获取活跃图形会话 ID
```powershell
lceda-pro doctor | Out-String
lceda-pro session list | Out-String
```

### 步骤 B：原理图急救门禁体检（`scripts/cli_gate_check.js`）
自动执行 `eda.sch_Document.save()` → `waitForAllDocsConsistent({ timeoutMs: 60000 })` → `eda.sch_Drc.check(true, false, true)` → `eda.sch_PrimitiveComponent.getAll()`，检出全部未编号位号（带 `?`）与官方 DRC 违规项并输出结构化门禁裁决（`GATE_BLOCKED` / `GATE_OPEN_READY_FOR_EXPORT`）：

```powershell
lceda-pro invoke --session <sessionId> --code-file scripts/cli_gate_check.js | Out-String
```

### 步骤 C：CLI 一键自动重编位号（`scripts/cli_auto_annotate.js`）
针对门禁检出的未编号器件（如 `U?`、`R?`、`C?`、`LED?`、`USB?`），按前缀自动顺序编号（避开已有编号），严格遵循官方属性保护规范（先 `get(id)` 读取 `getState_OtherProperty()` 快照，再随新位号一并通过 `eda.sch_PrimitiveComponent.modify(id, { designator, otherProperty })` 写回，随后 `save()` 并读回校验）：

```powershell
lceda-pro invoke --session <sessionId> --code-file scripts/cli_auto_annotate.js | Out-String
```

### 导出阶段（门禁放行后执行）
仅当 `cli_gate_check.js` 返回 `GATE_OPEN_READY_FOR_EXPORT` 且跨模型复核无异议时，放行导出 Netlist、BOM 与 Gerber（`.zip`）。

### 本地 CLI 不可用时的降级策略
- 若本机尚未安装 `lceda-pro` / `easyeda-pro` CLI 或未开启专业版桌面端，门禁流程**不得伪造成功导出状态**，必须返回 `GATE_BLOCKED_CLI_UNAVAILABLE` 并输出前置静态审图报告与安装指引。
