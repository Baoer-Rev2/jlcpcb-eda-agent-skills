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

    # Case 4 (Real 555): 锂电池供电 Type-C 充电 555 呼吸灯板（SHEET/main/1.esch2 JSON-Lines 格式）
    real_555_path = ROOT / "examples/real_official_555/555_breathing_light.eprj3"
    real_555_path.parent.mkdir(parents=True, exist_ok=True)
    real_555_jsonl = [
        {"type": "DOCHEAD", "format": "esch2", "edaVersion": "4.1.128"},
        {"type": "COMPONENT", "designator": "J1", "name": "TYPE-C-6P", "value": "USB-C-6P", "footprint": "USB-C-SMD_6P", "lcsc_part": "C2765186",
         "pins": {"A4": "VBUS_5V", "B4": "VBUS_5V", "A5": "CC1", "B5": "CC2", "A1": "GND", "B1": "GND"}},
        {"type": "COMPONENT", "designator": "R1", "name": "5.1k", "value": "5.1k", "footprint": "R0603", "lcsc_part": "C23186", "tolerance": "±1%",
         "pins": {"1": "CC1", "2": "GND"}},
        {"type": "COMPONENT", "designator": "R2", "name": "5.1k", "value": "5.1k", "footprint": "R0603", "lcsc_part": "C23186", "tolerance": "±1%",
         "pins": {"1": "CC2", "2": "GND"}},
        {"type": "COMPONENT", "designator": "U1", "name": "TP4056", "value": "TP4056", "footprint": "SOP-8_EP", "lcsc_part": "C16581",
         "pins": {"4": "VBUS_5V", "3": "GND", "5": "VBAT", "2": "PROG", "8": "VBUS_5V"},
         "pin_functions": {"4": "VCC", "3": "GND", "5": "BAT", "2": "PROG", "8": "CE"}},
        {"type": "COMPONENT", "designator": "R3", "name": "1.2k", "value": "1.2k", "footprint": "R0603", "lcsc_part": "C22765", "tolerance": "±1%",
         "pins": {"1": "PROG", "2": "GND"}},
        {"type": "COMPONENT", "designator": "C1", "name": "10uF", "value": "10uF", "footprint": "C0603", "lcsc_part": "C19702", "tolerance": "±10%",
         "pins": {"1": "VBUS_5V", "2": "GND"}},
        {"type": "COMPONENT", "designator": "C2", "name": "100nF", "value": "100nF", "footprint": "C0603", "lcsc_part": "C14663", "tolerance": "±10%",
         "pins": {"1": "VBUS_5V", "2": "GND"}},
        {"type": "COMPONENT", "designator": "BT1", "name": "LI-ION-3.7V", "value": "3.7V_LiIon", "footprint": "JST-PH-2P", "lcsc_part": "C131337",
         "pins": {"1": "VBAT", "2": "GND"}},
        {"type": "COMPONENT", "designator": "U2", "name": "NE555DR", "value": "NE555DR", "footprint": "SOIC-8", "lcsc_part": "C46749",
         "pins": {"8": "VBAT", "4": "VBAT", "1": "GND", "3": "PWM_LED", "2": "RC_555", "6": "RC_555", "7": "DIS_555"},
         "pin_functions": {"8": "VCC", "4": "RST", "1": "GND", "3": "OUT"}},
        {"type": "COMPONENT", "designator": "C4", "name": "100nF", "value": "100nF", "footprint": "C0603", "lcsc_part": "C14663", "tolerance": "±10%",
         "pins": {"1": "VBAT", "2": "GND"}},
        {"type": "COMPONENT", "designator": "R4", "name": "10k", "value": "10k", "footprint": "R0603", "lcsc_part": "C25804", "tolerance": "±1%",
         "pins": {"1": "VBAT", "2": "RC_555"}},
        {"type": "COMPONENT", "designator": "C3", "name": "100uF", "value": "100uF", "footprint": "C0805", "lcsc_part": "C14858", "tolerance": "±20%",
         "pins": {"1": "RC_555", "2": "GND"}},
        {"type": "COMPONENT", "designator": "R5", "name": "470R", "value": "470R", "footprint": "R0603", "lcsc_part": "C23179", "tolerance": "±1%",
         "pins": {"1": "PWM_LED", "2": "LED_A"}},
        {"type": "COMPONENT", "designator": "D1", "name": "LED_BLUE", "value": "LED_0603", "footprint": "LED0603", "lcsc_part": "C72041",
         "pins": {"1": "LED_A", "2": "GND"}},
    ]
    with zipfile.ZipFile(real_555_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zi_meta = zipfile.ZipInfo("project.json", date_time=(2026, 12, 15, 0, 0, 0))
        zf.writestr(zi_meta, json.dumps({"title": "555_Breathing_Light_TypeC", "edaVersion": "4.1.128"}, ensure_ascii=False, indent=2).encode("utf-8"))
        zi_esch2 = zipfile.ZipInfo("SHEET/main/1.esch2", date_time=(2026, 12, 15, 0, 0, 0))
        zf.writestr(zi_esch2, "\n".join(json.dumps(r, ensure_ascii=False) for r in real_555_jsonl).encode("utf-8"))
    created.append(real_555_path)

    return created


if __name__ == "__main__":
    files = build_all_fixtures()
    for f in files:
        print(f"Generated: {f.relative_to(ROOT)}")
