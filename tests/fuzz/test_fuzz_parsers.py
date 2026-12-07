"""Fuzz tests for WH-347 JSON parser, WD/EIN validators, and MCP 4 MiB guard."""

from __future__ import annotations

import io
import random
import string

import pytest

from wh347_davis_bacon_guard.engine import (
    parse_payroll_json,
    validate_ein,
    validate_wage_determination_id,
)
from wh347_davis_bacon_guard.mcp_server import MAX_MESSAGE_BYTES, serve_stdio


def test_fuzz_arbitrary_wd_and_ein_strings() -> None:
    rng = random.Random(314)
    for _ in range(60):
        s = "".join(rng.choice(string.printable) for _ in range(rng.randint(0, 20)))
        assert isinstance(validate_wage_determination_id(s)[0], bool)
        assert isinstance(validate_ein(s)[0], bool)


def test_fuzz_malformed_payroll_json_raises_cleanly() -> None:
    with pytest.raises((KeyError, ValueError, TypeError)):
        parse_payroll_json({"payroll_number": "not-an-int"})
    with pytest.raises((KeyError, ValueError, TypeError)):
        parse_payroll_json({"payroll_number": 1, "week_ending": "bad-date"})


def test_fuzz_mcp_oversized_frame_rejected() -> None:
    oversized = b"{" + b"x" * (MAX_MESSAGE_BYTES + 16) + b"\n"
    in_buf = io.BytesIO(oversized)
    out_buf = io.BytesIO()
    serve_stdio(stdin=in_buf, stdout=out_buf)
    output = out_buf.getvalue().decode("utf-8")
    assert '"error"' in output
    assert "4 MiB" in output
