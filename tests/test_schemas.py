import json
import os
import sys

import pytest

from backchannel import schemas
from backchannel.catalog import load, roles
from backchannel.cli import main
from backchannel.llm import Scripted, supports_schema
from backchannel.match import job, job_text
from backchannel.models import BASE, provider
from backchannel.workflow import request

CAT = roles()


@pytest.mark.parametrize(
    "bad,why",
    [
        ("{}", "missing key 'post'"),
        ('{"": {}}', "missing key 'post'"),
        ('{"<exact post ID not provided>":{}}', "missing key 'post'"),
        ('""', "expected object"),
        ("", "Expecting value"),
        ('{"security":100}', "missing key 'post'"),
        ('{"post":{"security":100}}', "missing key 'ai-programs'"),
        ('{"post":{}} extra', "Extra data"),
        ("```json\n{}\n```", "Expecting value"),
    ],
)
def test_bad_answer(tmp_path, bad, why):
    model = Scripted(lambda *_: bad)
    with pytest.raises(ValueError, match=why):
        job("Engineer", CAT, lambda p, s: request(p, tmp_path, model, s))
    assert model.calls == 3
    assert not list(tmp_path.iterdir())


def test_codex_on_path(tmp_path, monkeypatch):
    binary = tmp_path / "codex"
    record = tmp_path / "calls"
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("CALLS", str(record))
    binary.write_text(
        f"#!{sys.executable}\n"
        + r"""
import os, sys, json
from pathlib import Path
args = sys.argv[1:]
p = sys.stdin.read()
assert args[0] == "exec"
assert {"features.hooks=false","features.plugins=false","features.shell_tool=false",
        "--ephemeral","--ignore-user-config","read-only",'web_search="disabled"'} <= set(args)
for name in ("unified_exec multi_agent multi_agent_v2 apps code_mode code_mode_only image_generation "
             "view_image browser_use computer_use tool_suggest goals sleep_tool").split():
    i = args.index(f"features.{name}=false")
    assert args[i-1] == "-c"
assert not any("login" in a for a in args)
base = next(a.split("=",1)[1] for a in args if a.startswith("model_instructions_file="))
schema = json.loads(Path(args[args.index("--output-schema")+1]).read_text())
calls = Path(os.environ["CALLS"])
first = not calls.exists()
with calls.open("a") as f:
    print(json.dumps([Path(json.loads(base)).read_text(),schema,p]),file=f)
shape = schema["properties"]["post"]["properties"]
full = "level" in shape
shares = dict.fromkeys(shape["shares"]["properties"] if full else shape,0)
shares["data-science"] = 100
data = dict(shares=shares, level="student",duties=[],required=[],preferred=[],tools=[],gates=[]) if full else shares
answer = {} if first else {"post":data}
print(json.dumps(dict(type="turn.started")))
print(json.dumps(dict(type="item.completed",item=dict(type="agent_message",text=json.dumps(answer)))))
print(json.dumps(dict(type="turn.completed",usage=dict(input_tokens=100,output_tokens=20))))
"""
    )
    binary.chmod(0o700)
    source = tmp_path / "input"
    source.write_text("Intern\nTest an effect.\n## Application log\nprivate note")
    dest = tmp_path / "output"
    args = ["job", str(source), "--out", str(dest)]
    assert main(args) == 0
    calls = list(map(json.loads, record.read_text().splitlines()))
    assert len(calls) == 3
    assert all(base == BASE and "private note" not in p for base, _, p in calls)
    assert "Retry post shares" in calls[1][2]
    assert calls[0][1] == calls[1][1] == schemas.obj(post=schemas.shares(CAT))
    assert calls[2][1] == schemas.obj(post=schemas.full_post(CAT))
    assert load(dest)["role"] == "data-science"


def test_global_rules_are_hidden(tmp_path, monkeypatch):
    from backchannel import models

    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    monkeypatch.setattr(models.sys, "platform", "darwin")
    monkeypatch.setattr(models.shutil, "which", lambda _: "/usr/bin/sandbox-exec")
    assert models.quiet() == []
    (tmp_path / "AGENTS.md").write_text("personal rules")
    cmd = models.quiet()
    assert cmd[0] == "sandbox-exec" and f'(literal "{tmp_path}/AGENTS.md")' in cmd[2]
    monkeypatch.setattr(models.sys, "platform", "linux")
    assert models.quiet() == []


def test_section_boundaries():
    assert (
        job_text("""Student analyst
About us
We sell neural networks.
Responsibilities
Measure response rates.
Pay
Salary data
Benefits
Free classes
Preferred qualifications
Statistics
Legal
Non-discrimination notice
Footer
A second job
# Application Log
Status: pending""")
        == "Student analyst\nResponsibilities\nMeasure response rates.\nPreferred qualifications\nStatistics"
    )


@pytest.mark.parametrize("supported", [True, False])
def test_claude_schema(tmp_path, monkeypatch, supported):
    from backchannel.classify import MODELS
    from subprocess import CompletedProcess

    model = provider(MODELS["alternative"])
    calls = []

    def fake(cmd, **kw):
        if "--help" in cmd:
            return CompletedProcess(cmd, 0, "--json-schema" if supported else "")
        calls.append(cmd)
        assert ("--json-schema" in cmd) == supported
        assert BASE in cmd
        data = dict(
            usage=dict(
                input_tokens=1,
                output_tokens=2,
                cache_read_input_tokens=0,
                cache_creation_input_tokens=0,
            ),
            modelUsage={model.name: dict(costUSD=0)},
        )
        if supported:
            data["structured_output"] = {"x": "ok"}
        else:
            assert "Required JSON schema" in kw["input"]
            data["result"] = "{}" if len(calls) == 1 else '{"x":"ok"}'
        return CompletedProcess(cmd, 0, json.dumps(data))

    supports_schema.cache_clear()
    monkeypatch.setattr("subprocess.run", fake)
    assert request("test", tmp_path, model, schemas.obj(x=schemas.TEXT), retries=1) == {
        "x": "ok"
    }
    assert len(calls) == (1 if supported else 2)
    supports_schema.cache_clear()


def test_strict_shapes():
    def check(schema):
        if schema["type"] == "object":
            assert schema["additionalProperties"] is False
            assert set(schema["required"]) == set(schema["properties"])
            for prop in schema["properties"].values():
                check(prop)
        if schema["type"] == "array":
            check(schema["items"])

    for shape in (
        schemas.full_post(CAT),
        schemas.page(CAT),
        schemas.EVIDENCE,
        schemas.ADVICE,
        schemas.ORDER,
        schemas.ALTERNATIVES,
    ):
        check(shape)
    with pytest.raises(ValueError, match="unexpected keys"):
        schemas.validate({"x": "ok", "y": False}, schemas.obj(x=schemas.TEXT))
    with pytest.raises(ValueError, match="grade"):
        schemas.validate(
            [dict(title="x", section="skills", need=0, grade=True, quote="x")],
            schemas.EVIDENCE,
        )
