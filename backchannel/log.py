"""Append-only, hash-chained event log. The log is the only state a run has.

Every ticket, message, model reply and test result is one JSON line that carries
the hash of the line before it. Two things fall out of that:

* resume: a killed run replays its log and pays only for calls it never finished
* audit: editing any past line breaks every hash after it
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections import Counter
from pathlib import Path


class TamperedLog(Exception):
    pass


def _digest(prev: str, body: dict) -> str:
    return hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()


class EventLog:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.events: list[dict] = []
        self.done: dict[str, dict] = {}  # key -> finished model reply or sandbox report
        self.unclaimed: Counter = Counter()  # facts logged before a crash, not yet repeated
        self._lock = threading.Lock()  # agents work in parallel, the log does not
        self._load()
        self._file = open(self.path, "a", encoding="utf-8")

    def _load(self) -> None:
        if not self.path.exists():
            return
        raw = self.path.read_bytes()
        good, prev = 0, ""
        lines = raw.split(b"\n")
        for i, line in enumerate(lines[:-1]):  # the last piece is "" or a torn write
            event = json.loads(line)
            digest = event.pop("hash")
            if digest != _digest(prev, event):
                raise TamperedLog(f"{self.path}: event {i} does not match its hash")
            prev = event["hash"] = digest
            self._remember(event)
            self.unclaimed[self._fact(event)] += 1
            good += len(line) + 1
        if good < len(raw):  # killed mid-write: drop only the unfinished line
            with open(self.path, "r+b") as f:
                f.truncate(good)

    def _remember(self, event: dict) -> None:
        self.events.append(event)
        if "key" in event:
            self.done[event["key"]] = event

    @staticmethod
    def _fact(event: dict) -> str:
        return json.dumps({k: v for k, v in event.items() if k not in ("seq", "t", "hash")}, sort_keys=True)

    def note(self, type: str, **data) -> None:
        """Like append, but a resumed run does not log the same fact twice."""
        fact = self._fact({"type": type, **data})
        with self._lock:
            if self.unclaimed[fact] > 0:
                self.unclaimed[fact] -= 1
                return
        self.append(type, **data)

    def append(self, type: str, **data) -> dict:
        with self._lock:
            prev = self.events[-1]["hash"] if self.events else ""
            body = {"seq": len(self.events), "t": round(time.time(), 3), "type": type, **data}
            event = {**body, "hash": _digest(prev, body)}
            self._file.write(json.dumps(event) + "\n")
            self._file.flush()
            os.fsync(self._file.fileno())
            self._remember(event)
            return event

    def of(self, *types: str) -> list[dict]:
        return [e for e in self.events if e["type"] in types]
