#!/usr/bin/env python3
"""一键运行全部测试案例与异常安全校验，并输出结构化校验报告。"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "examples"))

from build_fixtures import build_all_fixtures  # noqa: E402
from eprj3_parser import (  # noqa: E402
    Eprj3ContentError,
    Eprj3FileNotFoundError,
    Eprj3FormatError,
    Eprj3SecurityError,
    Eprj3StructureError,
    analyze_active_filter,
    audit_project_gate,
    generate_mcu_header,
    parse_eprj3,
)


@dataclass
class CheckResult:
    """单项校验结果。"""

    case_id: str
    name: str
    passed: bool
    summary: str
    details: dict


def _run_cli(args: list[str]) -> tuple[int, str, str]:
    proc = subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts" / "eprj3_parser.py"), *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.returncode, proc.stdout, proc.stderr


def verify_case1() -> CheckResult:
    """校验 Case 1：有源滤波器参数解析与容差边界计算。"""
    eprj3_path = ROOT / "examples/case1_active_filter/active_filter.eprj3"
    expected = json.loads((ROOT / "examples/case1_active_filter/expected_output.json").read_text(encoding="utf-8"))

    project = parse_eprj3(eprj3_path)
    actual = analyze_active_filter(project)
    rc, stdout, stderr = _run_cli(["--input", str(eprj3_path), "--mode", "filter"])
    rc_alias, stdout_alias, stderr_alias = _run_cli(["--input", str(eprj3_path), "--analyze-filter"])

    assert rc == 0, f"CLI 返回非零退出码 {rc}: {stderr}"
    assert rc_alias == 0, f"CLI 别名参数返回非零退出码 {rc_alias}: {stderr_alias}"
    cli_data = json.loads(stdout)
    alias_data = json.loads(stdout_alias)

    checks = {
        "status_match": actual["status"] == expected["status"],
        "fc_nominal_match": actual["nominal_fc_hz"] == expected["nominal_fc_hz"],
        "fc_min_match": actual["fc_min_hz"] == expected["fc_min_hz"],
        "fc_max_match": actual["fc_max_hz"] == expected["fc_max_hz"],
        "q_match": actual["quality_factor_q"] == expected["quality_factor_q"],
        "cli_consistent": cli_data["nominal_fc_hz"] == actual["nominal_fc_hz"],
        "cli_alias_consistent": alias_data["nominal_fc_hz"] == actual["nominal_fc_hz"],
    }
    passed = all(checks.values())
    return CheckResult(
        case_id="case1_active_filter",
        name="二阶 Sallen-Key 有源滤波容差诊断",
        passed=passed,
        summary=(
            f"fc={actual['nominal_fc_hz']} Hz, 区间=[{actual['fc_min_hz']}, {actual['fc_max_hz']}] Hz, "
            f"漂移=±{actual['tolerance_drift_pct']}%, 状态={actual['status']}"
        ),
        details={"checks": checks, "sha256_short": actual["sha256_short"]},
    )


def verify_case2() -> CheckResult:
    """校验 Case 2：STM32 原理图网表到 C 头文件生成。"""
    eprj3_path = ROOT / "examples/case2_mcu_controller/mcu_controller.eprj3"
    expected = json.loads((ROOT / "examples/case2_mcu_controller/expected_output.json").read_text(encoding="utf-8"))

    project = parse_eprj3(eprj3_path)
    actual = generate_mcu_header(project)
    rc, stdout, stderr = _run_cli(["--input", str(eprj3_path), "--mode", "mcu"])
    rc_alias, stdout_alias, stderr_alias = _run_cli(["--input", str(eprj3_path), "--gen-mcu-header"])

    assert rc == 0, f"CLI 返回非零退出码 {rc}: {stderr}"
    assert rc_alias == 0, f"CLI 别名参数返回非零退出码 {rc_alias}: {stderr_alias}"
    cli_data = json.loads(stdout)
    alias_data = json.loads(stdout_alias)

    header_text = actual["header_content"]
    missing_macros = [m for m in expected["required_macros"] if m not in header_text]

    checks = {
        "family_match": actual["mcu_family"] == expected["mcu_family"],
        "model_match": actual["mcu_model"] == expected["mcu_model"],
        "pin_count_match": actual["mapped_pin_count"] == expected["mapped_pin_count"],
        "status_match": actual["status"] == expected["status"],
        "all_macros_present": len(missing_macros) == 0,
        "header_guard_present": "#ifndef BOARD_PINS_H" in header_text and "#endif /* BOARD_PINS_H */" in header_text,
        "cli_consistent": cli_data["mapped_pin_count"] == actual["mapped_pin_count"],
        "cli_alias_consistent": alias_data["mapped_pin_count"] == actual["mapped_pin_count"],
    }
    passed = all(checks.values())
    return CheckResult(
        case_id="case2_mcu_controller",
        name="STM32F103C8T6 引脚头文件自动生成",
        passed=passed,
        summary=f"MCU={actual['mcu_model']}, 映射引脚={actual['mapped_pin_count']} 个, 状态={actual['status']}",
        details={"checks": checks, "missing_macros": missing_macros, "sha256_short": actual["sha256_short"]},
    )


def verify_case3() -> CheckResult:
    """校验 Case 3：五维缺陷注入与门禁阻断。"""
    eprj3_path = ROOT / "examples/case3_fault_injection/fault_injection.eprj3"
    expected = json.loads((ROOT / "examples/case3_fault_injection/expected_output.json").read_text(encoding="utf-8"))

    project = parse_eprj3(eprj3_path)
    actual = audit_project_gate(project)
    rc, stdout, stderr = _run_cli(["--input", str(eprj3_path), "--mode", "audit"])
    rc_alias, stdout_alias, stderr_alias = _run_cli(["--input", str(eprj3_path), "--audit"])

    assert rc == 0, f"CLI 返回非零退出码 {rc}: {stderr}"
    assert rc_alias == 0, f"CLI 别名参数返回非零退出码 {rc_alias}: {stderr_alias}"
    cli_data = json.loads(stdout)
    alias_data = json.loads(stdout_alias)

    found_codes = {item["code"] for item in actual["issues"]}
    missing_codes = [c for c in expected["required_error_codes"] if c not in found_codes]

    checks = {
        "gate_blocked": actual["gate_status"] == expected["gate_status"],
        "min_errors_met": actual["error_count"] >= expected["min_error_count"],
        "all_fault_codes_caught": len(missing_codes) == 0,
        "cli_consistent": cli_data["gate_status"] == actual["gate_status"],
        "cli_alias_consistent": alias_data["gate_status"] == actual["gate_status"],
    }
    passed = all(checks.values())
    return CheckResult(
        case_id="case3_fault_injection",
        name="五维故障注入与静态门禁拦截",
        passed=passed,
        summary=f"门禁状态={actual['gate_status']}, 检出错误={actual['error_count']} 项",
        details={"checks": checks, "found_codes": sorted(found_codes), "missing_codes": missing_codes},
    )


def verify_real_555() -> CheckResult:
    """校验真实 555 呼吸灯板（ZIP 与文件夹 `.eprj3`/`.esch2` 格式）解析与静态门禁。"""
    eprj3_path = ROOT / "examples/real_official_555/555_breathing_light.eprj3"
    project = parse_eprj3(eprj3_path)
    audit = audit_project_gate(project)
    designators = {c.designator for c in project.components}

    folder_dir = ROOT / "555测试/555_Breath_Real"
    folder_eprj3 = folder_dir / "555_Breath_Real.eprj3"
    folder_proj_file = parse_eprj3(folder_eprj3)
    folder_proj_dir = parse_eprj3(folder_dir)
    folder_names = {c.name for c in folder_proj_file.components}

    checks = {
        "esch2_loaded": any(s.endswith(".esch2") for s in project.sheet_files),
        "has_typec": "J1" in designators,
        "has_tp4056": "U1" in designators,
        "has_ne555": "U2" in designators,
        "has_vbus_net": "VBUS_5V" in project.nets,
        "gate_open": audit["gate_status"] == "GATE_OPEN_READY_FOR_CLI",
        "folder_file_loaded": len(folder_proj_file.components) > 0 and folder_proj_file.eda_version == "4.1.128",
        "folder_dir_loaded": len(folder_proj_dir.components) == len(folder_proj_file.components),
        "folder_has_vbus_net": "VBUS_5V" in folder_proj_file.nets,
        "folder_has_ne555_tp4056": "NE555P" in folder_names and any("TP4056" in n for n in folder_names),
    }
    passed = all(checks.values())
    return CheckResult(
        case_id="real_official_555",
        name="555 Type-C 锂电池呼吸灯 (ZIP + 文件夹 .esch2)",
        passed=passed,
        summary=(
            f"ZIP 器件={len(project.components)} 个/门禁={audit['gate_status']}; "
            f"文件夹 .esch2 器件={len(folder_proj_file.components)} 个 (v{folder_proj_file.eda_version})"
        ),
        details={"checks": checks, "sha256_short": project.sha256_short, "folder_sha256_short": folder_proj_file.sha256_short},
    )


def verify_mcu_tb6612_reconcile() -> CheckResult:
    """校验真实 Protel2 网表与 MSPM0G3507 motor.h 双向防打架对账与一键修复。"""
    netlist_path = ROOT / "examples/real_mcu_tb6612/mspm0_tb6612_netlist.net"
    reconcile_script = ROOT / "scripts/mcu_pin_reconcile.py"

    buggy_header_text = """#ifndef __MOTOR_H__
