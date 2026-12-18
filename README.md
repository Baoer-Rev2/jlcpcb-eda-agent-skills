#嘉立创EDA AI生态热身赛 #嘉立创EDAAI生态热身赛

# 嘉立创EDA AI Agent 硬件验证与固件桥接技能套件（`jlcpcb-eda-agent-skills`）

> 面向**嘉立创EDA AI驱动硬件开发工具生态热身赛 - AI Agent 赛道**的开源 Agent Skills 与双轨工程验证工具链：将大模型从“侧边栏问答”升级为**可解包原理图网表（兼容 ZIP 与专业版文件夹 `.eprj3`/`.esch2`）、可计算模拟电路容差、可双向对账修复 MCU 固件头文件、且具备多模型交叉审图与 `lceda-pro` 实机 CLI 闭环能力**的确定性硬件工程助手。

---

## 1. 项目定位

在实际硬件研发中，大模型直接读写原理图或驱动 EDA 导出生产文件常面临三大痛点：
1. **数值幻觉**：模拟滤波/放大电路的阻容截止频率、容差漂移与去耦缺陷无法靠“看图猜数”保证准确。
2. **软硬脱节**：原理图 MCU 网络变更后，固件头文件（`board_pins.h` / `motor.h`）依赖人工对照抄写，极易引出引脚接反、改板漏同步或漏定义等软硬冲突。
3. **无门禁盲导**：单模型生成设计后若未经硬规则核验与官方 DRC 校验直接调用 CLI 导出 Gerber/BOM，存在直接打板返工风险。

本项目基于 **纯 Python 标准库（零第三方依赖） + 嘉立创EDA专业版实机 CLI JS 脚本（`lceda-pro V4.1.128+`） + 标准化 `SKILL.md` 规范**，构建**“离线静态解析与固件对账 ↔ 在线实机画布绘图/调参/DRC 门禁”**双轨闭环工作流。

---

## 2. 系统架构图（双轨闭环）

```mermaid
flowchart TD
    A[".eprj3 工程\n(ZIP 归档 / 文件夹工程 / .esch2)"] --> B["scripts/eprj3_parser.py\n安全解包 / 网表与器件属性提取"]
    N["Protel 2.0 网表 (.net)\n+ 固件头文件 (motor.h)"] --> R["scripts/mcu_pin_reconcile.py\n软硬双向防打架对账与一键修复"]

    B --> C["skills/eda-sim-doctor\n模拟滤波拓扑与容差边界诊断"]
    B --> D["skills/eda-mcu-bridge\nSTM32 / TI MSPM0 头文件生成与对账"]
    R --> D
    B --> E["skills/eda-multi-model-gate\n五维硬规则审计 + 多模型交叉复核"]

    C --> E
    D --> E

    E -->|"error_count > 0 或交叉审图未通过"| F["GATE_BLOCKED\n阻断生产导出并输出中文缺陷定位"]
    E -->|"0 ERROR 且双模型均 PASS"| G["GATE_OPEN_READY_FOR_CLI\n放行调用 lceda-pro 实机 CLI"]

    G --> H["实机 CLI 脚本集群 (scripts/*.js)\ncli_gate_check / cli_auto_annotate / cli_filter_diagnose_tune\ngen_filter_sch / gen_mcu_motor_sch / cli_export_netlist"]
```

---

## 3. 目录结构

```text
.
├── README.md                                  # 项目总览、双轨架构说明与目标验收表
├── .gitignore                                 # Git 忽略规则
├── skills/
│   ├── eda-sim-doctor/SKILL.md                # 模拟电路参数解析、容差诊断与实机回写规范
│   ├── eda-mcu-bridge/SKILL.md                # STM32/MSPM0 头文件生成与 Protel2 双向对账规范
│   └── eda-multi-model-gate/SKILL.md          # 五维门禁、多模型交叉审图与 CLI 联动规范
├── scripts/
│   ├── eprj3_parser.py                        # 纯 Python 标准库 .eprj3(ZIP/文件夹)/.esch2 解析与诊断 CLI
│   ├── mcu_pin_reconcile.py                   # Protel2 网表 <-> MSPM0 motor.h 对账与 --apply-fix 修复脚本
│   ├── gen_filter_sch.js                      # 实机 CLI：0-ERC 自动绘制一阶有源高通滤波器
│   ├── cli_filter_diagnose_tune.js            # 实机 CLI：防呆体检 + E24 匹配 + 商城料号原地替换回写
│   ├── gen_mcu_motor_sch.js                   # 实机 CLI：新建 P2 页绘制 MSPM0G3507 <-> TB6612 并导出网表
│   ├── cli_gate_check.js                      # 实机 CLI：官方 DRC + 未编号 '?' 位号门禁检查
│   ├── cli_auto_annotate.js                   # 实机 CLI：自动重编位号（含 otherProperty 快照保护）
│   └── cli_export_netlist.js                  # 实机 CLI：导出 Protel 2.0 网表
├── examples/
│   ├── build_fixtures.py                      # 确定性生成 Case1~3 + real_official_555 ZIP 夹具
│   ├── case1_active_filter/                   # 案例 1：二阶 Sallen-Key 低通滤波器
│   ├── case2_mcu_controller/                  # 案例 2：STM32F103C8T6 控制板引脚桥接
│   ├── case3_fault_injection/                 # 案例 3：五维缺陷注入与门禁拦截
│   ├── real_official_555/                     # 案例 4a：555 Type-C 锂电池呼吸灯（ZIP + .esch2 JSONL）
│   └── real_mcu_tb6612/                       # 案例 5：真实 Protel2 网表 <-> motor.h（含修复对照 motor_fixed.h）
├── 555测试/555_Breath_Real/                   # 案例 4b：真实专业版 V4.1.128 生成的文件夹格式 .eprj3 + .esch2
├── docs/
│   ├── JLCEDA_CLI_API.md                      # lceda-pro CLI 接口实测手册
│   └── JLCEDA_EPRJ3_SPEC.md                   # .eprj3 / .esch2 归档与记录流格式规范
├── tests/
│   └── verify_all.py                          # 一键 6/6 全量验收与结构化报告脚本
└── compatibility/
    ├── COMPATIBILITY.md                       # 多厂商模型实测档案表
    └── logs/                                  # 实测原始输出日志归档目录
```

