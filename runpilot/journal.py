"""Append-only JSONL execution journal shared by RunPilot levels."""

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4


@dataclass(frozen=True)
class JournalEntry:
    run_id: str
    timestamp: str
    level: int
    event: str
    model: str | None
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: float | None
    status: str
    steps: list[dict[str, Any]] = field(default_factory=list)
    tools: list[dict[str, Any]] = field(default_factory=list)


class JsonlJournal:
    """Persist execution metadata as one JSON object per line."""

    def __init__(self, path: Path):
        self.path = path

    def record(
        self,
        *,
        level: int,
        event: str,
        model: str | None,
        input_tokens: int | None,
        output_tokens: int | None,
        latency_ms: float | None,
        status: str = "succeeded",
        steps: list[dict[str, Any]] | None = None,
        tools: list[dict[str, Any]] | None = None,
    ) -> JournalEntry:
        if level not in range(4):
            raise ValueError("level must be between 0 and 3.")
        entry = JournalEntry(
            run_id=str(uuid4()),
            timestamp=datetime.now(timezone.utc).isoformat(),
            level=level,
            event=event,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=latency_ms,
            status=status,
            steps=steps or [],
            tools=tools or [],
        )
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8", newline="\n") as journal_file:
            journal_file.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")
        return entry
