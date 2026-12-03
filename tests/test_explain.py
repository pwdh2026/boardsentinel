import json
from pathlib import Path

from boardsentinel.explain import build_messages, build_payload, check_response
from boardsentinel.gate import run_gate
from boardsentinel.project import load_project

FIXTURES = Path(__file__).parent / "fixtures"


def _split_payload():
    result = run_gate(
        load_project(FIXTURES / "blink-net-split"),
        base=load_project(FIXTURES / "blink-clean"),
    )
    return build_payload("case2-net-split", result)


def test_payload_keeps_blocking_codes_and_caps_info():
    payload = _split_payload()
    assert payload["passed"] is False
    codes = {item["code"] for item in payload["blocking"]}
    assert codes == {"NET_SPLIT", "PIN_NET_MISMATCH"}
    assert payload["diff"]["nets"][0]["change"] == "NET_SPLIT"


def test_messages_contain_strict_rules_and_json():
    payload = _split_payload()
    messages = build_messages(payload)
    assert "不得新增" in messages[0]["content"]
    assert "NET_SPLIT" in messages[1]["content"]
    json.loads(messages[1]["content"].split("```json\n", 1)[1].rsplit("\n```", 1)[0])


def test_guardrail_detects_false_pass_and_missing_codes():
    payload = _split_payload()
    bad = check_response(payload, "检查通过，可以放行。")
    assert bad["suspicious_pass_claims"]
    assert bad["missing_blocking_codes"]

    good = check_response(
        payload,
        "结论：BLOCK。阻断项为 NET_SPLIT 与 PIN_NET_MISMATCH，需要人工复核。",
    )
    assert good["suspicious_pass_claims"] == []
    assert good["blocking_codes_mentioned"] is True

def test_guardrail_ignores_negated_pass_phrase():
    payload = _split_payload()
    result = check_response(payload, "结论：未通过。不能据此判定已通过，仍需修正。")
    assert result["suspicious_pass_claims"] == []
