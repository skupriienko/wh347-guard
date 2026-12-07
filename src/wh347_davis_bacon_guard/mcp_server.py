"""MCP 2026-07-28 stdio JSON-RPC 2.0 server for wh347-davis-bacon-guard."""

from __future__ import annotations

import json
import sys
from decimal import Decimal, InvalidOperation
from typing import Any, BinaryIO

from wh347_davis_bacon_guard.engine import (
    ENGINE_VERSION,
    OVERTIME_MULTIPLIER,
    PAY_TOLERANCE,
    check_apprentice_ratio,
    parse_payroll_json,
    validate_payroll,
    validate_wage_determination_id,
    verify_receipt,
)
from wh347_davis_bacon_guard.license_guard import LicenseError, require_license

MCP_PROTOCOL_VERSION = "2026-07-28"
MAX_MESSAGE_BYTES = 4 * 1024 * 1024  # 4 MiB frame guard

TOOLS_SPEC: list[dict[str, Any]] = [
    {
        "name": "validate_wh347_payroll",
        "description": (
            "Validate a US DOL Form WH-347 certified payroll JSON payload and return "
            "findings plus a canonical SHA-256 audit receipt."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "payload": {"type": "string", "description": "JSON string of WH-347 submission."},
            },
            "required": ["payload"],
        },
    },
    {
        "name": "validate_wage_determination",
        "description": "Validate a DOL SAM.gov Wage Determination ID (e.g. CA20260001).",
        "inputSchema": {
            "type": "object",
            "properties": {"wd_id": {"type": "string"}},
            "required": ["wd_id"],
        },
    },
    {
        "name": "check_apprentice_ratio",
        "description": "Verify 29 CFR 5.5(a)(4) apprentice-to-journeyworker ratio.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "apprentices": {"type": "integer"},
                "journeyworkers": {"type": "integer"},
                "max_apprentices": {"type": "integer", "default": 1},
                "per_journeyworkers": {"type": "integer", "default": 3},
            },
            "required": ["apprentices", "journeyworkers"],
        },
    },
    {
        "name": "reconcile_worker_pay",
        "description": (
            "Check prevailing wage floor, 1.5x CWHSSA overtime, and gross pay arithmetic."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "regular_hours": {"type": "string"},
                "overtime_hours": {"type": "string"},
                "actual_base_rate": {"type": "string"},
                "actual_overtime_rate": {"type": "string"},
                "prevailing_base_rate": {"type": "string"},
                "prevailing_fringe_rate": {"type": "string"},
                "fringe_paid_hourly": {"type": "string"},
                "reported_gross_pay": {"type": "string"},
            },
            "required": [
                "regular_hours",
                "overtime_hours",
                "actual_base_rate",
                "actual_overtime_rate",
                "prevailing_base_rate",
                "prevailing_fringe_rate",
                "fringe_paid_hourly",
                "reported_gross_pay",
            ],
        },
    },
    {
        "name": "verify_audit_receipt",
        "description": "Verify a canonical SHA-256 audit receipt against a WH-347 payroll.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "payload": {"type": "string"},
                "expected_sha256": {"type": "string"},
            },
            "required": ["payload", "expected_sha256"],
        },
    },
]


def _dec(raw: Any, name: str) -> Decimal:
    try:
        return Decimal(str(raw))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid decimal for {name}: {raw!r}") from exc


