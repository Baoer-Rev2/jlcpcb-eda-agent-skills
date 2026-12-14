#嘉立创EDA AI生态热身赛

# 嘉立创EDA AI Agent 硬件验证与固件桥接技能套件（`jlcpcb-eda-agent-skills`）

> 面向**嘉立创EDA AI驱动硬件开发工具生态热身赛 - AI Agent 赛道**的开源 Agent Skills 与 `.eprj3` 静态工程解析工具链：将大模型从“侧边栏问答”升级为**可解包原理图网表、可计算模拟电路容差、可生成 MCU 引脚头文件、且具备多模型交叉审图与 CLI 导出门禁**的确定性硬件工程助手。

---

## 1. 项目定位

在实际硬件研发中，大模型直接读写原理图或驱动 EDA 导出生产文件常面临三大痛点：
1. **数值幻觉**：模拟滤波/放大电路的阻容截止频率、容差漂移与去耦缺陷无法靠“看图猜数”保证准确。
2. **软硬脱节**：原理图 MCU 网络变更后，固件头文件（`board_pins.h`）依赖人工对照抄写，极易引出引脚错位或冲突。
3. **无门禁盲导**：单模型生成设计后若未经硬规则核验直接调用 CLI 导出 Gerber/BOM，存在直接打板返工风险。

本项目基于 **纯 Python 标准库（零第三方依赖） + 标准化 `SKILL.md` 规范**，构建“解析 → 诊断/桥接 → 多模型交叉门禁 → 嘉立创EDA CLI 放行”的闭环工作流。

---

## 2. 系统架构图

```mermaid
flowchart TD
    A[".eprj3 工程文件 (ZIP/JSON)"] --> B["scripts/eprj3_parser.py\n安全解包 / 网表与器件属性提取"]
    B --> C["skills/eda-sim-doctor\n模拟滤波拓扑与容差边界诊断"]
    B --> D["skills/eda-mcu-bridge\nSTM32 / TI MSPM0 头文件生成"]
    B --> E["skills/eda-multi-model-gate\n五维硬规则审计 + 多模型交叉复核"]

    C --> E
    D --> E

    E -->|"error_count > 0 或交叉审图未通过"| F["GATE_BLOCKED\n阻断生产导出并输出中文缺陷定位"]
    E -->|"0 ERROR 且双模型均 PASS"| G["GATE_OPEN_READY_FOR_CLI\n调度 lceda-pro CLI 检查 DRC 并导出 Netlist/BOM/Gerber"]
```

---

## 3. 目录结构

```text
.
├── README.md                              # 项目总览、架构说明与目标验收表
├── .gitignore                             # Git 忽略规则
├── skills/
│   ├── eda-sim-doctor/SKILL.md            # 模拟电路参数解析与容差诊断规范
│   ├── eda-mcu-bridge/SKILL.md            # STM32 / TI MSPM0 引脚头文件生成规范
│   └── eda-multi-model-gate/SKILL.md      # 多模型交叉审图与 CLI 导出门禁规范
├── scripts/
│   └── eprj3_parser.py                    # 纯 Python 标准库 .eprj3 解包与诊断 CLI
├── examples/
│   ├── build_fixtures.py                  # 确定性生成 3 个示例 .eprj3 压缩包
│   ├── case1_active_filter/               # 案例 1：二阶 Sallen-Key 低通滤波器
│   ├── case2_mcu_controller/              # 案例 2：STM32F103C8T6 控制板引脚桥接
│   └── case3_fault_injection/             # 案例 3：五维缺陷注入与门禁拦截
├── tests/
│   └── verify_all.py                      # 一键全量测试与结构化报告脚本
└── compatibility/
    ├── COMPATIBILITY.md                   # 多厂商模型实测档案表
    └── logs/                              # 实测原始输出日志归档目录
```

---

## 4. 安装与前置环境

1. **Python 环境**：Python `3.10+`（本仓库脚本**仅使用 Python 标准库**，无需 `pip install` 任何第三方包）。
2. **获取仓库与安装 Skills**：
   将 `skills/` 下的三个技能目录复制或软链接至你的 AI Agent 技能目录（如 `~/.gemini/antigravity/skills/`、`~/.claude/skills/` 或 `~/.codex/skills/`）。
3. **（可选）连接最新版嘉立创EDA专业版 CLI**：
   - 安装嘉立创EDA专业版桌面客户端（`V4.1.70` 或更高版本，内置 `lceda-pro` / `easyeda-pro` CLI）。
   - 参考下文或 `skills/eda-multi-model-gate/SKILL.md` 完成 `lceda-pro doctor` 与官方 Skill 安装。

