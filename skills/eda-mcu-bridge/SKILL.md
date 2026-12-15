---
name: eda-mcu-bridge
description: 基于嘉立创EDA专业版（.eprj3）原理图网表与引脚属性，自动生成面向 STM32 与 TI MSPM0 系列单片机的 C/C++ 引脚定义头文件（board_pins.h），并校验引脚冲突与外设映射一致性。
---

# `eda-mcu-bridge` 原理图到 MCU 引脚定义自动生成技能

## 1. 技能定位与支持芯片家族

本技能打通硬件原理图与嵌入式固件开发之间的“最后一公里”，从 `.eprj3` 解析结果中提取主控芯片（MCU）的全部网络映射，自动生成零手工抄写误差的 C/C++ 引脚头文件。

当前原生支持的 MCU 家族：
- **STM32 系列**（如 `STM32F103C8T6`、`STM32G431CBU6`、`STM32H743VIT6`）：自动拆解 `PA0`–`PH15` 为 `GPIOA`~`GPIOH` 与 `GPIO_PIN_0`~`GPIO_PIN_15`，兼容 STM32 HAL / LL 库宏命名风格。
- **TI MSPM0 系列**（如 `MSPM0G3507SPTR`、`MSPM0L1306`）：自动识别 `PA0`–`PB31` 引脚名与 TI DriverLib (`IOMUX_PINCM*` / `DL_GPIO_PIN_*`) 映射宏。

---

## 2. 执行步骤

### 步骤 1：解析 MCU 网表映射
```bash
python scripts/eprj3_parser.py --input examples/case2_mcu_controller/mcu_controller.eprj3 --gen-mcu-header --pretty
```

### 步骤 2：引脚识别与冲突校验规则

1. **主控器件定位**：扫描器件列表，匹配 `designator` 以 `U` 开头且 `value` / `name` 匹配 `STM32*` 或 `MSPM0*` 的核心器件。
2. **网络过滤与分类**：
   - **电源/地/系统引脚**：`VDD`、`VSS`、`GND`、`VDDA`、`VSSA`、`NRST`、`BOOT0`、`OSC_IN`/`OSC_OUT`、`SWDIO`/`SWCLK` 归类为系统引脚，仅写入注释区或调试宏，不生成通用 GPIO 操作宏。
   - **用户信号网络**：提取有效网络名（如 `I2C1_SCL`、`SPI1_MOSI`、`UART1_TX`、`ADC_VIN`、`PWM_TIM1_CH1`、`LED_STATUS`），自动规范化为合法 C 标识符（大写字母、数字与下划线）。
3. **冲突门禁检查**：
   - **同引脚多网络 / 短路**：同一物理引脚若绑定多个不兼容功能标签，立即抛出 `PIN_CONFLICT` 错误。
   - **同名信号多引脚冲突**：同一功能网络名（如两个引脚同时标为 `UART1_TX`）必须阻断生成并告警。
   - **悬空关键引脚**：若 `NRST`、`BOOT0` 或 `SWD` 关键引脚悬空且无上/下拉网络提示，输出 `WARN`。

---

## 3. 头文件生成规范（`board_pins.h`）

生成的头文件必须满足以下格式要求：
1. 标准 `#ifndef BOARD_PINS_H` / `#define BOARD_PINS_H` / `#endif` 头文件保护。
2. 头部注释包含：来源工程名称、工程 SHA256 摘要（前 12 位）、目标 MCU 型号及生成模式。
3. **按 STM32 风格输出**：
   ```c
   #define LED_STATUS_PORT        GPIOC
   #define LED_STATUS_PIN         GPIO_PIN_13
   #define LED_STATUS_GPIO_PIN    PC13
   ```
4. **按 TI MSPM0 风格输出**：
   ```c
   #define LED_STATUS_PORT        GPIOA
   #define LED_STATUS_PIN         DL_GPIO_PIN_0
   #define LED_STATUS_IOMUX       IOMUX_PINCM1
   ```

---

## 4. 真实 Protel2 网表 ↔ MSPM0G3507 `motor.h` 双向防打架对账与一键修复（已实测）

当本地嘉立创EDA专业版（`V4.1.128+`）原理图页通过 `eda.sch_ManufactureData.getNetlistFile('mspm0_tb6612_netlist', 'Protel2')` 导出真实 Protel 2.0 网表后，可使用 [mcu_pin_reconcile.py](../../scripts/mcu_pin_reconcile.py) 在编译/烧录前执行软硬双向防打架门禁：

```bash
# 1. 从第二张原理图页 P2 导出真实 Protel2 网表（绝不清空 P1）
lceda-pro invoke --session <sessionId> --code-file scripts/gen_mcu_motor_sch.js

# 2. 对账模式：检出 SWAPPED（引脚接反）/ MISMATCH（改板忘改代码）/ MISSING（漏写）/ CONFLICT（同引脚冲突）
# 存在冲突时返回非零退出码（2），可直接接入 CI/编译前置门禁拦截烧录
python scripts/mcu_pin_reconcile.py \
  --netlist examples/real_mcu_tb6612/mspm0_tb6612_netlist.net \
  --header examples/real_mcu_tb6612/motor.h

# 3. 一键修复模式：先备份 motor.h.bak，原地修复宏定义与注释（保留所有函数声明），随后自动复检
python scripts/mcu_pin_reconcile.py \
  --netlist examples/real_mcu_tb6612/mspm0_tb6612_netlist.net \
  --header examples/real_mcu_tb6612/motor.h \
  --apply-fix
```

---

## 5. 异常处理

- 若工程中未检测到受支持的 MCU 型号，输出中文明确提示：`未在工程中识别到支持的 MCU（STM32 / MSPM0），请检查器件型号命名`。
- 若网络名包含中文或非法 C 标识符字符，自动清洗并在注释中保留原始网络名以便溯源。
