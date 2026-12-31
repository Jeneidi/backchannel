"""Model providers. Each one turns (system, prompt) into a Reply. Nothing else.

Agents get no tools. When one wants to see a file it asks in its reply, and the harness
decides what to hand over, so text hidden in a resume or a repository has nothing to call.
"""
from __future__ import annotations

import json
import os
from functools import cache
import subprocess
import tempfile
import time
from dataclasses import dataclass
from typing import Callable, Protocol
from .classify import MODELS


@dataclass
class Reply:
    text: str
    tokens_in: int = 0
    tokens_out: int = 0
    cost: float = 0.0  # US dollars at list price
    secs: float = 0.0


class Model(Protocol):
    name: str

    def __call__(self, system: str, prompt: str) -> Reply: ...


class ModelError(Exception):
    pass


@cache
def supports_schema():
    help_text = subprocess.run(["claude", "--help"], capture_output=True, text=True, timeout=15)
    return "--json-schema" in help_text.stdout


class ClaudeCLI:
    """Claude Code in print mode, as close to a bare model as a subscription login allows.

    Safe mode matters: without it your own hooks, plugins and CLAUDE.md leak into every prompt.
    """

    def __init__(self, name: str = MODELS["review"], timeout: int = 900, tries: int = 4):
        self.name, self.timeout, self.tries = name, timeout, tries

    def __call__(self, system: str, prompt: str, schema=None) -> Reply:
        cmd = ["claude", "-p", "--setting-sources", "", "--model", self.name, "--output-format", "json", "--tools", "", "--safe-mode",
               "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence", "--system-prompt", system]
        if schema is not None:
            from .models import BASE
            cmd[-1] = BASE
            prompt = system + "\n" + prompt
            if supports_schema():
                cmd.extend(["--json-schema", json.dumps(schema)])
            else:
                prompt = "Required JSON schema: " + json.dumps(schema) + "\n" + prompt
        error = ""
        for attempt in range(self.tries):
            start = time.time()
            try:
                with tempfile.TemporaryDirectory() as empty:
                    p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=self.timeout, cwd=empty)
                d = json.loads(p.stdout[p.stdout.index("{"):])
                if schema is not None and "structured_output" in d:
                    d["result"] = json.dumps(d["structured_output"])
                if d.get("is_error") or not d.get("result"):
                    raise ModelError(str(d.get("result") or d.get("subtype"))[:300])
                u, mine = d["usage"], d["modelUsage"][self.name]
                return Reply(d["result"], u["input_tokens"] + u["cache_creation_input_tokens"] + u["cache_read_input_tokens"],
                             u["output_tokens"], mine["costUSD"], time.time() - start)
            except (subprocess.TimeoutExpired, ValueError, KeyError, ModelError) as e:
                error = f"{type(e).__name__}: {str(e)[:300]}"
                time.sleep(5 * 2 ** attempt)
        raise ModelError(error)


class AnthropicAPI:
    """Direct Messages API. Needs `pip install anthropic` and ANTHROPIC_API_KEY."""

    def __init__(self, name: str, price_in: float, price_out: float, max_tokens: int = 32000):
        import anthropic  # optional dependency
        self.name, self.max_tokens = name, max_tokens
        self.price = (price_in / 1e6, price_out / 1e6)
        self.client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"], max_retries=4)

    def __call__(self, system: str, prompt: str) -> Reply:
        start = time.time()
        with self.client.messages.stream(model=self.name, max_tokens=self.max_tokens, system=system,
                                         messages=[{"role": "user", "content": prompt}]) as s:
            m = s.get_final_message()
        text = "".join(b.text for b in m.content if b.type == "text")
        i, o = m.usage.input_tokens, m.usage.output_tokens
        return Reply(text, i, o, i * self.price[0] + o * self.price[1], time.time() - start)


class Scripted:
    """A fake model for tests: a function from (system, prompt) to text."""

    name = "scripted"

    def __init__(self, fn: Callable[[str, str], str]):
        self.fn, self.calls = fn, 0

    def __call__(self, system: str, prompt: str, schema=None) -> Reply:
        self.calls += 1
        return Reply(self.fn(system, prompt), len(prompt) // 4, 10, 0.001, 0.0)
