# Case 2：STM32F103C8T6 传感器控制板引脚桥接（`mcu_controller.eprj3`）

## 1. 测试目标
验证 `eda-mcu-bridge` 技能与 `scripts/eprj3_parser.py` 从 `.eprj3` 原理图网表中提取主控芯片引脚映射、过滤电源/系统引脚、校验引脚无冲突，并自动生成标准 C 语言头文件 `board_pins.h`。

## 2. 工程电路参数
- **主控芯片**：`U1` (`STM32F103C8T6`，`LQFP-48`，立创编号 `C8734`)
- **外设引脚映射**：
  - `PA2` -> `UART2_TX`
  - `PA3` -> `UART2_RX`
  - `PA5` -> `SPI1_SCK`
  - `PA6` -> `SPI1_MISO`
  - `PA7` -> `SPI1_MOSI`
  - `PB6` -> `I2C1_SCL`
  - `PB7` -> `I2C1_SDA`
  - `PC13` -> `LED_STATUS`
- **去耦与系统引脚**：`C1 = 100nF`（`VCC_3V3` 与 `GND` 之间），`NRST` 接 `MCU_NRST` 复位上拉网络。

## 3. 运行命令
```bash
python scripts/eprj3_parser.py --input examples/case2_mcu_controller/mcu_controller.eprj3 --mode mcu --pretty
```

## 4. 预期结果
参见 [expected_output.json](expected_output.json) 与 [expected_board_pins.h](expected_board_pins.h)：
- `mcu_family = "STM32"`
- `mapped_pin_count = 8`
- `status = "PASS"`，`issues` 为空
- 输出头文件包含 `LED_STATUS_PORT = GPIOC`、`LED_STATUS_PIN = GPIO_PIN_13` 等 8 组完整宏定义。
