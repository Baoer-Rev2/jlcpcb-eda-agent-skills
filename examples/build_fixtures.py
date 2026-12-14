#!/usr/bin/env python3
"""确定性生成 3 个参赛测试案例的标准 `.eprj3` 工程压缩包。"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def make_eprj3(rel_path: str, project_json: dict, sheet_json: dict) -> Path:
    """以固定时间戳写入规范的 `.eprj3` ZIP 归档，保证 SHA256 可复现。"""
    out_path = ROOT / rel_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, payload in [("project.json", project_json), ("SHEET/1.esch", sheet_json)]:
            zi = zipfile.ZipInfo(arcname, date_time=(2026, 12, 14, 0, 0, 0))
            zf.writestr(zi, json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"))
    return out_path


def build_all_fixtures() -> list[Path]:
    """生成全部 3 个案例 `.eprj3` 文件并返回路径列表。"""
    created: list[Path] = []

    # Case 1: 二阶 Sallen-Key 低通有源滤波器
    created.append(
        make_eprj3(
            "examples/case1_active_filter/active_filter.eprj3",
            {
                "title": "Case1_Active_LowPass_Filter",
                "edaVersion": "4.1.70",
                "topology": "Sallen-Key 2nd-Order Low-Pass",
            },
            {
                "components": [
                    {
                        "designator": "U1",
                        "name": "OPA2376AIDR",
                        "value": "OPA2376AIDR",
                        "footprint": "SOIC-8",
                        "lcsc_part": "C46750",
                        "category": "opamp",
                        "pins": {
                            "3": "NET_IN_MID",
                            "2": "FILTER_OUT",
                            "6": "FILTER_OUT",
                            "8": "VCC_5V",
                            "4": "GND",
                        },
                        "pin_functions": {
                            "3": "IN+",
                            "2": "IN-",
                            "6": "OUT",
                            "8": "VCC",
                            "4": "GND",
                        },
                    },
                    {
                        "designator": "R1",
                        "name": "10k",
                        "value": "10k",
                        "footprint": "R0603",
                        "lcsc_part": "C25804",
                        "tolerance": "±1%",
                        "pins": {"1": "SIG_IN", "2": "NET_RC_NODE"},
                    },
                    {
                        "designator": "R2",
                        "name": "10k",
                        "value": "10k",
                        "footprint": "R0603",
                        "lcsc_part": "C25804",
                        "tolerance": "±1%",
                        "pins": {"1": "NET_RC_NODE", "2": "NET_IN_MID"},
                    },
                    {
                        "designator": "C1",
                        "name": "10nF",
                        "value": "10nF",
                        "footprint": "C0603",
                        "lcsc_part": "C57112",
                        "tolerance": "±5%",
                        "pins": {"1": "NET_RC_NODE", "2": "FILTER_OUT"},
                    },
                    {
                        "designator": "C2",
                        "name": "10nF",
                        "value": "10nF",
                        "footprint": "C0603",
                        "lcsc_part": "C57112",
                        "tolerance": "±5%",
                        "pins": {"1": "NET_IN_MID", "2": "GND"},
                    },
                    {
                        "designator": "C3",
                        "name": "100nF",
                        "value": "100nF",
                        "footprint": "C0603",
                        "lcsc_part": "C14663",
                        "tolerance": "±10%",
                        "pins": {"1": "VCC_5V", "2": "GND"},
                    },
                ]
            },
        )
    )

    # Case 2: STM32F103C8T6 传感器控制板
    created.append(
        make_eprj3(
            "examples/case2_mcu_controller/mcu_controller.eprj3",
            {"title": "Case2_STM32_Sensor_Controller", "edaVersion": "4.1.70"},
            {
                "components": [
                    {
                        "designator": "U1",
                        "name": "STM32F103C8T6",
                        "value": "STM32F103C8T6",
                        "footprint": "LQFP-48",
                        "lcsc_part": "C8734",
                        "category": "mcu",
                        "pins": {
                            "2": "LED_STATUS",
                            "7": "MCU_NRST",
                            "12": "UART2_TX",
                            "13": "UART2_RX",
                            "15": "SPI1_SCK",
                            "16": "SPI1_MISO",
                            "17": "SPI1_MOSI",
                            "24": "VCC_3V3",
                            "23": "GND",
                            "42": "I2C1_SCL",
                            "43": "I2C1_SDA",
                            "48": "VCC_3V3",
                            "47": "GND",
                        },
                        "pin_functions": {
                            "2": "PC13",
                            "7": "NRST",
                            "12": "PA2",
                            "13": "PA3",
                            "15": "PA5",
                            "16": "PA6",
                            "17": "PA7",
                            "24": "VDD",
                            "23": "VSS",
                            "42": "PB6",
                            "43": "PB7",
                            "48": "VDD",
                            "47": "VSS",
                        },
                    },
                    {
                        "designator": "C1",
                        "name": "100nF",
                        "value": "100nF",
                        "footprint": "C0603",
                        "lcsc_part": "C14663",
                        "tolerance": "±10%",
                        "pins": {"1": "VCC_3V3", "2": "GND"},
                    },
                    {
                        "designator": "R1",
                        "name": "10k",
                        "value": "10k",
                        "footprint": "R0603",
                        "lcsc_part": "C25804",
                        "tolerance": "±1%",
                        "pins": {"1": "VCC_3V3", "2": "MCU_NRST"},
                    },
                ]
            },
        )
    )

    # Case 3: 五维缺陷故障注入工程
    created.append(
        make_eprj3(
            "examples/case3_fault_injection/fault_injection.eprj3",
            {"title": "Case3_Fault_Injection_Audit", "edaVersion": "4.1.70"},
            {
                "components": [
                    {
                        "designator": "U1",
                        "name": "OPA2376AIDR",
                        "value": "OPA2376AIDR",
                        "footprint": "SOIC-8",
                        "lcsc_part": "C46750",
                        "category": "opamp",
                        "pins": {
                            "3": "SIG_IN",
                            "2": "SIG_FB",
                            "6": "NC",
                            "8": "VCC_3V3",
                            "4": "GND",
                        },
                        "pin_functions": {
                            "3": "IN+",
                            "2": "IN-",
                            "6": "OUT",
                            "8": "VCC",
                            "4": "GND",
                        },
                    },
                    {
                        "designator": "R1",
                        "name": "10k",
                        "value": "10k",
                        "footprint": "R0603",
                        "lcsc_part": "C25804",
                        "tolerance": "±1%",
                        "pins": {"1": "SIG_IN", "2": "SIG_FB"},
                    },
                    {
                        "designator": "R2",
                        "name": "TBD",
                        "value": "TBD",
                        "footprint": "",
                        "lcsc_part": "",
                        "tolerance": "",
                        "pins": {"1": "SIG_FB", "2": "GND"},
                    },
                    {
                        "designator": "R3",
                        "name": "0R",
                        "value": "0R",
                        "footprint": "R0603",
                        "lcsc_part": "C21189",
                        "tolerance": "±5%",
                        "pins": {"1": "VCC_3V3", "2": "GND"},
                    },
                ]
            },
        )
    )

    return created


if __name__ == "__main__":
    files = build_all_fixtures()
    for f in files:
        print(f"Generated: {f.relative_to(ROOT)}")
