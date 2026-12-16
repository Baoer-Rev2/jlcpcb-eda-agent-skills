# 真实网表 ↔ MSPM0G3507 + TB6612 固件头文件双向对账案例

- **真实网表来源**：通过嘉立创EDA专业版 `V4.1.128` CLI 在第二张原理图页 `P2`（0-ERC）真实导出的 Protel 2.0 网表 [mspm0_tb6612_netlist.net](mspm0_tb6612_netlist.net)。
- **待检固件头文件**：[motor.h](motor.h)（TI MSPM0 DriverLib 风格，包含 3 类典型软硬打架 Bug：`AIN1`/`AIN2` 接反、`BIN2` 改板未同步、`STBY` 漏写）。
- **已修复参考样本**：[motor_fixed.h](motor_fixed.h)（已按真实网表完成对账修复的标准参考头文件，可与 `motor.h` 对照验证）。

## 运行命令
```bash
# 1. 对账模式（检出冲突并返回非零退出码拦截编译）
python scripts/mcu_pin_reconcile.py --netlist examples/real_mcu_tb6612/mspm0_tb6612_netlist.net --header examples/real_mcu_tb6612/motor.h

# 2. 一键修复模式（自动备份 motor.h.bak，原地修复后自动复检输出 0 conflicts）
python scripts/mcu_pin_reconcile.py --netlist examples/real_mcu_tb6612/mspm0_tb6612_netlist.net --header examples/real_mcu_tb6612/motor.h --apply-fix
```
