# 多模型兼容性实测档案（Compatibility Matrix）

本档案用于记录本项目在不同 AI 模型 / Agent 运行时环境下的真实复现测试结果，字段严格对齐**嘉立创EDA AI驱动硬件开发工具生态热身赛**兼容性加分项要求。

> **记录规范**：
> 1. 每完成一次跨模型或跨平台实测，需执行 `git rev-parse --short HEAD` 填入**测试作品版本（Git Commit Hash）**。
> 2. 原始终端/会话日志统一归档于 `compatibility/logs/` 目录，禁止仅凭口头描述标记 `PASSED`。
> 3. 尚未在本地实际跑通或尚待切换模型实测的条目，状态保持 `PENDING`，待补充实测日志后更新。

## 标准兼容性实测记录表

| 模型厂商 | 模型名称及具体版本号 | 测试作品版本（Git Commit Hash） | 测试样例编号 | 运行命令 | 预期结果 | 实测日志路径 | 通过状态 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Google** | Gemini 4 Neon (Medium)（本地全量回归） | `HEAD`（本轮重构里程碑提交） | `case1` / `case2` / `case3` / `real_official_555`（ZIP + 文件夹 `.esch2`） / `real_mcu_tb6612` / `security` | `python tests/verify_all.py --log-out compatibility/logs/gemini_local_verify.log` | `ALL_PASSED (6/6)`：Case1 算出 `fc=1591.55 Hz`（兼容 `--analyze-filter`）；Case2 生成 8 路 STM32 引脚宏（兼容 `--gen-mcu-header`）；Case3 检出 6 项错误并输出 `GATE_BLOCKED`（兼容 `--audit`）；`real_official_555` 同时通过 ZIP 14 器件门禁与文件夹 `.esch2` 12 器件解析；`real_mcu_tb6612` 实测 `motor.h` 拦截 3 类冲突、修复后及 `motor_fixed.h` 均为 `0 conflicts`；异常防御 6/6 通过 | [gemini_local_verify.log](logs/gemini_local_verify.log) | `PASSED（本地 Python 3.12.12 实测 6/6）` |
| **OpenAI** | Codex CLI / GPT-5 Codex | `待回填` | `all_6_cases` | `python tests/verify_all.py --log-out compatibility/logs/codex_verify.log` | `ALL_PASSED (6/6)`，覆盖 `case1~3`、`real_official_555`、`real_mcu_tb6612` 及 6 项安全与异常边界断言 | `compatibility/logs/codex_verify.log`（待补充） | `PENDING` |
| **Google** | Gemini 2.5 Pro / Gemini CLI（含嘉立创EDA CLI 实机联动） | `待回填` | `case1_active_filter` + `lceda-pro` | `lceda-pro doctor && python scripts/eprj3_parser.py --input examples/case1_active_filter/active_filter.eprj3 --analyze-filter --pretty` | 确认 `lceda-pro` 健康检查通过，且 AI 依据 `skills/eda-sim-doctor/SKILL.md` 正确解读截止频率与容差边界 | `compatibility/logs/gemini_lceda_cli.log`（待补充） | `PENDING` |
| **Anthropic** | Claude Sonnet 4 / Claude Code CLI (`claude-sonnet-4-20250514`) | `待回填` | `case2_mcu_controller` | `python scripts/eprj3_parser.py --input examples/case2_mcu_controller/mcu_controller.eprj3 --gen-mcu-header --pretty` | 自动识别 `STM32F103C8T6`，输出 `mapped_pin_count=8` 且无引脚冲突的 `board_pins.h` | `compatibility/logs/claude_case2.log`（待补充） | `PENDING` |
| **腾讯混元** | 腾讯混元 WorkBuddy（Hunyuan Agent Runtime） | `待回填` | `case3_fault_injection` | `python scripts/eprj3_parser.py --input examples/case3_fault_injection/fault_injection.eprj3 --audit --pretty` | 严格触发五维审图阻断：`gate_status=GATE_BLOCKED`，检出 `error_count >= 5` 且禁止触发 Gerber/BOM 导出 | `compatibility/logs/hunyuan_workbuddy_case3.log`（待补充） | `PENDING` |

---

## 补充新实测记录的操作步骤

1. 在工作区完成提交后获取短 Hash：
   ```bash
   git rev-parse --short HEAD
   ```
2. 使用对应模型客户端加载本项目 `skills/*/SKILL.md`，运行对应测试命令并将完整输出保存至 `compatibility/logs/<vendor>_<case>.log`。
3. 将对应行的 `测试作品版本（Git Commit Hash）`、`实测日志路径` 与 `通过状态`（`PASSED` / `FAILED`）更新至上表并提交。