---

## 4. 安装与前置环境

1. **Python 环境**：Python `3.10+`（本仓库 Python 工具链**仅使用 Python 标准库**，无需 `pip install` 任何第三方包）。
2. **获取仓库与安装 Skills**：
   将 `skills/` 下的三个技能目录复制或软链接至你的 AI Agent 技能目录（如 `~/.gemini/antigravity/skills/`、`~/.claude/skills/` 或 `~/.codex/skills/`）。
3. **（可选）连接嘉立创EDA专业版 CLI**：
   - 安装嘉立创EDA专业版桌面客户端（`V4.1.128` 或更高版本，内置 `lceda-pro` / `easyeda-pro` CLI）。
   - Windows PowerShell 下调用 `lceda-pro` 需附带 `| Out-String`（或使用 Git Bash）以捕获 Electron 标准输出，详见 `skills/eda-multi-model-gate/SKILL.md` 与 `docs/JLCEDA_CLI_API.md`。

---

## 5. 六大测试案例运行命令与预期结果

`scripts/eprj3_parser.py` 同时支持 `--mode {extract,filter,mcu,audit}` 与三份 `SKILL.md` 中的语义化别名参数（`--extract` / `--analyze-filter` / `--gen-mcu-header` / `--audit`），按任意文档调用均可直接跑通：

### 案例 1：模拟有源滤波参数与容差诊断（`case1_active_filter`）
```bash
python scripts/eprj3_parser.py --input examples/case1_active_filter/active_filter.eprj3 --analyze-filter --pretty
# 等价于: --mode filter
```
- **预期结果**：识别 `Sallen-Key 2nd-Order Low-Pass` 拓扑，计算标称截止频率 `nominal_fc_hz = 1591.55`，最坏容差区间 `[1500.75, 1692.24] Hz`（漂移 `±6.33%`），品质因数 `Q = 0.5`，去耦与 BOM 完整，`status = "PASS"`。

### 案例 2：STM32 原理图到 C 头文件自动生成（`case2_mcu_controller`）
```bash
python scripts/eprj3_parser.py --input examples/case2_mcu_controller/mcu_controller.eprj3 --gen-mcu-header --pretty
# 等价于: --mode mcu
```
- **预期结果**：识别主控 `STM32F103C8T6`（`mcu_family = "STM32"`），自动过滤供电/复位系统引脚，完成 `8` 路外设引脚无冲突映射，`status = "PASS"`，输出含 `#ifndef BOARD_PINS_H` 及 `LED_STATUS_PORT` / `LED_STATUS_PIN` 等宏定义的标准 C 头文件。

### 案例 3：五维缺陷注入与门禁拦截（`case3_fault_injection`）
```bash
python scripts/eprj3_parser.py --input examples/case3_fault_injection/fault_injection.eprj3 --audit --pretty
# 等价于: --mode audit
```
- **预期结果**：精准拦截全部 5 类预设故障（`ERR_MISSING_DECOUPLING`、`ERR_INCOMPLETE_BOM`、`ERR_POWER_SHORT_RISK`、`ERR_FLOATING_CRITICAL_PIN`、`ERR_INVALID_VALUE`），输出中文缺陷定位且锁定门禁 `gate_status = "GATE_BLOCKED"`（`error_count = 6`）。

