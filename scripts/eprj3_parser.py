#!/usr/bin/env python3
"""嘉立创EDA专业版（.eprj3）工程解包、网表提取、模拟滤波容差诊断、MCU引脚映射与静态门禁审计模块。

仅使用 Python 标准库实现，支持 Windows/macOS/Linux 跨平台运行。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import zipfile
import zlib
from dataclasses import asdict, dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any


# ---------------------------------------------------------------------------
# 异常定义（统一提供中文可读错误信息）
# ---------------------------------------------------------------------------


class Eprj3Error(Exception):
    """`.eprj3` 解析与检查基础异常。"""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"[{code}] {message}")


class Eprj3FileNotFoundError(Eprj3Error):
    """工程文件不存在或不可读。"""


class Eprj3FormatError(Eprj3Error):
    """文件格式不符合 `.eprj3` ZIP 归档要求。"""


class Eprj3SecurityError(Eprj3Error):
    """归档内存在路径遍历等安全风险条目。"""


class Eprj3CorruptError(Eprj3Error):
    """压缩包损坏或解包流异常。"""


class Eprj3StructureError(Eprj3Error):
    """工程内部缺少必要元数据或原理图文件。"""


class Eprj3ContentError(Eprj3Error):
    """JSON 内容或器件参数语法非法。"""


# ---------------------------------------------------------------------------
# 数据模型
# ---------------------------------------------------------------------------


@dataclass
class Component:
    """标准化器件属性模型。"""

    designator: str
    name: str
    value: str
    footprint: str = ""
    lcsc_part: str = ""
    tolerance: str = ""
    category: str = ""
    pins: dict[str, str] = field(default_factory=dict)
    pin_functions: dict[str, str] = field(default_factory=dict)


@dataclass
class ParsedProject:
    """解包并标准化后的工程对象。"""

    source_file: str
    sha256_short: str
    title: str
    eda_version: str
    sheet_files: list[str]
    components: list[Component]
    nets: dict[str, list[dict[str, str]]]
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """转换为可 JSON 序列化的字典。"""
        return {
            "source_file": self.source_file,
            "sha256_short": self.sha256_short,
            "title": self.title,
            "eda_version": self.eda_version,
            "sheet_files": self.sheet_files,
            "component_count": len(self.components),
            "net_count": len(self.nets),
            "components": [asdict(c) for c in self.components],
            "nets": self.nets,
            "metadata": self.metadata,
        }


# ---------------------------------------------------------------------------
# 单位换算与辅助工具
# ---------------------------------------------------------------------------

_UNIT_MULTIPLIERS: dict[str, float] = {
    "p": 1e-12,
    "pf": 1e-12,
    "n": 1e-9,
    "nf": 1e-9,
    "u": 1e-6,
    "uf": 1e-6,
    "μ": 1e-6,
    "μf": 1e-6,
    "m": 1e-3,
    "mh": 1e-3,
    "r": 1.0,
    "ω": 1.0,
    "ohm": 1.0,
    "f": 1.0,
    "h": 1.0,
    "k": 1e3,
    "kω": 1e3,
    "kohm": 1e3,
    "meg": 1e6,
    "mω": 1e6,
    "mohm": 1e6,
}

_POWER_NET_PATTERNS = re.compile(
    r"^(GND|AGND|DGND|PGND|VSS|VSSA|VCC|VDD|VDDA|VREF|3V3|3\.3V|5V|12V|\+3V3|\+5V|\+12V)(_[A-Z0-9_.]+)?$",
    re.IGNORECASE,
)

_GROUND_NET_PATTERNS = re.compile(r"^(GND|AGND|DGND|PGND|VSS|VSSA)(_[A-Z0-9_.]+)?$", re.IGNORECASE)
_SUPPLY_NET_PATTERNS = re.compile(
    r"^(VCC|VDD|VDDA|VREF|3V3|3\.3V|5V|12V|\+3V3|\+5V|\+12V)(_[A-Z0-9_.]+)?$",
    re.IGNORECASE,
)


def parse_electrical_value(raw_value: str, expected_kind: str) -> float:
    """解析阻容感标称值字符串（如 '10k', '100nF', '4.7uF', '0R'）为国际单位制数值。

    Args:
        raw_value: 器件标称值文本。
        expected_kind: 'resistor' | 'capacitor' | 'inductor'。

    Returns:
        换算后的标准物理量（欧姆 / 法拉 / 亨利）。
    """
    text = (raw_value or "").strip()
    if not text:
        raise Eprj3ContentError("ERR_INVALID_VALUE", f"器件参数为空（期望类型: {expected_kind}）")

    lowered = text.lower().replace(" ", "")
    if lowered in {"tbd", "?", "na", "n/a", "none", "null"}:
        raise Eprj3ContentError("ERR_INVALID_VALUE", f"器件存在未定占位符参数: '{raw_value}'")

    # 匹配如 10k, 10kΩ, 4.7uF, 100nF, 0R, 1M (在电阻中 M 为兆欧，在电容中 mF 通常不用或按毫法)
    match = re.match(r"^([+-]?\d+(?:\.\d+)?)\s*([a-zA-ZωΩμ]+)?$", text.strip())
    if not match:
        raise Eprj3ContentError("ERR_INVALID_VALUE", f"无法解析器件参数格式: '{raw_value}'")

    number = float(match.group(1))
    if number < 0:
        raise Eprj3ContentError("ERR_INVALID_VALUE", f"器件参数不能为负值: '{raw_value}'")

    unit = (match.group(2) or "").lower()
    if not unit:
        return number

    if unit == "m":
        # 电阻中单独的 'M' 习惯表示兆欧 (1e6)，其余默认毫 (1e-3)
        if expected_kind == "resistor" and "M" in text:
            return number * 1e6
        return number * 1e-3

    if unit in _UNIT_MULTIPLIERS:
        return number * _UNIT_MULTIPLIERS[unit]

    raise Eprj3ContentError("ERR_INVALID_VALUE", f"不支持的器件单位 '{unit}'（原始值: '{raw_value}'）")


def parse_tolerance(raw_tol: str, default_pct: float) -> tuple[float, bool]:
    """解析容差百分比字符串，返回 (容差比例 0~1, 是否使用默认值)。"""
    text = (raw_tol or "").strip()
    if not text:
        return default_pct / 100.0, True
    match = re.search(r"(\d+(?:\.\d+)?)\s*%", text)
    if not match:
        return default_pct / 100.0, True
    pct = float(match.group(1))
    if pct < 0 or pct > 100:
        raise Eprj3ContentError("ERR_INVALID_TOLERANCE", f"非法的器件容差百分比: '{raw_tol}'")
    return pct / 100.0, False


def _validate_zip_member(member_name: str) -> None:
    """防止 Zip Slip 路径遍历攻击。"""
    posix = PurePosixPath(member_name.replace("\\", "/"))
    if posix.is_absolute() or ".." in posix.parts or member_name.startswith("/"):
        raise Eprj3SecurityError(
            "ERR_ZIP_PATH_TRAVERSAL",
            f"检测到不安全的压缩包路径条目（可能存在路径遍历风险）: {member_name}",
        )


def _safe_json_loads(raw_bytes: bytes, file_label: str) -> Any:
    """带中文上下文提示的 JSON 解析。"""
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise Eprj3ContentError(
            "ERR_ENCODING",
            f"工程文件 {file_label} 不是有效的 UTF-8 编码: {exc}",
        ) from exc

    stripped = text.strip()
    if not stripped:
        raise Eprj3ContentError("ERR_EMPTY_JSON", f"工程文件 {file_label} 内容为空")

    try:
        return json.loads(stripped)
    except json.JSONDecodeError as exc:
        # 兼容嘉立创EDA专业版部分 .esch 按行 JSON（JSON Lines）存储格式
        lines = [ln.strip() for ln in stripped.splitlines() if ln.strip()]
        if len(lines) > 1:
            records: list[Any] = []
            try:
                for ln in lines:
                    records.append(json.loads(ln))
                return {"_jsonl_records": records}
            except json.JSONDecodeError:
                pass
        raise Eprj3ContentError(
            "ERR_INVALID_JSON",
            f"工程文件 JSON 解析失败（文件: {file_label}，第 {exc.lineno} 行第 {exc.colno} 列）: {exc.msg}",
        ) from exc


def _normalize_components_and_nets(
    sheet_payloads: list[tuple[str, Any]],
) -> tuple[list[Component], dict[str, list[dict[str, str]]]]:
    """从原理图载荷中标准化提取器件列表与网表字典。"""
    components: list[Component] = []
    nets: dict[str, list[dict[str, str]]] = {}

    def add_net_node(net_name: str, designator: str, pin: str, pin_name: str = "") -> None:
        clean_net = (net_name or "").strip()
        if not clean_net or clean_net.upper() == "NC":
            return
        nodes = nets.setdefault(clean_net, [])
        entry = {"designator": designator, "pin": str(pin), "pin_name": pin_name}
        if entry not in nodes:
            nodes.append(entry)

    for sheet_name, payload in sheet_payloads:
        if not isinstance(payload, dict):
            raise Eprj3ContentError(
                "ERR_SCHEMA_TYPE",
                f"原理图 {sheet_name} 顶层必须是 JSON 对象，实际为 {type(payload).__name__}",
            )

        raw_components = payload.get("components")
        if raw_components is None and "_jsonl_records" in payload:
            # 适配 JSONL 列表型 ["COMPONENT", {...}] 与对象型 {"type": "COMPONENT", ...}
            raw_components = []
            for rec in payload["_jsonl_records"]:
                if isinstance(rec, list) and len(rec) >= 2 and rec[0] == "COMPONENT" and isinstance(rec[1], dict):
                    raw_components.append(rec[1])
                elif isinstance(rec, dict) and rec.get("type") == "COMPONENT":
                    raw_components.append(rec)

        if not isinstance(raw_components, list):
            raise Eprj3ContentError(
                "ERR_MISSING_COMPONENTS",
                f"原理图 {sheet_name} 缺少有效的 components 列表",
            )

        for idx, item in enumerate(raw_components):
            if not isinstance(item, dict):
                raise Eprj3ContentError(
                    "ERR_COMPONENT_ENTRY",
                    f"原理图 {sheet_name} 第 {idx + 1} 个器件记录格式非法（期望对象）",
                )
            designator = str(item.get("designator") or item.get("ref") or "").strip()
            if not designator:
                raise Eprj3ContentError(
                    "ERR_MISSING_DESIGNATOR",
                    f"原理图 {sheet_name} 第 {idx + 1} 个器件缺少位号（designator）",
                )

            raw_pins = item.get("pins") or {}
            if not isinstance(raw_pins, dict):
                raise Eprj3ContentError(
                    "ERR_PIN_FORMAT",
                    f"器件 {designator} 的 pins 字段必须为字典（引脚号 -> 网络名）",
                )

            pins = {str(k): str(v).strip() for k, v in raw_pins.items()}
            raw_pin_funcs = item.get("pin_functions") or {}
            pin_functions = (
                {str(k): str(v).strip() for k, v in raw_pin_funcs.items()}
                if isinstance(raw_pin_funcs, dict)
                else {}
            )

            comp = Component(
                designator=designator,
                name=str(item.get("name") or item.get("value") or "").strip(),
                value=str(item.get("value") or item.get("name") or "").strip(),
                footprint=str(item.get("footprint") or "").strip(),
                lcsc_part=str(item.get("lcsc_part") or item.get("supplier_part") or "").strip(),
                tolerance=str(item.get("tolerance") or "").strip(),
                category=str(item.get("category") or "").strip(),
                pins=pins,
                pin_functions=pin_functions,
            )
            components.append(comp)

            for pin_num, net_name in pins.items():
                add_net_node(net_name, designator, pin_num, pin_functions.get(pin_num, ""))

        # 合并显式 nets 定义（若存在）
        explicit_nets = payload.get("nets")
        if isinstance(explicit_nets, dict):
            for net_name, members in explicit_nets.items():
                if isinstance(members, list):
                    for m in members:
                        if isinstance(m, dict):
                            add_net_node(
                                str(net_name),
                                str(m.get("designator", "")),
                                str(m.get("pin", "")),
                                str(m.get("pin_name", "")),
                            )

    return components, nets


# ---------------------------------------------------------------------------
# 核心解包入口
# ---------------------------------------------------------------------------


def parse_eprj3(file_path: str | Path) -> ParsedProject:
    """安全解包并解析嘉立创EDA专业版 `.eprj3` 工程文件。"""
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise Eprj3FileNotFoundError("ERR_FILE_NOT_FOUND", f"工程文件不存在或不是有效文件: {path}")

    if path.suffix.lower() != ".eprj3":
        raise Eprj3FormatError("ERR_INVALID_EXTENSION", f"期望 .eprj3 工程文件，实际扩展名为: '{path.suffix or '无'}'")

    raw_bytes = path.read_bytes()
    sha256_short = hashlib.sha256(raw_bytes).hexdigest()[:12]

    try:
        with zipfile.ZipFile(path, "r") as zf:
            members = zf.namelist()
            for name in members:
                _validate_zip_member(name)

            lower_map = {m.lower(): m for m in members}
            project_member = lower_map.get("project.json")
            if not project_member:
                raise Eprj3StructureError(
                    "ERR_MISSING_PROJECT_JSON",
                    f"工程结构不完整：压缩包 {path.name} 内缺少 project.json",
                )

            project_meta = _safe_json_loads(zf.read(project_member), project_member)
            if not isinstance(project_meta, dict):
                raise Eprj3ContentError("ERR_PROJECT_META", "project.json 顶层必须为 JSON 对象")

            sheet_members = sorted(
                m
                for m in members
                if (m.lower().startswith("sheet/") and m.lower().endswith((".esch", ".esch2")))
                or (m.lower().startswith("schematic/") and m.lower().endswith(".json"))
            )
            if not sheet_members:
                raise Eprj3StructureError(
                    "ERR_MISSING_SCHEMATIC",
                    f"工程结构不完整：压缩包 {path.name} 内缺少原理图文件（SHEET/*.esch）",
                )

            sheet_payloads: list[tuple[str, Any]] = []
            for sm in sheet_members:
                sheet_payloads.append((sm, _safe_json_loads(zf.read(sm), sm)))

    except zipfile.BadZipFile as exc:
        raise Eprj3FormatError(
            "ERR_NOT_A_ZIP",
            f"非法的 .eprj3 文件格式（无法作为标准 ZIP 归档打开）: {path.name} ({exc})",
        ) from exc
    except (zlib.error, EOFError, RuntimeError) as exc:
        raise Eprj3CorruptError(
            "ERR_CORRUPT_ARCHIVE",
            f"工程压缩包损坏或读取异常: {path.name} ({exc})",
        ) from exc

    components, nets = _normalize_components_and_nets(sheet_payloads)
    return ParsedProject(
        source_file=str(path),
        sha256_short=sha256_short,
        title=str(project_meta.get("title") or project_meta.get("name") or path.stem),
        eda_version=str(project_meta.get("edaVersion") or project_meta.get("eda_version") or "unknown"),
        sheet_files=sheet_members,
        components=components,
        nets=nets,
        metadata={k: v for k, v in project_meta.items() if k not in {"title", "name", "edaVersion"}},
    )


# ---------------------------------------------------------------------------
# 技能 1 支持：模拟有源滤波参数与容差边界诊断 (eda-sim-doctor)
# ---------------------------------------------------------------------------


def _classify_passive(comp: Component) -> str:
    ref = comp.designator.upper()
    if ref.startswith("R"):
        return "resistor"
    if ref.startswith("C"):
        return "capacitor"
    if ref.startswith("L"):
        return "inductor"
    return "other"


def _check_opamp_decoupling(
    opamp: Component,
    components: list[Component],
    nets: dict[str, list[dict[str, str]]],
) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    supply_nets: list[str] = []
    for pin_num, net_name in opamp.pins.items():
        func = opamp.pin_functions.get(pin_num, "").upper()
        if func in {"VCC", "VDD", "V+", "VS+"} or _SUPPLY_NET_PATTERNS.match(net_name):
            supply_nets.append(net_name)

    if not supply_nets:
        issues.append(
            {
                "severity": "ERROR",
                "code": "ERR_OPAMP_NO_POWER",
                "message": f"运放 {opamp.designator} 未检测到有效的正电源轨连接",
            }
        )
        return issues

    comp_map = {c.designator: c for c in components}
    for snet in supply_nets:
        nodes = nets.get(snet, [])
        has_decoupling = False
        for node in nodes:
            c = comp_map.get(node["designator"])
            if not c or _classify_passive(c) != "capacitor":
                continue
            other_nets = [n for n in c.pins.values() if n != snet]
            if any(_GROUND_NET_PATTERNS.match(on) for on in other_nets):
                try:
                    cap_f = parse_electrical_value(c.value, "capacitor")
                    if cap_f <= 2.2e-6:
                        has_decoupling = True
                        break
                except Eprj3ContentError:
                    pass
        if not has_decoupling:
            issues.append(
                {
                    "severity": "ERROR",
                    "code": "ERR_MISSING_DECOUPLING",
                    "message": f"运放 {opamp.designator} 电源网络 {snet} 缺少对地去耦电容（建议就近放置 100nF）",
                }
            )
    return issues


def analyze_active_filter(project: ParsedProject) -> dict[str, Any]:
    """执行有源滤波器参数解析与最坏情况容差边界计算。"""
    issues: list[dict[str, str]] = []
    opamps = [
        c
        for c in project.components
        if c.designator.upper().startswith("U")
        and (
            "opamp" in c.category.lower()
            or any(k in c.value.upper() for k in ("OPA", "LM358", "TL07", "AD8", "MCP6"))
        )
    ]
    if not opamps:
        raise Eprj3ContentError("ERR_NO_OPAMP", "未在工程中识别到运算放大器器件，无法执行有源滤波诊断")

    for op in opamps:
        issues.extend(_check_opamp_decoupling(op, project.components, project.nets))

    resistors = [c for c in project.components if _classify_passive(c) == "resistor"]
    capacitors = [c for c in project.components if _classify_passive(c) == "capacitor"]

    # 排除去耦电容（一端接电源一端接地）以定位信号通路 RC
    signal_caps: list[Component] = []
    for cap in capacitors:
        net_vals = list(cap.pins.values())
        is_decoupling = any(_SUPPLY_NET_PATTERNS.match(n) for n in net_vals) and any(
            _GROUND_NET_PATTERNS.match(n) for n in net_vals
        )
        if not is_decoupling:
            signal_caps.append(cap)

    if len(resistors) < 2 or len(signal_caps) < 2:
        raise Eprj3ContentError(
            "ERR_INSUFFICIENT_RC",
            f"二阶有源滤波拓扑至少需要 2 个信号通路电阻和 2 个信号通路电容（当前 R={len(resistors)}, C={len(signal_caps)}）",
        )

    r1, r2 = resistors[0], resistors[1]
    c1, c2 = signal_caps[0], signal_caps[1]

    r1_val = parse_electrical_value(r1.value, "resistor")
    r2_val = parse_electrical_value(r2.value, "resistor")
    c1_val = parse_electrical_value(c1.value, "capacitor")
    c2_val = parse_electrical_value(c2.value, "capacitor")

    r1_tol, r1_def = parse_tolerance(r1.tolerance, 1.0)
    r2_tol, r2_def = parse_tolerance(r2.tolerance, 1.0)
    c1_tol, c1_def = parse_tolerance(c1.tolerance, 10.0)
    c2_tol, c2_def = parse_tolerance(c2.tolerance, 10.0)

    if any([r1_def, r2_def, c1_def, c2_def]):
        issues.append(
            {
                "severity": "WARN",
                "code": "WARN_DEFAULT_TOLERANCE",
                "message": "部分阻容未显式标注 tolerance 字段，已按保守工程默认容差（电阻 ±1%，电容 ±10%）计算边界",
            }
        )

    nominal_fc = 1.0 / (2.0 * math.pi * math.sqrt(r1_val * r2_val * c1_val * c2_val))
    fc_min = 1.0 / (
        2.0
        * math.pi
        * math.sqrt(
            r1_val * (1.0 + r1_tol)
            * r2_val * (1.0 + r2_tol)
            * c1_val * (1.0 + c1_tol)
            * c2_val * (1.0 + c2_tol)
        )
    )
    fc_max = 1.0 / (
        2.0
        * math.pi
        * math.sqrt(
            r1_val * (1.0 - r1_tol)
            * r2_val * (1.0 - r2_tol)
            * c1_val * (1.0 - c1_tol)
            * c2_val * (1.0 - c2_tol)
        )
    )

    # 单位增益 Sallen-Key 品质因数 Q
    q_factor = math.sqrt(r1_val * r2_val * c1_val * c2_val) / (c2_val * (r1_val + r2_val))
    drift_pct = max(abs(fc_max - nominal_fc), abs(nominal_fc - fc_min)) / nominal_fc * 100.0

    if drift_pct > 10.0:
        issues.append(
            {
                "severity": "WARN",
                "code": "WARN_WIDE_FC_DRIFT",
                "message": f"最坏容差下截止频率漂移达 ±{drift_pct:.2f}%，建议滤波电容选用 C0G/NP0 ±5% 甚至 ±2%",
            }
        )

    # 检查 BOM 基础完整性
    for comp in project.components:
        if not comp.footprint or not comp.lcsc_part:
            issues.append(
                {
                    "severity": "ERROR",
                    "code": "ERR_INCOMPLETE_BOM",
                    "message": f"器件 {comp.designator} 缺少封装（footprint）或立创编号（lcsc_part）",
                }
            )

    has_error = any(i["severity"] == "ERROR" for i in issues)
    has_warn = any(i["severity"] == "WARN" for i in issues)
    status = "FAIL" if has_error else ("WARN" if has_warn else "PASS")

    return {
        "skill": "eda-sim-doctor",
        "project_title": project.title,
        "sha256_short": project.sha256_short,
        "topology": str(project.metadata.get("topology") or "Sallen-Key 2nd-Order Low-Pass"),
        "components_used": {
            "opamp": opamps[0].designator,
            "resistors": [
                {"designator": r1.designator, "ohm": r1_val, "tolerance_pct": round(r1_tol * 100, 2)},
                {"designator": r2.designator, "ohm": r2_val, "tolerance_pct": round(r2_tol * 100, 2)},
            ],
            "capacitors": [
                {"designator": c1.designator, "farad": c1_val, "tolerance_pct": round(c1_tol * 100, 2)},
                {"designator": c2.designator, "farad": c2_val, "tolerance_pct": round(c2_tol * 100, 2)},
            ],
        },
        "nominal_fc_hz": round(nominal_fc, 2),
        "fc_min_hz": round(fc_min, 2),
        "fc_max_hz": round(fc_max, 2),
        "tolerance_drift_pct": round(drift_pct, 2),
        "quality_factor_q": round(q_factor, 4),
        "status": status,
        "issues": issues,
    }


# ---------------------------------------------------------------------------
# 技能 2 支持：原理图到 MCU (STM32 / MSPM0) 头文件生成 (eda-mcu-bridge)
# ---------------------------------------------------------------------------

_STM32_PIN_RE = re.compile(r"^P([A-H])(\d{1,2})$", re.IGNORECASE)
_MSPM0_PIN_RE = re.compile(r"^P([AB])(\d{1,2})$", re.IGNORECASE)
_SYS_PIN_FUNCS = {"VDD", "VSS", "VDDA", "VSSA", "VBAT", "NRST", "RST", "BOOT0", "OSC_IN", "OSC_OUT", "SWDIO", "SWCLK"}


def _sanitize_c_ident(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", raw.strip().upper())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"NET_{cleaned}"
    return cleaned


def generate_mcu_header(project: ParsedProject) -> dict[str, Any]:
    """提取 MCU 引脚映射并生成 STM32 / TI MSPM0 C 头文件。"""
    mcu: Component | None = None
    family = ""
    for comp in project.components:
        val_upper = comp.value.upper()
        if "STM32" in val_upper:
            mcu = comp
            family = "STM32"
            break
        if "MSPM0" in val_upper:
            mcu = comp
            family = "MSPM0"
            break

    if mcu is None:
        raise Eprj3ContentError(
            "ERR_MCU_NOT_FOUND",
            "未在工程中识别到支持的 MCU（STM32 / MSPM0），请检查器件型号命名",
        )

    issues: list[dict[str, str]] = []
    seen_signals: dict[str, str] = {}
    pin_mappings: list[dict[str, str]] = []
    system_pins: list[dict[str, str]] = []

    def _pin_sort_key(item: tuple[str, str]) -> tuple[int, str]:
        k = item[0]
        return (0, f"{int(k):06d}") if k.isdigit() else (1, k)

    for pin_num, net_name in sorted(mcu.pins.items(), key=_pin_sort_key):
        pin_func = mcu.pin_functions.get(pin_num, "").strip()
        if not net_name or net_name.upper() == "NC":
            if pin_func.upper() in {"NRST", "RST", "BOOT0"}:
                issues.append(
                    {
                        "severity": "WARN",
                        "code": "WARN_FLOATING_SYS_PIN",
                        "message": f"MCU {mcu.designator} 系统关键引脚 {pin_num} ({pin_func}) 处于悬空状态",
                    }
                )
            continue

        # 判断是否为同一物理引脚写了多网络占位符（如 "NET_A/NET_B"）
        if "/" in net_name or "," in net_name:
            issues.append(
                {
                    "severity": "ERROR",
                    "code": "ERR_PIN_CONFLICT",
                    "message": f"MCU {mcu.designator} 引脚 {pin_num} ({pin_func}) 存在多网络冲突: '{net_name}'",
                }
            )
            continue

        if _POWER_NET_PATTERNS.match(net_name) or pin_func.upper() in _SYS_PIN_FUNCS:
            system_pins.append({"pin": pin_num, "pin_func": pin_func, "net": net_name})
            continue

        ident = _sanitize_c_ident(net_name)
        if ident in seen_signals:
            issues.append(
                {
                    "severity": "ERROR",
                    "code": "ERR_DUPLICATE_SIGNAL_NET",
                    "message": f"信号网络 {ident} 同时映射到多个 MCU 引脚: {seen_signals[ident]} 与 {pin_func or pin_num}",
                }
            )
            continue
        seen_signals[ident] = pin_func or pin_num

        if family == "STM32":
            m = _STM32_PIN_RE.match(pin_func)
            if not m:
                issues.append(
                    {
                        "severity": "WARN",
                        "code": "WARN_NON_GPIO_PIN",
                        "message": f"MCU 引脚 {pin_num} ({pin_func}) 非标准 PA..PH 格式，已跳过 GPIO 宏拆分",
                    }
                )
                continue
            port_letter, pin_index = m.group(1).upper(), m.group(2)
            pin_mappings.append(
                {
                    "signal": ident,
                    "raw_net": net_name,
                    "physical_pin": pin_num,
                    "gpio_name": f"P{port_letter}{pin_index}",
                    "port_macro": f"GPIO{port_letter}",
                    "pin_macro": f"GPIO_PIN_{pin_index}",
                }
            )
        else:
            m = _MSPM0_PIN_RE.match(pin_func)
            if not m:
                issues.append(
                    {
                        "severity": "WARN",
                        "code": "WARN_NON_GPIO_PIN",
                        "message": f"MSPM0 引脚 {pin_num} ({pin_func}) 非标准 PA/PB 格式，已跳过 GPIO 宏拆分",
                    }
                )
                continue
            port_letter, pin_index = m.group(1).upper(), m.group(2)
            pin_mappings.append(
                {
                    "signal": ident,
                    "raw_net": net_name,
                    "physical_pin": pin_num,
                    "gpio_name": f"P{port_letter}{pin_index}",
                    "port_macro": f"GPIO{port_letter}",
                    "pin_macro": f"DL_GPIO_PIN_{pin_index}",
                }
            )

    lines = [
        "/*",
        f" * Auto-generated by eda-mcu-bridge from {Path(project.source_file).name}",
        f" * Project Title : {project.title}",
        f" * Project SHA256: {project.sha256_short}",
        f" * Target MCU    : {mcu.value} ({mcu.designator}, {family})",
        " * WARNING: Do not edit manually; regenerate from .eprj3 schematic.",
        " */",
        "",
        "#ifndef BOARD_PINS_H",
        "#define BOARD_PINS_H",
        "",
        f"#define BOARD_MCU_MODEL        \"{mcu.value}\"",
        f"#define BOARD_MCU_FAMILY       \"{family}\"",
        f"#define BOARD_EPRJ3_SHA256     \"{project.sha256_short}\"",
        "",
    ]

    for pm in pin_mappings:
        lines.extend(
            [
                f"/* Pin {pm['physical_pin']} ({pm['gpio_name']}) -> Net: {pm['raw_net']} */",
                f"#define {pm['signal']}_PORT        {pm['port_macro']}",
                f"#define {pm['signal']}_PIN         {pm['pin_macro']}",
                f"#define {pm['signal']}_GPIO_NAME   \"{pm['gpio_name']}\"",
                "",
            ]
        )

    if system_pins:
        lines.append("/* System & Power Pins Reference:")
        for sp in system_pins:
            lines.append(f" *   Pin {sp['pin']:>2} ({sp['pin_func'] or 'SYS'}) -> {sp['net']}")
        lines.append(" */")
        lines.append("")

    lines.append("#endif /* BOARD_PINS_H */")
    header_content = "\n".join(lines) + "\n"

    has_error = any(i["severity"] == "ERROR" for i in issues)
    status = "FAIL" if has_error else "PASS"

    return {
        "skill": "eda-mcu-bridge",
        "project_title": project.title,
        "sha256_short": project.sha256_short,
        "mcu_designator": mcu.designator,
        "mcu_model": mcu.value,
        "mcu_family": family,
        "mapped_pin_count": len(pin_mappings),
        "pin_mappings": pin_mappings,
        "header_content": header_content,
        "status": status,
        "issues": issues,
    }


# ---------------------------------------------------------------------------
# 技能 3 支持：五维硬规则静态门禁审计 (eda-multi-model-gate)
# ---------------------------------------------------------------------------


def audit_project_gate(project: ParsedProject) -> dict[str, Any]:
    """执行五维硬性审图门禁检查，输出 GATE_OPEN_READY_FOR_CLI 或 GATE_BLOCKED。"""
    issues: list[dict[str, str]] = []
    comp_map = {c.designator: c for c in project.components}

    # G2 & G5: BOM 完整性与器件数值合理性
    for comp in project.components:
        if not comp.footprint:
            issues.append(
                {
                    "severity": "ERROR",
                    "code": "ERR_INCOMPLETE_BOM",
                    "message": f"[G2] 器件 {comp.designator} ({comp.value}) 缺少 PCB 封装（footprint）",
                }
            )
        if not re.match(r"^C\d+$", comp.lcsc_part):
            issues.append(
                {
                    "severity": "ERROR",
                    "code": "ERR_INCOMPLETE_BOM",
                    "message": f"[G2] 器件 {comp.designator} ({comp.value}) 缺少合法的立创商城编号（当前: '{comp.lcsc_part or '空'}'）",
                }
            )

        kind = _classify_passive(comp)
        if kind in {"resistor", "capacitor", "inductor"}:
            try:
                val = parse_electrical_value(comp.value, kind)
                if val == 0 and kind != "resistor":
                    issues.append(
                        {
                            "severity": "ERROR",
                            "code": "ERR_INVALID_VALUE",
                            "message": f"[G5] 器件 {comp.designator} 电容/电感标称值不能为 0",
                        }
                    )
            except Eprj3ContentError as exc:
                issues.append(
                    {
                        "severity": "ERROR",
                        "code": exc.code,
                        "message": f"[G5] 器件 {comp.designator}: {exc.message}",
                    }
                )

    # G1 & G4: 有源芯片去耦与关键引脚悬空检查
    for comp in project.components:
        if not comp.designator.upper().startswith("U"):
            continue
        supply_nets = [
            net
            for pnum, net in comp.pins.items()
            if _SUPPLY_NET_PATTERNS.match(net)
            or comp.pin_functions.get(pnum, "").upper() in {"VCC", "VDD", "VDDA"}
        ]
        if not supply_nets:
            issues.append(
                {
                    "severity": "ERROR",
                    "code": "ERR_MISSING_DECOUPLING",
                    "message": f"[G1] 有源芯片 {comp.designator} 未连接供电网络",
                }
            )
        else:
            for snet in set(supply_nets):
                nodes = project.nets.get(snet, [])
                has_cap = False
                for node in nodes:
                    c = comp_map.get(node["designator"])
                    if c and _classify_passive(c) == "capacitor":
                        if any(_GROUND_NET_PATTERNS.match(n) for n in c.pins.values()):
                            has_cap = True
                            break
                if not has_cap:
                    issues.append(
                        {
                            "severity": "ERROR",
                            "code": "ERR_MISSING_DECOUPLING",
                            "message": f"[G1] 芯片 {comp.designator} 电源网络 {snet} 缺少对地去耦电容",
                        }
                    )

        for pnum, net in comp.pins.items():
            pfunc = comp.pin_functions.get(pnum, "").upper()
            if (not net or net.upper() == "NC") and pfunc in {"NRST", "RST", "IN+", "IN-", "OUT", "BOOT0"}:
                issues.append(
                    {
                        "severity": "ERROR",
                        "code": "ERR_FLOATING_CRITICAL_PIN",
                        "message": f"[G4] 芯片 {comp.designator} 关键引脚 {pnum} ({pfunc}) 悬空未连接",
                    }
                )

    # G3: 电源与地直接短路风险（如 0R 电阻/电感/未标注器件直接跨接 VCC 与 GND）
    for comp in project.components:
        net_set = set(comp.pins.values())
        has_supply = any(_SUPPLY_NET_PATTERNS.match(n) for n in net_set)
        has_ground = any(_GROUND_NET_PATTERNS.match(n) for n in net_set)
        if has_supply and has_ground and _classify_passive(comp) == "resistor":
            try:
                r_ohm = parse_electrical_value(comp.value, "resistor")
                if r_ohm < 10.0:
                    issues.append(
                        {
                            "severity": "ERROR",
                            "code": "ERR_POWER_SHORT_RISK",
                            "message": f"[G3] 电阻 {comp.designator} ({comp.value}) 直接跨接电源与地且阻值 <10Ω，存在电源短路风险",
                        }
                    )
            except Eprj3ContentError:
                pass

    error_count = sum(1 for i in issues if i["severity"] == "ERROR")
    warn_count = sum(1 for i in issues if i["severity"] == "WARN")
    gate_status = "GATE_OPEN_READY_FOR_CLI" if error_count == 0 else "GATE_BLOCKED"

    return {
        "skill": "eda-multi-model-gate",
        "project_title": project.title,
        "sha256_short": project.sha256_short,
        "gate_status": gate_status,
        "error_count": error_count,
        "warn_count": warn_count,
        "issues": issues,
    }


# ---------------------------------------------------------------------------
# CLI 入口
# ---------------------------------------------------------------------------


def build_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="嘉立创EDA专业版（.eprj3）工程解包与 AI Agent 辅助诊断 CLI",
    )
    parser.add_argument("--input", "-i", required=True, help="输入的 .eprj3 工程文件路径")
    parser.add_argument(
        "--mode",
        "-m",
        choices=["extract", "filter", "mcu", "audit"],
        default="extract",
        help="执行模式: extract(解包网表) | filter(模拟滤波诊断) | mcu(MCU头文件生成) | audit(五维门禁审计)",
    )
    parser.add_argument("--output", "-o", help="可选：将 JSON 结果写入指定文件")
    parser.add_argument("--header-out", help="可选（mcu 模式）：将生成的 C 头文件写入指定路径")
    parser.add_argument("--pretty", action="store_true", help="格式化缩进输出 JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    # Windows 控制台强制 UTF-8 输出，避免中文路径或消息乱码
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")

    args = build_cli().parse_args(argv)
    try:
        project = parse_eprj3(args.input)
        if args.mode == "extract":
            result = project.to_dict()
        elif args.mode == "filter":
            result = analyze_active_filter(project)
        elif args.mode == "mcu":
            result = generate_mcu_header(project)
            if args.header_out:
                out_h = Path(args.header_out)
                out_h.parent.mkdir(parents=True, exist_ok=True)
                out_h.write_text(result["header_content"], encoding="utf-8")
        else:
            result = audit_project_gate(project)

        rendered = json.dumps(result, ensure_ascii=False, indent=2 if args.pretty else None)
        if args.output:
            out_path = Path(args.output)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(rendered + "\n", encoding="utf-8")
        print(rendered)
        return 0
    except Eprj3Error as exc:
        err_payload = {"status": "ERROR", "error_code": exc.code, "message": exc.message}
        print(json.dumps(err_payload, ensure_ascii=False, indent=2), file=sys.stderr)
        return 2
    except Exception as exc:  # pragma: no cover - 兜底未知异常
        err_payload = {"status": "ERROR", "error_code": "ERR_UNEXPECTED", "message": f"未预期的解析异常: {exc}"}
        print(json.dumps(err_payload, ensure_ascii=False, indent=2), file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
