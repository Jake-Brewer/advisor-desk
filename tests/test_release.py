"""Each firm gets a version only if it passes that firm's checks, and gets nobody else's files."""
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bundle

FIRMS = sorted(p.name for p in (ROOT / "firms").iterdir() if p.is_dir())


def gate(root: Path, firm: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(root / "gate.py"), firm], capture_output=True, text=True)


@pytest.mark.firm
@pytest.mark.parametrize("firm", FIRMS)
def test_current_version_passes(firm):
    result = gate(ROOT, firm)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.firm
def test_a_broken_rule_blocks_only_that_firm(tmp_path):
    for name in ("firms", "plugins"):
        shutil.copytree(ROOT / name, tmp_path / name)
    shutil.copy(ROOT / "gate.py", tmp_path)
    config = tmp_path / "firms" / "contoso" / "config.json"
    config.write_text(json.dumps({**json.loads(config.read_text()), "banned_phrases": []}))
    assert gate(tmp_path, "contoso").returncode == 1
    assert gate(tmp_path, "northwind").returncode == 0


@pytest.mark.parametrize("firm", FIRMS)
def test_a_release_holds_one_firm_only(firm, tmp_path):
    bundle.build(firm, tmp_path / "r.zip")
    names = zipfile.ZipFile(tmp_path / "r.zip").namelist()
    assert {n.split("/")[1] for n in names if n.startswith("firms/")} == {firm}
    assert not any("/evals/" in n for n in names)
    assert "plugins/advisor-desk/server/desk_server.py" in names


@pytest.mark.parametrize("tool,tool_input,ok", [
    ("mcp__plugin_advisor-desk_desk__get_client", {}, True),
    ("Skill", {"skill": "advisor-desk:meeting-prep"}, True),
    ("Agent", {"subagent_type": "advisor-desk:portfolio-analyst"}, True),
    ("Read", {"file_path": "firms/northwind/clients.json"}, False),
    ("Bash", {"command": "cat firms/northwind/clients.json"}, False),
    ("Agent", {"subagent_type": "general-purpose"}, False),
    ("Skill", {"skill": "someone-elses-skill"}, False),
    ("mcp__browser__navigate", {"url": "file:///etc/passwd"}, False),
])
def test_locked_session_allows_only_the_desk(tool, tool_input, ok):
    script = ROOT / "plugins" / "advisor-desk" / "hooks" / "lockdown.py"
    out = subprocess.run([sys.executable, str(script)], input=json.dumps({"tool_name": tool, "tool_input": tool_input}),
                         capture_output=True, text=True, check=True).stdout
    assert (out == "") is ok
