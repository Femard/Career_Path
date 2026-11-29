import asyncio
import pytest

from app.services import ai_service


def test_parse_json_response_accepts_plain_json():
    assert ai_service._parse_json_response('{"a": 1}') == {"a": 1}


def test_parse_json_response_strips_markdown_fence():
    raw = '```json\n{"a": 1}\n```'
    assert ai_service._parse_json_response(raw) == {"a": 1}


def test_parse_json_response_ignores_preamble_before_first_brace():
    raw = 'Voici la réponse :\n{"a": 1}'
    assert ai_service._parse_json_response(raw) == {"a": 1}


def test_parse_json_response_raises_value_error_on_invalid_json():
    with pytest.raises(ValueError):
        ai_service._parse_json_response("pas du json")


def test_call_ai_json_retries_once_after_invalid_response(fake_ai):
    calls = fake_ai("oops", '{"ok": true}')

    result = asyncio.run(ai_service._call_ai_json("p", task="t"))

    assert result == {"ok": True}
    assert len(calls) == 2
    assert "IMPORTANT" in calls[1]["prompt"]


def test_call_ai_json_raises_value_error_after_two_invalid_responses(fake_ai):
    calls = fake_ai("oops", "encore")

    with pytest.raises(ValueError):
        asyncio.run(ai_service._call_ai_json("p", task="t"))

    assert len(calls) == 2
