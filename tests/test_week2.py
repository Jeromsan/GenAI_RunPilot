from datetime import date
from types import SimpleNamespace

import pytest

from runpilot.costs import estimate_usd
from runpilot.config import Settings
from runpilot.journal import JsonlJournal
from runpilot.rag.corpus import _split, load_chunks
from runpilot.rag.index import SearchHit, build_index, search
from runpilot.tools import calculate_pace, create_calendar_ics, get_weather


def test_corpus_chunks_keep_source_metadata():
    chunks = load_chunks()
    assert len(chunks) >= 10
    assert len({chunk.document_id for chunk in chunks}) == 10
    assert len({chunk.id for chunk in chunks}) == len(chunks)
    assert all(chunk.text and chunk.url.startswith("https://") for chunk in chunks)
    assert all(len(chunk.text) <= 600 for chunk in chunks)


def test_split_rejects_invalid_overlap():
    with pytest.raises(ValueError):
        _split("abc", size=10, overlap=10)


def test_chroma_index_build_and_search_with_fake_embeddings(tmp_path):
    class FakeEmbeddings:
        def create(self, *, model, input):
            def vector(text):
                lowered = text.lower()
                return [float(lowered.count("course") + 1),
                        float(lowered.count("activité") + 1),
                        float(lowered.count("repos") + 1)]

            return SimpleNamespace(data=[SimpleNamespace(index=i, embedding=vector(text))
                                         for i, text in enumerate(input)])

    client = SimpleNamespace(embeddings=FakeEmbeddings())
    index_dir = tmp_path / "index"
    count = build_index(client, index_dir=index_dir, model="fake")
    assert count >= 10
    assert build_index(client, index_dir=index_dir, model="fake") == count
    hits = search("course et repos", client, index_dir=index_dir, model="fake")
    assert len(hits) == 5
    assert all(hit.chunk.url.startswith("https://") for hit in hits)
    assert all(-1 <= hit.similarity <= 1 for hit in hits)


def test_rag_only_returns_cited_sources_and_abstains_without_relevant_hits(tmp_path, monkeypatch):
    from runpilot import level1

    chunk = load_chunks()[0]
    monkeypatch.setattr(level1, "search", lambda *args, **kwargs: [SearchHit(chunk, 0.9)])
    completion = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="Conseil étayé [S1]."))],
        usage=SimpleNamespace(prompt_tokens=30, completion_tokens=8),
    )
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kwargs: completion)))
    settings = Settings("test", "test-model", None, 5, tmp_path / "runs.jsonl")
    result = level1.answer("Question", settings=settings, client=client,
                           journal=JsonlJournal(settings.journal_path))
    assert not result.abstained
    assert [source["id"] for source in result.sources] == [chunk.document_id]

    monkeypatch.setattr(level1, "search", lambda *args, **kwargs: [SearchHit(chunk, 0.1)])
    result = level1.answer("Autre question", settings=settings, client=client,
                           journal=JsonlJournal(settings.journal_path))
    assert result.abstained
    assert result.sources == []


@pytest.mark.parametrize("distance,duration,expected", [(5, 1800, "6:00"), (10, 3300, "5:30"), (5, 1620, "5:24")])
def test_calculate_pace(distance, duration, expected):
    assert calculate_pace(distance, duration)["pace_min_per_km"] == expected


@pytest.mark.parametrize("distance,duration", [(0, 60), (5, -1), (True, 20), (float("nan"), 20)])
def test_calculate_pace_rejects_invalid_values(distance, duration):
    with pytest.raises(ValueError):
        calculate_pace(distance, duration)


def test_weather_validates_range_and_parses_daily_response():
    class FakeSession:
        def get(self, url, params, timeout):
            assert params["start_date"] == "2026-11-25"
            assert timeout == 10
            return SimpleNamespace(
                raise_for_status=lambda: None,
                json=lambda: {"timezone": "Europe/Paris", "daily": {
                    "time": ["2026-11-25"], "temperature_2m_min": [4],
                    "temperature_2m_max": [12], "precipitation_probability_max": [30],
                    "weather_code": [3],
                }},
            )

    result = get_weather(48.8566, 2.3522, "2026-11-25", session=FakeSession(),
                         today=date(2026, 11, 23))
    assert result["temperature_max_c"] == 12
    assert result["source"] == "Open-Meteo"
    with pytest.raises(ValueError):
        get_weather(91, 0, "2026-11-25", session=FakeSession(), today=date(2026, 11, 23))
    with pytest.raises(ValueError):
        get_weather(48, 2, "2026-12-20", session=FakeSession(), today=date(2026, 11, 23))


def test_calendar_requires_confirmation_and_escapes_text():
    sessions = [{"title": "Course, facile", "start": "2026-11-25T08:00:00+01:00",
                 "end": "2026-11-25T08:30:00+01:00", "description": "Échauffement; repos"}]
    with pytest.raises(PermissionError):
        create_calendar_ics(sessions)
    payload = create_calendar_ics(sessions, confirmed=True)
    assert "DTSTART:20261125T070000Z" in payload
    assert "SUMMARY:Course\\, facile" in payload
    assert "DESCRIPTION:Échauffement\\; repos" in payload
    assert payload.endswith("END:VCALENDAR\r\n")


def test_cost_is_only_estimated_when_tariffs_are_given(monkeypatch):
    monkeypatch.delenv("RUNPILOT_INPUT_USD_PER_1M", raising=False)
    monkeypatch.delenv("RUNPILOT_OUTPUT_USD_PER_1M", raising=False)
    assert estimate_usd(100, 100) is None
    monkeypatch.setenv("RUNPILOT_INPUT_USD_PER_1M", "1")
    monkeypatch.setenv("RUNPILOT_OUTPUT_USD_PER_1M", "2")
    assert estimate_usd(100, 100) == pytest.approx(0.0003)