---

## 5. 三个测试案例运行命令与预期结果

### 案例 1：模拟有源滤波参数与容差诊断（`case1_active_filter`）
```bash
python scripts/eprj3_parser.py --input examples/case1_active_filter/active_filter.eprj3 --mode filter --pretty
```
- **预期结果**：识别 `Sallen-Key 2nd-Order Low-Pass` 拓扑，计算标称截止频率 `nominal_fc_hz = 1591.55`，最坏容差区间 `[1500.75, 1692.24] Hz`（漂移 `±6.33%`），品质因数 `Q = 0.5`，去耦与 BOM 完整，`status = "PASS"`。

### 案例 2：STM32 原理图到 C 头文件自动生成（`case2_mcu_controller`）
```bash
python scripts/eprj3_parser.py --input examples/case2_mcu_controller/mcu_controller.eprj3 --mode mcu --pretty
```
- **预期结果**：识别主控 `STM32F103C8T6`（`mcu_family = "STM32"`），自动过滤供电/复位系统引脚，完成 `8` 路外设引脚无冲突映射，`status = "PASS"`，输出含 `#ifndef BOARD_PINS_H` 及 `LED_STATUS_PORT` / `LED_STATUS_PIN` 等宏定义的标准 C 头文件。

### 案例 3：五维缺陷注入与门禁拦截（`case3_fault_injection`）
```bash
python scripts/eprj3_parser.py --input examples/case3_fault_injection/fault_injection.eprj3 --mode audit --pretty
```
- **预期结果**：精准拦截全部 5 类预设故障（`ERR_MISSING_DECOUPLING`、`ERR_INCOMPLETE_BOM`、`ERR_POWER_SHORT_RISK`、`ERR_FLOATING_CRITICAL_PIN`、`ERR_INVALID_VALUE`），输出中文缺陷定位且锁定门禁 `gate_status = "GATE_BLOCKED"`（`error_count >= 5`）。

### 一键全量验收
```bash
python tests/verify_all.py --log-out compatibility/logs/gemini_local_verify.log
```
- **预期结果**：同时执行 Case 1、Case 2、Case 3 与 5 项异常安全断言（文件缺失、非法 ZIP、Zip Slip 路径遍历、缺失 `project.json`、非法 JSON），输出 `ALL_PASSED (4/4)` 并生成结构化日志。

---

## 6. 【目标验收表】

| 验收编号 | 验收项 | 对应交付物 | 验证命令 / 检查方式 | 预期验收标准 | 当前状态 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **AC-01** | 参赛根目录与开源说明规范 | `README.md`、`.gitignore` | 检查开头标签 `#嘉立创EDA AI生态热身赛`、架构图与验收表 | 根目录无多余嵌套同名父文件夹，包含完整架构与中文说明 | 已完成 |
| **AC-02** | 三大核心 Agent Skill 规范 | `skills/eda-sim-doctor/SKILL.md`、`skills/eda-mcu-bridge/SKILL.md`、`skills/eda-multi-model-gate/SKILL.md` | 检查 YAML frontmatter、调用流程、门禁与异常处理章节 | 三份规范均完整覆盖拓扑容差、STM32/MSPM0、交叉审图与 CLI 门禁 | 已完成 |
| **AC-03** | 纯标准库 `.eprj3` 解析器 | `scripts/eprj3_parser.py` | 运行 `--mode extract/filter/mcu/audit` 及异常样本 | 零第三方依赖，具备 ZipSlip 防御、JSON/JSONL 容错与中文异常提示 | 已完成并实测 |
| **AC-04** | 3 个标准测试案例与全量脚本 | `examples/case1..3/`、`tests/verify_all.py` | `python tests/verify_all.py` | 4/4 校验项（3 案例 + 异常安全测试）全部通过，退出码为 `0` | 已完成并实测 |
| **AC-05** | 多厂商兼容性实测档案 | `compatibility/COMPATIBILITY.md`、`compatibility/logs/` | 检查字段对齐度与本地实测日志 | 完整预留 Google Gemini、Anthropic Claude、腾讯混元 WorkBuddy 条目并附带本地验证日志 | 已完成 |
| **AC-06** | Git 初始化与官方 CLI Skill 探测 | 本地 Git 仓库 / 官方 CLI 探测报告 | `git status` / `lceda-pro doctor` | 受本机未安装 Git 及未安装官方 CLI Skill 环境限制，已提供详细完成步骤与验证命令 | 待本机补齐环境后执行 |
