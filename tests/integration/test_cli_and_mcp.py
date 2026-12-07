"""End-to-end integration tests for WH-347 CLI and MCP 2026-07-28 stdio server."""

from __future__ import annotations

import io
import json
from pathlib import Path

from wh347_davis_bacon_guard.cli import main as cli_main
from wh347_davis_bacon_guard.mcp_server import MCP_PROTOCOL_VERSION, serve_stdio


def _sample_payroll_dict() -> dict[str, object]:
    return {
        "payroll_number": 4,
        "week_ending": "2026-06-20",
        "project_name": "VA Medical Center",
        "contract_number": "VA-26-0099",
        "wage_determination_id": "CA20260001",
        "contractor_name": "Apex Builders",
        "contractor_ein": "12-3456789",
        "statement_of_compliance_signed": True,
        "signatory_name": "Alice Officer",
        "signatory_title": "Controller",
        "classifications": [
            {
                "classification": "Electrician",
                "prevailing_base_rate": "50.00",
                "prevailing_fringe_rate": "15.00",
                "max_apprentice_per_journeyworker": [1, 3],
            }
        ],
        "workers": [
            {
                "worker_id": "E-1",
                "worker_name": "Bob Smith",
                "classification": "Electrician",
                "role": "JOURNEYWORKER",
                "regular_hours": "40.0",
                "overtime_hours": "2.0",
                "actual_base_rate": "50.00",
                "actual_overtime_rate": "75.00",
                "bona_fide_fringe_hourly": "15.00",
                "cash_in_lieu_fringe_hourly": "0.00",
                "reported_gross_pay": "2150.00",
                "fica_tax": "164.48",
                "federal_withholding": "200.00",
                "state_withholding": "85.52",
                "reported_net_pay": "1700.00",
            }
        ],
    }


def test_integration_cli_validate_and_verify_receipt(tmp_path: Path, capsys: object) -> None:
    payroll_file = tmp_path / "wh347.json"
    payroll_file.write_text(json.dumps(_sample_payroll_dict()), encoding="utf-8")

    rc = cli_main(["validate", str(payroll_file)])
    assert rc == 0
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    report = json.loads(captured.out)
    assert report["valid"] is True
    receipt = report["receipt_sha256"]

    assert cli_main(["verify-receipt", str(payroll_file), receipt]) == 0
    assert cli_main(["check-wd", "CA20260001"]) == 0
    assert cli_main(["check-ratio", "--apprentices", "1", "--journeyworkers", "3"]) == 0


def test_integration_mcp_stdio_protocol_2026_07_28() -> None:
    payload = json.dumps(_sample_payroll_dict())
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "validate_wh347_payroll", "arguments": {"payload": payload}},
        },
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "check_apprentice_ratio",
                "arguments": {"apprentices": 1, "journeyworkers": 3},
            },
        },
    ]
    raw_in = "\n".join(json.dumps(r) for r in requests) + "\n"
    in_buf = io.BytesIO(raw_in.encode("utf-8"))
    out_buf = io.BytesIO()
    assert serve_stdio(stdin=in_buf, stdout=out_buf) == 0

    lines = [json.loads(line) for line in out_buf.getvalue().decode("utf-8").splitlines() if line]
    assert len(lines) == 5
    assert lines[0]["result"]["protocolVersion"] == MCP_PROTOCOL_VERSION
    assert lines[1]["result"] == {}
    assert len(lines[2]["result"]["tools"]) >= 4

    val_result = json.loads(lines[3]["result"]["content"][0]["text"])
    assert val_result["valid"] is True

    ratio_result = json.loads(lines[4]["result"]["content"][0]["text"])
    assert ratio_result["valid"] is True
