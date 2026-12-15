"""ЛР4, агент: finish, lookup_card, ліміти й збої (AC-08.9)."""

import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.providers import MockLLM, ProviderUnavailable
from app.triage import advise, card_text, load_cards

CARDS = {c["id"]: c for c in load_cards()}
FINISH_LOW = json.dumps(
    {
        "action": "finish",
        "suggestion": {
            "category": "frontend",
            "priority": "low",
            "summary": "Колір рамки відрізняється від макета.",
        },
    },
    ensure_ascii=False,
)
LOOKUP = '{"action":"lookup_card","card_id":"C-ACCOUNT"}'
FINISH_ACCOUNT = json.dumps(
    {
        "action": "finish",
        "suggestion": {
            "category": "account",
            "priority": "high",
            "summary": "Користувач бачить чужі приватні заявки.",
        },
    },
    ensure_ascii=False,
)
TRI_03 = "Колір рамки кнопки відрізняється від макета. Кнопка та всі інші функції працюють."
TRI_13 = "Після входу користувач бачить чужі приватні заявки. Порушення розмежування доступу підтверджено."


def _advise(mock, description=TRI_03):
    return advise("Навчальна заявка", description, mock, agent=True)


def test_agent_finish_immediately():
    mock = MockLLM(FINISH_LOW)

    result = _advise(mock)

    assert result["suggestion"].category == "frontend"
    assert result["source"] == "mock"
    assert result["fallback_used"] is False
    assert result["provider_calls"] == 1
    assert result["actions"] == ["finish"]
    assert result["retrieved_card_ids"] == []
    assert len(mock.prompts) == 1


def test_agent_reads_card_then_finishes():
    mock = MockLLM(LOOKUP, FINISH_ACCOUNT)

    result = _advise(mock, TRI_13)

    text = card_text(CARDS["C-ACCOUNT"])
    assert result["suggestion"].category == "account"
    assert result["suggestion"].priority == "high"
    assert result["fallback_used"] is False
    assert result["provider_calls"] == 2
    assert result["actions"] == ["lookup_card", "finish"]
    assert result["retrieved_card_ids"] == ["C-ACCOUNT"]
    assert text not in mock.prompts[0]
    assert "C-ACCOUNT" in mock.prompts[1]
    assert text in mock.prompts[1]


@pytest.mark.parametrize(
    "responses, calls, card_ids",
    [
        ((LOOKUP, LOOKUP), 2, ["C-ACCOUNT"]),  # повторне прохання картки
        ((LOOKUP, "{"), 2, ["C-ACCOUNT"]),
        (('{"action":"delete_all"}',), 1, []),  # невідома дія
        (('{"action":"lookup_card","card_id":"C-SECRET"}',), 1, []),
        (('{"action":"lookup_card","card_id":"../.env"}',), 1, []),
        (('{"action":"lookup_card"}',), 1, []),  # без card_id
        ((FINISH_LOW.replace('"finish"', '"finish","execute":"x"', 1),), 1, []),
        (("{",), 1, []),
        (("x" * 4097,), 1, []),
        ((LOOKUP, "x" * 4097), 2, ["C-ACCOUNT"]),
    ],
)
def test_agent_invalid_output_falls_back(responses, calls, card_ids):
    mock = MockLLM(*responses)

    result = _advise(mock, TRI_13)

    assert result["source"] == "rule_based"
    assert result["fallback_used"] is True
    assert result["error_code"] == "invalid_output"
    assert result["provider_calls"] == calls
    assert result["retrieved_card_ids"] == card_ids
    assert result["suggestion"].category == "account"


@pytest.mark.parametrize(
    "responses, error_code, calls",
    [
        ((TimeoutError(),), "timeout", 1),
        ((ProviderUnavailable(),), "unavailable", 1),
        ((LOOKUP, TimeoutError()), "timeout", 2),
        ((LOOKUP, ProviderUnavailable()), "unavailable", 2),
    ],
)
def test_agent_provider_failures(responses, error_code, calls):
    result = _advise(MockLLM(*responses), TRI_13)

    assert result["error_code"] == error_code
    assert result["provider_calls"] == calls
    assert result["source"] == "rule_based"


def test_agent_never_makes_third_call():
    # Якби застосунок викликав провайдера втретє, MockLLM підняв би AssertionError.
    mock = MockLLM(LOOKUP, LOOKUP)

    _advise(mock, TRI_13)

    assert len(mock.prompts) == 2


def _client_run(db_path, mock):
    with TestClient(create_app(db_path, provider=mock, agent=True)) as client:
        issue_id = client.post(
            "/issues", json={"title": "Навчальна заявка", "description": TRI_13}
        ).json()["id"]
        client.post(
            f"/issues/{issue_id}/comments", json={"author_id": 1, "text": "Коментар"}
        )
        before = (
            client.get(f"/issues/{issue_id}").json(),
            client.get(f"/issues/{issue_id}/comments").json(),
        )
        response = client.post(f"/issues/{issue_id}/triage")
        after = (
            client.get(f"/issues/{issue_id}").json(),
            client.get(f"/issues/{issue_id}/comments").json(),
        )
    return response, before, after


def test_agent_route_returns_standard_response_and_keeps_issue(db_path):
    response, before, after = _client_run(db_path, MockLLM(LOOKUP, FINISH_ACCOUNT))

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "mock"
    assert body["fallback_used"] is False
    assert body["error_code"] is None
    assert body["needs_review"] is True
    assert body["retrieved_card_ids"] == ["C-ACCOUNT"]
    assert "actions" not in body
    assert before == after


def test_agent_route_fallback_keeps_issue(db_path):
    response, before, after = _client_run(db_path, MockLLM(LOOKUP, LOOKUP))

    assert response.status_code == 200
    assert response.json()["error_code"] == "invalid_output"
    assert before == after


def test_agent_unknown_issue_and_disabled_make_no_calls(db_path):
    mock = MockLLM()
    with TestClient(create_app(db_path, provider=mock, agent=True)) as client:
        assert client.post("/issues/99/triage").status_code == 404
    assert mock.prompts == []

    with TestClient(create_app(db_path, provider=None, agent=True)) as client:
        issue_id = client.post(
            "/issues", json={"title": "Навчальна заявка", "description": TRI_03}
        ).json()["id"]
        body = client.post(f"/issues/{issue_id}/triage").json()
    assert body["error_code"] == "disabled"
    assert body["source"] == "rule_based"