#define __MOTOR_H__
/*
 * // G3507 <--> TB6612 引脚映射说明（待对账）
 */
/* ===================== 引脚宏定义区 ===================== */
#define DC_MOTOR_PWMA_PORT          GPIOA
#define DC_MOTOR_PWMA_PIN           DL_GPIO_PIN_12
#define DC_MOTOR_AIN1_PORT          GPIOA
#define DC_MOTOR_AIN1_PIN           DL_GPIO_PIN_9
#define DC_MOTOR_AIN2_PORT          GPIOA
#define DC_MOTOR_AIN2_PIN           DL_GPIO_PIN_8
#define DC_MOTOR_BIN1_PORT          GPIOB
#define DC_MOTOR_BIN1_PIN           DL_GPIO_PIN_18
#define DC_MOTOR_BIN2_PORT          GPIOA
#define DC_MOTOR_BIN2_PIN           DL_GPIO_PIN_6
#define DC_MOTOR_PWMB_PORT          GPIOA
#define DC_MOTOR_PWMB_PIN           DL_GPIO_PIN_13
/* ===================== 引脚宏定义区结束 ===================== */
void motor_init(void);
void motor_set_duty(int ch, int duty);
void motor_set_direction(int ch, int dir);
#endif
"""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_header = Path(tmpdir) / "motor.h"
        tmp_header.write_text(buggy_header_text, encoding="utf-8")

        p1 = subprocess.run(
            [sys.executable, "-B", str(reconcile_script), "--netlist", str(netlist_path), "--header", str(tmp_header), "--json-only"],
            cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
        )
        before_data = json.loads(p1.stdout)
        found_types = {c["type"] for c in before_data["conflicts"]}

        p2 = subprocess.run(
            [sys.executable, "-B", str(reconcile_script), "--netlist", str(netlist_path), "--header", str(tmp_header), "--apply-fix", "--json-only"],
            cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
        )
        after_data = json.loads(p2.stdout)
        fixed_text = tmp_header.read_text(encoding="utf-8")
        bak_exists = (Path(tmpdir) / "motor.h.bak").exists()

    # 只读校验仓库内的演示样本（motor.h 应触发冲突拦截，motor_fixed.h 应通过）
    repo_buggy = ROOT / "examples/real_mcu_tb6612/motor.h"
    repo_fixed = ROOT / "examples/real_mcu_tb6612/motor_fixed.h"
    p_repo_buggy = subprocess.run(
        [sys.executable, "-B", str(reconcile_script), "--netlist", str(netlist_path), "--header", str(repo_buggy), "--json-only"],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
    )
    repo_buggy_data = json.loads(p_repo_buggy.stdout)
    repo_buggy_types = {c["type"] for c in repo_buggy_data["conflicts"]}

    p_repo_fixed = subprocess.run(
        [sys.executable, "-B", str(reconcile_script), "--netlist", str(netlist_path), "--header", str(repo_fixed), "--json-only"],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
    )
    repo_fixed_data = json.loads(p_repo_fixed.stdout)

    checks = {
        "netlist_exists": netlist_path.exists() and netlist_path.stat().st_size > 1000,
        "before_blocked_nonzero": p1.returncode == 2 and before_data["status"] == "SYNC_BLOCKED",
        "caught_swapped": "SWAPPED" in found_types,
        "caught_mismatch": "MISMATCH" in found_types,
        "caught_missing": "MISSING" in found_types,
        "after_fixed_zero_conflicts": p2.returncode == 0 and after_data["after"]["status"] == "SYNC_PASSED" and after_data["after"]["conflict_count"] == 0,
        "backup_created": bak_exists,
        "functions_preserved": all(fn in fixed_text for fn in ("motor_init", "motor_set_duty", "motor_set_direction")),
        "repo_demo_motor_blocked": p_repo_buggy.returncode == 2 and repo_buggy_data["status"] == "SYNC_BLOCKED" and {"SWAPPED", "MISMATCH", "MISSING"} <= repo_buggy_types,
        "repo_demo_fixed_passed": p_repo_fixed.returncode == 0 and repo_fixed_data["status"] == "SYNC_PASSED" and repo_fixed_data["conflict_count"] == 0,
    }
    passed = all(checks.values())
    return CheckResult(
        case_id="real_mcu_tb6612",
        name="真实 Protel2 网表 <-> MSPM0 motor.h 对账修复",
        passed=passed,
        summary=f"修复前检出 {before_data['conflict_count']} 类冲突 ({'/'.join(sorted(found_types))}) -> 修复后 0 conflicts ({after_data['after']['status']})",
        details={"checks": checks},
    )


def verify_error_handling() -> CheckResult:
    """校验各类异常输入均能触发中文可读报错并阻断继续解析。"""
    checks: dict[str, bool] = {}

    # 1. 文件不存在 + CLI 非零退出码
    rc, _, stderr = _run_cli(["--input", str(ROOT / "examples/not_exists.eprj3")])
    checks["cli_missing_file_nonzero"] = rc == 2 and "工程文件不存在" in stderr
    try:
        parse_eprj3(ROOT / "examples/not_exists.eprj3")
        checks["exc_missing_file"] = False
    except Eprj3FileNotFoundError as exc:
        checks["exc_missing_file"] = "工程文件不存在" in exc.message

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)

        # 2. 非法 ZIP 格式
        bad_zip = tmp / "corrupt.eprj3"
        bad_zip.write_bytes(b"NOT_A_VALID_ZIP_CONTENT")
        try:
            parse_eprj3(bad_zip)
            checks["exc_bad_zip"] = False
        except Eprj3FormatError as exc:
            checks["exc_bad_zip"] = "非法的 .eprj3 文件格式" in exc.message

        # 3. Zip Slip 路径遍历防御
        slip_zip = tmp / "slip.eprj3"
        with zipfile.ZipFile(slip_zip, "w") as zf:
            zf.writestr("../escape.json", "{}")
        try:
            parse_eprj3(slip_zip)
            checks["exc_zip_slip"] = False
        except Eprj3SecurityError as exc:
            checks["exc_zip_slip"] = "路径遍历" in exc.message

        # 4. 缺少 project.json
        no_meta = tmp / "no_meta.eprj3"
        with zipfile.ZipFile(no_meta, "w") as zf:
            zf.writestr("SHEET/1.esch", '{"components": []}')
        try:
            parse_eprj3(no_meta)
            checks["exc_missing_meta"] = False
        except Eprj3StructureError as exc:
            checks["exc_missing_meta"] = "缺少 project.json" in exc.message

        # 5. 非法 JSON 内容
        bad_json = tmp / "bad_json.eprj3"
        with zipfile.ZipFile(bad_json, "w") as zf:
            zf.writestr("project.json", "{invalid_json")
            zf.writestr("SHEET/1.esch", '{"components": []}')
        try:
            parse_eprj3(bad_json)
            checks["exc_invalid_json"] = False
        except Eprj3ContentError as exc:
            checks["exc_invalid_json"] = "JSON 解析失败" in exc.message

    passed = all(checks.values())
    return CheckResult(
        case_id="error_handling_security",
        name="异常捕获、ZipSlip 防御与中文错误提示",
        passed=passed,
        summary=f"通过 {sum(checks.values())}/{len(checks)} 项异常与安全边界断言",
        details={"checks": checks},
    )


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="一键运行全部测试案例并生成结构化校验报告")
    parser.add_argument("--init-fixtures", action="store_true", help="先重新生成 3 个标准 .eprj3 测试夹具")
    parser.add_argument("--log-out", help="可选：将结构化文本与 JSON 校验报告写入指定日志文件")
    args = parser.parse_args(argv)

    if args.init_fixtures:
        build_all_fixtures()

    results = [
        verify_case1(),
        verify_case2(),
        verify_case3(),
        verify_real_555(),
        verify_mcu_tb6612_reconcile(),
        verify_error_handling(),
    ]
    all_passed = all(r.passed for r in results)

    report = {
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "python_version": sys.version.split()[0],
        "overall_status": "ALL_PASSED" if all_passed else "FAILED",
        "passed_count": sum(1 for r in results if r.passed),
        "total_count": len(results),
        "results": [asdict(r) for r in results],
    }

    lines = [
        "========================================================================",
        "嘉立创EDA AI Agent 技能套件 - 自动化校验报告",
        f"执行时间 (UTC): {report['timestamp_utc']} | Python: {report['python_version']}",
        "========================================================================",
    ]
    for r in results:
        tag = "[PASS]" if r.passed else "[FAIL]"
        lines.append(f"{tag} {r.case_id:<24} | {r.name} -> {r.summary}")
    lines.extend(
        [
            "------------------------------------------------------------------------",
            f"总计结果: {report['overall_status']} ({report['passed_count']}/{report['total_count']})",
            "========================================================================",
            "",
            json.dumps(report, ensure_ascii=False, indent=2),
        ]
    )
    output_text = "\n".join(lines)
    print(output_text)

    if args.log_out:
        log_path = Path(args.log_out)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(output_text + "\n", encoding="utf-8")

    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
