#!/usr/bin/env python3
"""原理图真实 Protel2 网表 ↔ TI MSPM0G3507 固件头文件（motor.h）双向防打架对账与一键修复脚本。

仅使用 Python 标准库实现：
- 默认对账模式：解析真实导出的 Protel2 `.net` 网表与 `motor.h`，精准检出 SWAPPED / MISMATCH / MISSING / CONFLICT 四类冲突；
  存在冲突时返回退出码 2（拦截编译/烧录）。
- `--apply-fix` 一键修复模式：先备份 `motor.h.bak`，原地修复宏定义与映射注释（绝不破坏原有函数声明与结构），
  修复后自动重跑一遍对账并验证输出 `0 conflicts (SYNC_PASSED)`。
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

# 匹配真实 Protel2 网表中的 MSPM0 引脚-功能网络名，如 PA12_PWMA, PB24_STBY
_NET_SIGNAL_RE = re.compile(r"^(P[AB])(\d{1,2})_([A-Z0-9_]+)$")
_PORT_MACRO_RE = re.compile(r"^\s*#define\s+DC_MOTOR_([A-Z0-9_]+)_PORT\s+(GPIO[AB])\b")
_PIN_MACRO_RE = re.compile(r"^\s*#define\s+DC_MOTOR_([A-Z0-9_]+)_PIN\s+DL_GPIO_PIN_(\d{1,2})\b")


def parse_protel2_netlist(netlist_path: Path) -> dict[str, dict[str, str]]:
    """从真实 Protel 2.0 网表中提取所有 MSPM0 引脚 ↔ 外设信号映射。"""
    if not netlist_path.exists():
        raise FileNotFoundError(f"网表文件不存在: {netlist_path}")

    text = netlist_path.read_text(encoding="utf-8", errors="replace")
    nets: dict[str, dict[str, str]] = {}

    # Protel 2.0 网络块格式：(\nNET_NAME \nPIN1 ...\n)
    for block in re.findall(r"\(\s*\r?\n([^\r\n]+)\r?\n(.*?)\)", text, flags=re.S):
        net_name = block[0].strip()
        m = _NET_SIGNAL_RE.match(net_name)
        if not m:
            continue
        port_prefix, pin_num, signal = m.group(1), m.group(2), m.group(3)
        port_letter = port_prefix[1]  # 'A' or 'B'
        nets[signal] = {
            "signal": signal,
            "net": net_name,
            "gpio": f"P{port_letter}{pin_num}",
            "port": f"GPIO{port_letter}",
            "pin": f"DL_GPIO_PIN_{pin_num}",
            "pin_num": pin_num,
        }

    if not nets:
        raise ValueError(f"未在网表 {netlist_path.name} 中识别到 P[A|B]<n>_<SIGNAL> 格式的控制网络")
    return nets


def parse_motor_header(header_path: Path) -> dict[str, dict[str, str]]:
    """解析 motor.h 中的 DC_MOTOR_<SIG>_PORT / DC_MOTOR_<SIG>_PIN 宏定义。"""
    if not header_path.exists():
        raise FileNotFoundError(f"头文件不存在: {header_path}")

    ports: dict[str, str] = {}
    pins: dict[str, str] = {}

    for line in header_path.read_text(encoding="utf-8").splitlines():
        mp = _PORT_MACRO_RE.match(line)
        if mp:
            ports[mp.group(1)] = mp.group(2)
            continue
        mn = _PIN_MACRO_RE.match(line)
        if mn:
            pins[mn.group(1)] = mn.group(2)

    parsed: dict[str, dict[str, str]] = {}
    for sig in sorted(set(ports) | set(pins)):
        port = ports.get(sig, "")
        pin_num = pins.get(sig, "")
        gpio = f"P{port[-1]}{pin_num}" if port and pin_num else ""
        parsed[sig] = {
            "signal": sig,
            "gpio": gpio,
            "port": port,
            "pin": f"DL_GPIO_PIN_{pin_num}" if pin_num else "",
            "pin_num": pin_num,
        }
    return parsed


def reconcile(
    sch_map: dict[str, dict[str, str]],
    fw_map: dict[str, dict[str, str]],
) -> dict[str, Any]:
    """执行原理图网表与固件头文件的双向防打架对账。"""
    conflicts: list[dict[str, str]] = []
    rows: list[dict[str, str]] = []

    # 先检测固件内部同引脚冲突（两个不同信号抢占同一 GPIO）
    gpio_owners: dict[str, list[str]] = {}
    for sig, info in fw_map.items():
        if info["gpio"]:
            gpio_owners.setdefault(info["gpio"], []).append(sig)
    for gpio, owners in gpio_owners.items():
        if len(owners) > 1:
            conflicts.append(
                {
                    "type": "CONFLICT",
                    "signal": "/".join(owners),
                    "schematic_gpio": "-",
                    "firmware_gpio": gpio,
                    "message": f"固件内部引脚冲突：多个信号 ({', '.join(owners)}) 同时绑定到 {gpio}",
                }
            )

    swapped_seen: set[str] = set()
    for sig, sch in sch_map.items():
        fw = fw_map.get(sig)
        if not fw or not fw["gpio"]:
            conflicts.append(
                {
                    "type": "MISSING",
                    "signal": sig,
                    "schematic_gpio": sch["gpio"],
                    "firmware_gpio": "(缺失)",
                    "message": f"缺失定义：原理图存在 {sig} ({sch['gpio']})，但 motor.h 中未定义",
                }
            )
            rows.append(
                {
                    "signal": sig,
                    "schematic": sch["gpio"],
                    "firmware": "(缺失)",
                    "status": "MISSING",
                }
            )
            continue

        if fw["gpio"] == sch["gpio"]:
            rows.append(
                {
                    "signal": sig,
                    "schematic": sch["gpio"],
                    "firmware": fw["gpio"],
                    "status": "OK",
                }
            )
            continue

        # 判断是否为互换接反（SWAPPED）
        partner = next(
            (
                other_sig
                for other_sig, other_sch in sch_map.items()
                if other_sig != sig
                and other_sch["gpio"] == fw["gpio"]
                and fw_map.get(other_sig, {}).get("gpio") == sch["gpio"]
            ),
            None,
        )
        if partner:
            rows.append(
                {
                    "signal": sig,
                    "schematic": sch["gpio"],
                    "firmware": fw["gpio"],
                    "status": "SWAPPED",
                }
            )
            pair_key = "+".join(sorted([sig, partner]))
            if pair_key not in swapped_seen:
                swapped_seen.add(pair_key)
                conflicts.append(
                    {
                        "type": "SWAPPED",
                        "signal": f"{sig} <-> {partner}",
                        "schematic_gpio": f"{sch['gpio']} / {sch_map[partner]['gpio']}",
                        "firmware_gpio": f"{fw['gpio']} / {fw_map[partner]['gpio']}",
                        "message": f"引脚接反：{sig} 与 {partner} 在固件中互换（原理图 {sig}={sch['gpio']}, {partner}={sch_map[partner]['gpio']}；代码写反为 {fw['gpio']} / {fw_map[partner]['gpio']}）",
                    }
                )
        else:
            rows.append(
                {
                    "signal": sig,
                    "schematic": sch["gpio"],
                    "firmware": fw["gpio"],
                    "status": "MISMATCH",
                }
            )
            conflicts.append(
                {
                    "type": "MISMATCH",
                    "signal": sig,
                    "schematic_gpio": sch["gpio"],
                    "firmware_gpio": fw["gpio"],
                    "message": f"改板未同步：{sig} 原理图为 {sch['gpio']}，固件仍为 {fw['gpio']}",
                }
            )

    status = "SYNC_PASSED" if len(conflicts) == 0 else "SYNC_BLOCKED"
    return {
        "skill": "eda-mcu-bridge",
        "status": status,
        "conflict_count": len(conflicts),
        "signal_count": len(sch_map),
        "rows": rows,
        "conflicts": conflicts,
    }


def apply_header_fix(
    header_path: Path,
    sch_map: dict[str, dict[str, str]],
) -> Path:
    """备份 motor.h.bak，并按原理图真实网表原地修复宏定义与注释区（不破坏原有函数声明）。"""
    backup_path = header_path.with_suffix(header_path.suffix + ".bak")
    shutil.copy2(header_path, backup_path)

    original = header_path.read_text(encoding="utf-8")
    lines = original.splitlines()

    # 1. 更新已有宏定义行，记录已处理的信号
    updated_lines: list[str] = []
    seen_ports: set[str] = set()
    seen_pins: set[str] = set()

    for line in lines:
        mp = _PORT_MACRO_RE.match(line)
        if mp and mp.group(1) in sch_map:
            sig = mp.group(1)
            seen_ports.add(sig)
            updated_lines.append(f"#define DC_MOTOR_{sig}_PORT          {sch_map[sig]['port']}")
            continue
        mn = _PIN_MACRO_RE.match(line)
        if mn and mn.group(1) in sch_map:
            sig = mn.group(1)
            seen_pins.add(sig)
            updated_lines.append(f"#define DC_MOTOR_{sig}_PIN           {sch_map[sig]['pin']}")
            continue
        updated_lines.append(line)

    # 2. 补充缺失的宏定义（插入在宏定义区结束注释前）
    missing_blocks: list[str] = []
    for sig, sch in sch_map.items():
        if sig not in seen_ports or sig not in seen_pins:
            missing_blocks.extend(
                [
                    "",
                    f"#define DC_MOTOR_{sig}_PORT          {sch['port']}",
                    f"#define DC_MOTOR_{sig}_PIN           {sch['pin']}",
                ]
            )

    if missing_blocks:
        final_lines: list[str] = []
        inserted = False
        for line in updated_lines:
            if not inserted and "引脚宏定义区结束" in line:
                final_lines.extend(missing_blocks)
                inserted = True
            final_lines.append(line)
        if not inserted:
            # 兜底插在 #endif 之前
            idx = max(i for i, ln in enumerate(final_lines) if "#endif" in ln)
            final_lines = final_lines[:idx] + missing_blocks + [""] + final_lines[idx:]
        updated_lines = final_lines

    # 3. 同步刷新顶部 `// G3507 <--> TB6612` 映射注释
    text_out = "\n".join(updated_lines) + "\n"
    comment_lines = [" * // G3507 <--> TB6612 引脚映射说明（已由 eda-mcu-bridge 按真实网表自动同步）："]
    for sig, sch in sch_map.items():
        comment_lines.append(f" * //   {sch['gpio']:<4} <--> {sig}")
    new_comment_block = "\n".join(comment_lines)

    text_out = re.sub(
        r" \* // G3507 <--> TB6612[\s\S]*?(?=\n \*/)",
        new_comment_block,
        text_out,
        count=1,
    )

    header_path.write_text(text_out, encoding="utf-8")
    return backup_path


def render_report(report: dict[str, Any], header_label: str) -> str:
    lines = [
        "========================================================================",
        f"MSPM0G3507 原理图真实网表 <-> {header_label} 双向防打架对账报告",
        "========================================================================",
        f"{'信号名':<10} | {'原理图真实引脚':<14} | {'固件代码引脚':<14} | {'对账状态'}",
        "-" * 72,
    ]
    for r in report["rows"]:
        lines.append(
            f"{r['signal']:<10} | {r['schematic']:<14} | {r['firmware']:<14} | {r['status']}"
        )
    lines.append("-" * 72)
    if report["conflicts"]:
        lines.append(f"检出冲突 ({report['conflict_count']} 项) -> 状态: {report['status']}（已拦截编译/烧录）")
        for idx, c in enumerate(report["conflicts"], 1):
            lines.append(f"  {idx}. [{c['type']}] {c['message']}")
    else:
        lines.append(f"0 conflicts ({report['status']}) - 原理图与固件引脚 100% 一致！")
    lines.append("========================================================================")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="原理图真实 Protel2 网表与 MSPM0 motor.h 双向对账及一键修复")
    parser.add_argument("--netlist", required=True, help="真实导出的 Protel2 网表文件路径 (.net)")
    parser.add_argument("--header", required=True, help="待检/待修复的固件头文件路径 (motor.h)")
    parser.add_argument("--apply-fix", action="store_true", help="备份 motor.h.bak 并原地自动修复，随后重跑复检")
    parser.add_argument("--json-only", action="store_true", help="仅输出 JSON 诊断报告")
    args = parser.parse_args(argv)

    netlist_path = Path(args.netlist)
    header_path = Path(args.header)

    sch_map = parse_protel2_netlist(netlist_path)
    fw_map = parse_motor_header(header_path)
    before_report = reconcile(sch_map, fw_map)

    if not args.apply_fix:
        if args.json_only:
            print(json.dumps(before_report, ensure_ascii=False, indent=2))
        else:
            print(render_report(before_report, header_path.name))
            print(json.dumps(before_report, ensure_ascii=False, indent=2))
        return 0 if before_report["conflict_count"] == 0 else 2

    backup_path = apply_header_fix(header_path, sch_map)
    fw_after = parse_motor_header(header_path)
    after_report = reconcile(sch_map, fw_after)
    combined = {
        "mode": "apply_fix",
        "backup_file": str(backup_path),
        "before_conflict_count": before_report["conflict_count"],
        "after": after_report,
    }
    if args.json_only:
        print(json.dumps(combined, ensure_ascii=False, indent=2))
    else:
        print(f"[BACKUP] 已备份原头文件至: {backup_path}")
        print(render_report(after_report, header_path.name))
        print(json.dumps(combined, ensure_ascii=False, indent=2))
    return 0 if after_report["conflict_count"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