def _call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "validate_wh347_payroll":
        data = json.loads(str(arguments["payload"]))
        if not isinstance(data, dict):
            raise ValueError("Payroll payload must be a JSON object.")
        sub = parse_payroll_json(data)
        return validate_payroll(sub).to_dict()

    if name == "validate_wage_determination":
        ok, reason = validate_wage_determination_id(str(arguments["wd_id"]))
        return {"valid": ok, "reason": reason}

    if name == "check_apprentice_ratio":
        app = int(arguments["apprentices"])
        jw = int(arguments["journeyworkers"])
        max_app = int(arguments.get("max_apprentices", 1))
        per_jw = int(arguments.get("per_journeyworkers", 3))
        ok, reason = check_apprentice_ratio(app, jw, (max_app, per_jw))
        return {"valid": ok, "reason": reason}

    if name == "reconcile_worker_pay":
        reg_h = _dec(arguments["regular_hours"], "regular_hours")
        ot_h = _dec(arguments["overtime_hours"], "overtime_hours")
        base = _dec(arguments["actual_base_rate"], "actual_base_rate")
        ot_rate = _dec(arguments["actual_overtime_rate"], "actual_overtime_rate")
        prev_base = _dec(arguments["prevailing_base_rate"], "prevailing_base_rate")
        prev_fringe = _dec(arguments["prevailing_fringe_rate"], "prevailing_fringe_rate")
        fringe = _dec(arguments["fringe_paid_hourly"], "fringe_paid_hourly")
        gross = _dec(arguments["reported_gross_pay"], "reported_gross_pay")

        floor_ok = (base + fringe) >= (prev_base + prev_fringe)
        min_ot = (prev_base * OVERTIME_MULTIPLIER).quantize(Decimal("0.01"))
        ot_ok = ot_h == Decimal("0") or ot_rate >= min_ot
        expected_gross = (reg_h * base + ot_h * ot_rate).quantize(Decimal("0.01"))
        gross_ok = abs(gross - expected_gross) <= PAY_TOLERANCE
        return {
            "valid": floor_ok and ot_ok and gross_ok,
            "prevailing_floor_ok": floor_ok,
            "overtime_rate_ok": ot_ok,
            "gross_pay_ok": gross_ok,
            "expected_gross_pay": f"{expected_gross:.2f}",
        }

    if name == "verify_audit_receipt":
        data = json.loads(str(arguments["payload"]))
        if not isinstance(data, dict):
            raise ValueError("Payroll payload must be a JSON object.")
        sub = parse_payroll_json(data)
        report = validate_payroll(sub)
        verified = verify_receipt(sub, str(arguments["expected_sha256"]))
        return {
            "verified": verified,
            "computed_sha256": report.receipt_sha256,
            "valid": report.valid,
        }

    raise KeyError(f"Unknown tool: {name}")


def handle_jsonrpc_request(request: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 request and return a response dict (or None for notify)."""
    req_id = request.get("id")
    method = request.get("method")
    params = request.get("params") or {}

    if not isinstance(method, str):
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32600, "message": "Invalid Request: missing method."},
        }

    if method == "notifications/initialized":
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {
                    "name": "wh347-davis-bacon-guard-mcp",
                    "version": ENGINE_VERSION,
                },
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_SPEC}}

    if method == "tools/call":
        try:
            require_license()
        except LicenseError as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32002, "message": str(exc)},
            }
        tool_name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(tool_name, str) or not isinstance(arguments, dict):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid tools/call parameters."},
            }
        try:
            result = _call_tool(tool_name, arguments)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(result)}],
                    "isError": False,
                },
            }
        except KeyError as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": str(exc)},
            }
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}],
                    "isError": True,
                },
            }

    if req_id is None:
        return None
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def _read_framed_message(stream: BinaryIO) -> bytes | None:
    """Read either a Content-Length framed or newline-delimited message with 4 MiB guard."""
    first_line = stream.readline(MAX_MESSAGE_BYTES + 1)
    if not first_line:
        return None
    if len(first_line) > MAX_MESSAGE_BYTES:
        raise ValueError("Payload exceeds 4 MiB maximum message size.")

    stripped = first_line.strip()
    if not stripped:
        return b""

    if stripped.lower().startswith(b"content-length:"):
        _, _, len_val = stripped.partition(b":")
        content_length = int(len_val.strip())
        if content_length < 0 or content_length > MAX_MESSAGE_BYTES:
            raise ValueError(f"Content-Length {content_length} exceeds 4 MiB guard.")
        while True:
            hdr = stream.readline(MAX_MESSAGE_BYTES + 1)
            if not hdr or hdr in {b"\r\n", b"\n"}:
                break
        body = stream.read(content_length)
        if len(body) != content_length:
            raise ValueError("Truncated Content-Length body.")
        return body

    return stripped


def serve_stdio(
    stdin: BinaryIO | None = None,
    stdout: BinaryIO | None = None,
) -> int:
    """Run the MCP 2026-07-28 stdio JSON-RPC 2.0 loop."""
    in_stream = stdin or sys.stdin.buffer
    out_stream = stdout or sys.stdout.buffer

    while True:
        try:
            raw = _read_framed_message(in_stream)
        except ValueError as exc:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": str(exc)},
            }
            out_stream.write((json.dumps(err_resp) + "\n").encode("utf-8"))
            out_stream.flush()
            continue

        if raw is None:
            break
        if not raw:
            continue

        try:
            req = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            out_stream.write((json.dumps(err_resp) + "\n").encode("utf-8"))
            out_stream.flush()
            continue

        if not isinstance(req, dict):
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Invalid Request: expected JSON object."},
            }
            out_stream.write((json.dumps(err_resp) + "\n").encode("utf-8"))
            out_stream.flush()
            continue

        resp = handle_jsonrpc_request(req)
        if resp is not None:
            out_stream.write((json.dumps(resp) + "\n").encode("utf-8"))
            out_stream.flush()

    return 0


def main() -> int:
    """MCP server CLI entrypoint."""
    return serve_stdio()


if __name__ == "__main__":
    raise SystemExit(main())
