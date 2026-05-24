from alphaforge.ai.polza_client import build_trading_payload, extract_assistant_content


def test_extract_assistant_content_prefers_message_content():
    content, debug = extract_assistant_content(
        {
            "finish_reason": "stop",
            "message": {
                "role": "assistant",
                "content": '{"action":"HOLD","quantity":0,"reason":"ok","confidence":0.5}',
            },
        }
    )
    assert "HOLD" in content
    assert debug["content_len"] > 0


def test_extract_assistant_content_reads_glm_reasoning_content():
    content, debug = extract_assistant_content(
        {
            "finish_reason": "stop",
            "message": {
                "role": "assistant",
                "content": "",
                "reasoning_content": (
                    'Thinking...\n{"action":"BUY","symbol":"SBER","quantity":10,'
                    '"reason":"momentum","confidence":0.8}'
                ),
            },
        }
    )
    assert '"action":"BUY"' in content
    assert debug["content_source"] == "reasoning_json"


def test_build_trading_payload_disables_reasoning():
    payload = build_trading_payload("z-ai/glm-4.7-flash", [{"role": "user", "content": "x"}])
    assert payload["reasoning"] == {"effort": "none", "enabled": False}
    assert payload["thinking"] == {"type": "disabled"}
    assert payload["response_format"]["type"] == "json_schema"