### 案例 4：真实 555 呼吸灯工程解析（ZIP `.esch2` 与文件夹 `.eprj3`）
```bash
# 4a. ZIP 归档版 .eprj3（JSON-Lines .esch2）
python scripts/eprj3_parser.py --input examples/real_official_555/555_breathing_light.eprj3 --audit --pretty

# 4b. 真实专业版 V4.1.128 文件夹工程版 .eprj3（|| 管道分隔 .esch2，支持传 .eprj3 或工程目录）
python scripts/eprj3_parser.py --input 555测试/555_Breath_Real/555_Breath_Real.eprj3 --extract --pretty
```
- **预期结果**：ZIP 版解析出 `14` 个器件与 `10` 条网络，门禁通过 `GATE_OPEN_READY_FOR_CLI`；文件夹版识别 `eda_version = "4.1.128"`、提取 `12` 个器件实例与 `VBUS_5V`/`VBAT` 网络。

### 案例 5：真实 Protel2 网表 ↔ MSPM0G3507 `motor.h` 双向对账与修复（`real_mcu_tb6612`）
```bash
# 1. 对账检测：对初始含缺陷样本 motor.h 触发拦截（返回退出码 2）
python scripts/mcu_pin_reconcile.py --netlist examples/real_mcu_tb6612/mspm0_tb6612_netlist.net --header examples/real_mcu_tb6612/motor.h

# 2. 修复参考对比：已修复样本 motor_fixed.h 通过对账（返回退出码 0）
python scripts/mcu_pin_reconcile.py --netlist examples/real_mcu_tb6612/mspm0_tb6612_netlist.net --header examples/real_mcu_tb6612/motor_fixed.h
```
- **预期结果**：第一步精准拦截 3 类软硬冲突（`AIN1`/`AIN2` 接反 `SWAPPED`、`BIN2` 改板未同步 `MISMATCH`、`STBY` 漏写 `MISSING`）并返回退出码 `2`；使用 `--apply-fix`（或校验 `motor_fixed.h`）后输出 `0 conflicts (SYNC_PASSED)`。

### 案例 6 与一键全量回归验收（`6/6`）
```bash
python tests/verify_all.py --log-out compatibility/logs/gemini_local_verify.log
```
- **预期结果**：依次校验 `case1_active_filter`、`case2_mcu_controller`、`case3_fault_injection`、`real_official_555`（含 ZIP 与文件夹 `.esch2`）、`real_mcu_tb6612`（含临时目录修复闭环 + 仓库 `motor.h`/`motor_fixed.h` 校验）、`error_handling_security`（6 项异常捕获与 Zip Slip 防御断言），输出 **`ALL_PASSED (6/6)`** 并生成结构化日志。

---

## 6. 【目标验收表】

| 验收编号 | 验收项 | 对应交付物 | 验证命令 / 检查方式 | 预期验收标准 | 当前状态 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **AC-01** | 参赛根目录与开源说明规范 | `README.md`、`.gitignore` | 检查开头标签 `#嘉立创EDA AI生态热身赛`、架构图与验收表 | 根目录无多余嵌套同名父文件夹，包含完整双轨架构与中文说明 | 已完成 |
| **AC-02** | 三大核心 Agent Skill 规范 | `skills/eda-sim-doctor/SKILL.md`、`skills/eda-mcu-bridge/SKILL.md`、`skills/eda-multi-model-gate/SKILL.md` | 检查 YAML frontmatter、调用流程、CLI 参数与异常处理章节 | 三份规范完整覆盖拓扑容差、STM32/MSPM0、交叉审图与 CLI 门禁，参数与解析器 100% 对齐 | 已完成并对齐 |
| **AC-03** | 纯标准库 `.eprj3` / `.esch2` 解析与对账引擎 | `scripts/eprj3_parser.py`、`scripts/mcu_pin_reconcile.py` | 运行 `--mode` / `--analyze-filter` / `--gen-mcu-header` / `--audit` 及文件夹工程、Protel2 对账 | 零第三方依赖，兼容 ZIP 与文件夹 `.eprj3`/`.esch2`，具备 ZipSlip 防御与中文异常提示 | 已完成并实测 |
| **AC-04** | 六大测试案例与全量回归脚本 | `examples/*`、`555测试/555_Breath_Real/`、`tests/verify_all.py` | `python tests/verify_all.py` | `6/6` 校验项（Case1~3 + 真实 555 ZIP/文件夹 + 真实 MSPM0 对账 + 6 项异常安全测试）全部通过，退出码 `0` | 已完成并实测（`6/6`） |
| **AC-05** | 多厂商兼容性实测档案 | `compatibility/COMPATIBILITY.md`、`compatibility/logs/` | 检查字段对齐度与本地 `6/6` 实测日志 | 完整记录本地 Google Gemini `6/6` 实测日志，并规范预留跨模型验证条目 | 已完成 |
| **AC-06** | Git 版本库与 `lceda-pro` 实机 CLI 闭环 | Git 仓库 + `scripts/*.js`（6 个实机 CLI 脚本） | `git status` / `lceda-pro doctor` / 实机画布脚本 | Git 仓库已初始化并同步远端；6 个实机 CLI 脚本（画图/体检/E24 回写/DRC 门禁/自动编号/导出网表）落地 | 已完成并实机验证 |
