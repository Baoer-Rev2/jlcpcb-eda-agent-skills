# Case 1：二阶 Sallen-Key 有源低通滤波器（`active_filter.eprj3`）

## 1. 测试目标
验证 `eda-sim-doctor` 技能与 `scripts/eprj3_parser.py` 对模拟有源滤波电路的解包、标称参数解析、阻容容差边界计算（Worst-Case Corner）及运放去耦审计能力。

## 2. 工程电路参数
- **核心运放**：`U1` (`OPA2376AIDR`，`SOIC-8`，立创编号 `C46750`)
- **拓扑结构**：单位增益二阶 Sallen-Key 低通滤波器
- **核心 RC 器件**：
  - `R1 = 10k` (`±1%`, `R0603`, `C25804`)
  - `R2 = 10k` (`±1%`, `R0603`, `C25804`)
  - `C1 = 10nF` (`±5% C0G`, `C0603`, `C57112`)
  - `C2 = 10nF` (`±5% C0G`, `C0603`, `C57112`)
- **电源去耦**：`C3 = 100nF` (`±10%`, `C0603`, `C14663`) 跨接于 `VCC_5V` 与 `GND`

## 3. 运行命令
```bash
python scripts/eprj3_parser.py --input examples/case1_active_filter/active_filter.eprj3 --mode filter --pretty
```

## 4. 预期结果
参见 [expected_output.json](expected_output.json)：
- 标称截止频率 $f_c = 1591.55\text{ Hz}$
- 最坏容差截止频率区间 $[1500.75\text{ Hz}, 1692.24\text{ Hz}]$（最大漂移 `6.33%`）
- 品质因数 $Q = 0.5$
- 诊断状态 `status = "PASS"`，且 `issues` 为空。
