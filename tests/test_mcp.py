import json
import os
import subprocess
import sys
from pathlib import Path

from boardsentinel.mcp import handle

FIXTURES = Path(__file__).parent / "fixtures"


def test_initialize_and_tools_list():
    init = handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init["result"]["serverInfo"]["name"] == "boardsentinel"
    tools = handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert all(
        tool["annotations"]["readOnlyHint"] is True
        for tool in tools["result"]["tools"]
    )
    names = {tool["name"] for tool in tools["result"]["tools"]}
    assert names == {
        "boardsentinel_check",
        "boardsentinel_cam",
        "boardsentinel_diff",
        "boardsentinel_gate",
    }


def test_tool_call_check_and_gate():
    check = handle(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "boardsentinel_check",
                "arguments": {"project": str(FIXTURES / "blink-clean")},
            },
        }
    )
    payload = json.loads(check["result"]["content"][0]["text"])
    assert payload["summary"]["solid"] == 0

    gate = handle(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "boardsentinel_gate",
                "arguments": {
                    "project": str(FIXTURES / "blink-net-split"),
                    "base": str(FIXTURES / "blink-clean"),
                },
            },
        }
    )
    payload = json.loads(gate["result"]["content"][0]["text"])
    assert payload["passed"] is False

    cam = handle(
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "boardsentinel_cam",
                "arguments": {
                    "project": str(FIXTURES / "blink-clean"),
                    "artifacts": str(FIXTURES / "blink-exports"),
                },
            },
        }
    )
    cam_payload = json.loads(cam["result"]["content"][0]["text"])
    assert cam_payload["summary"]["solid"] == 0


def test_stdio_server_roundtrip():
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run(
        [sys.executable, "-m", "boardsentinel", "mcp"],
        input="\n".join(
            [
                json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
                json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
            ]
        )
        + "\n",
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    responses = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    assert responses[0]["result"]["protocolVersion"]
    assert len(responses[1]["result"]["tools"]) == 4