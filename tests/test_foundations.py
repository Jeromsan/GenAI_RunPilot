import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import httpx
from openai import APIError

from runpilot.config import ConfigurationError, Settings, load_settings
from runpilot.journal import JsonlJournal
from runpilot.level0 import generate_response


class FakeCompletions:
    def create(self, **kwargs):
        assert kwargs["model"] == "test-model"
        assert kwargs["messages"][0]["role"] == "system"
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="Commencez progressivement.")
                )
            ],
            usage=SimpleNamespace(prompt_tokens=12, completion_tokens=7),
        )


class FakeClient:
    chat = SimpleNamespace(completions=FakeCompletions())


def test_load_settings_requires_an_api_key():
    with pytest.raises(ConfigurationError, match="OPENAI_API_KEY"):
        load_settings({})


def test_empty_base_url_uses_the_official_endpoint():
    settings = load_settings({"OPENAI_API_KEY": "test-key", "OPENAI_BASE_URL": ""})
    assert settings.base_url == "https://api.openai.com/v1"


def test_invalid_base_url_is_rejected_before_an_api_call():
    with pytest.raises(ConfigurationError, match="OPENAI_BASE_URL"):
        load_settings({"OPENAI_API_KEY": "test-key", "OPENAI_BASE_URL": "not-a-url"})


def test_load_settings_rejects_non_positive_timeout():
    with pytest.raises(ConfigurationError, match="greater than zero"):
        load_settings({"OPENAI_API_KEY": "test-key", "OPENAI_TIMEOUT_SECONDS": "0"})


def test_generate_response_returns_usage_and_writes_privacy_safe_trace(tmp_path: Path):
    settings = Settings(
        api_key="test-key",
        model="test-model",
        base_url=None,
        timeout_seconds=5,
        journal_path=tmp_path / "unused.jsonl",
    )
    journal_path = tmp_path / "nested" / "runs.jsonl"

    result = generate_response(
        "Comment commencer ?",
        settings=settings,
        client=FakeClient(),
        journal=JsonlJournal(journal_path),
    )

    assert result.text == "Commencez progressivement."
    assert result.model == "test-model"
    assert result.input_tokens == 12
    assert result.output_tokens == 7
    assert result.latency_ms >= 0

    entries = [json.loads(line) for line in journal_path.read_text(encoding="utf-8").splitlines()]
    assert len(entries) == 1
    assert entries[0]["level"] == 0
    assert entries[0]["input_tokens"] == 12
    assert entries[0]["output_tokens"] == 7
    assert entries[0]["steps"] == [
        {"name": "generate_response", "status": "succeeded"}
    ]
    assert "Comment commencer ?" not in journal_path.read_text(encoding="utf-8")


def test_generate_response_rejects_empty_input_before_calling_model(tmp_path: Path):
    settings = Settings(
        api_key="test-key",
        model="test-model",
        base_url=None,
        timeout_seconds=5,
        journal_path=tmp_path / "runs.jsonl",
    )
    with pytest.raises(ValueError, match="must not be empty"):
        generate_response("  ", settings=settings, client=FakeClient())


def test_journal_rejects_invalid_level(tmp_path: Path):
    with pytest.raises(ValueError, match="between 0 and 3"):
        JsonlJournal(tmp_path / "runs.jsonl").record(
            level=4,
            event="test",
            model=None,
            input_tokens=None,
            output_tokens=None,
            latency_ms=None,
        )


def test_api_failure_is_journaled_and_reraised(tmp_path: Path):
    class FailingCompletions:
        def create(self, **kwargs):
            raise APIError(
                "provider unavailable",
                request=httpx.Request("POST", "https://example.test"),
                body=None,
            )

    settings = Settings(
        api_key="test-key",
        model="test-model",
        base_url=None,
        timeout_seconds=5,
        journal_path=tmp_path / "unused.jsonl",
    )
    journal_path = tmp_path / "runs.jsonl"

    with pytest.raises(APIError, match="provider unavailable"):
        generate_response(
            "Question",
            settings=settings,
            client=SimpleNamespace(
                chat=SimpleNamespace(completions=FailingCompletions())
            ),
            journal=JsonlJournal(journal_path),
        )

    entry = json.loads(journal_path.read_text(encoding="utf-8"))
    assert entry["status"] == "failed"
    assert entry["steps"][0]["status"] == "failed"
