# Case 3：多维度故障注入与门禁拦截测试（`fault_injection.eprj3`）

## 1. 测试目标
验证 `eda-multi-model-gate` 技能与 `scripts/eprj3_parser.py` 在面对硬件设计缺陷时的精准检出与门禁阻断能力，确保带有严重电气或 BOM 缺陷的工程无法绕过检查进入导出阶段。

## 2. 故意注入的 5 类典型缺陷
1. **G1 去耦缺失 (`ERR_MISSING_DECOUPLING`)**：运放 `U1` 供电网络 `VCC_3V3` 未挂载任何对地去耦电容。
2. **G2 BOM 缺失 (`ERR_INCOMPLETE_BOM`)**：电阻 `R2` 缺少 `footprint` 与合法立创商城编号 `lcsc_part`。
3. **G3 电源短路风险 (`ERR_POWER_SHORT_RISK`)**：电阻 `R3`（`0R`）直接跨接在 `VCC_3V3` 与 `GND` 之间。
4. **G4 关键引脚悬空 (`ERR_FLOATING_CRITICAL_PIN`)**：运放 `U1` 的 `OUT` 引脚为 `NC` 悬空状态。
5. **G5 非法占位符参数 (`ERR_INVALID_VALUE`)**：电阻 `R2` 标称值为 `"TBD"` 未定占位符。

## 3. 运行命令
```bash
python scripts/eprj3_parser.py --input examples/case3_fault_injection/fault_injection.eprj3 --mode audit --pretty
```

## 4. 预期结果
参见 [expected_output.json](expected_output.json)：
- `gate_status = "GATE_BLOCKED"`
- `error_count >= 5`
- 明确检出 `ERR_MISSING_DECOUPLING`、`ERR_INCOMPLETE_BOM`、`ERR_POWER_SHORT_RISK`、`ERR_FLOATING_CRITICAL_PIN` 与 `ERR_INVALID_VALUE` 全部 5 类错误码及中文诊断信息。
