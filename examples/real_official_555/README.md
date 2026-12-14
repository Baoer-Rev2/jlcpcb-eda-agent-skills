# 真实热身工程：锂电池供电 555 呼吸灯板（支持 Type-C 充电）

本目录保存基于嘉立创EDA专业版 `4.1.128` 规范构建的真实 `.eprj3` 工程示例 `555_breathing_light.eprj3`（采用 `SHEET/main/1.esch2` JSON-Lines 记录流格式）。

## 核心电路模块
1. **Type-C 充电输入**：`J1`（USB-C 6P，5V 输入 + CC1/CC2 `5.1k` 下拉识别电阻 `R1`/`R2`）
2. **锂电池充放电管理**：`U1`（`TP4056` 线性充电芯片，配置 `1.2k` 编程电阻 `R3` 与 `10uF` 滤波电容 `C1`/`C2`）+ `BT1`（3.7V 锂电池接口）
3. **NE555 呼吸灯振荡与驱动**：`U2`（`NE555DR`）、充放电 RC（`R4=10k`、`C3=100uF`）与呼吸指示 LED `D1`（限流电阻 `R5=470R`）

## 验证命令
```bash
python scripts/eprj3_parser.py --input examples/real_official_555/555_breathing_light.eprj3 --mode audit --pretty
```
