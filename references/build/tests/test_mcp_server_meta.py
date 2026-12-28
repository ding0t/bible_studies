"""The server's own identity: name, version, and that every tool is a thin wrapper.

The version test is a regression test. FastMCP does not accept a version argument, so the version
was unset and serverInfo reported the `mcp` SDK's version instead -- a client asking what version
of bible-references it was talking to got "1.28.1", a number that moves when the SDK is upgraded
and never moves when a tool is added or changed.
"""
import asyncio
import json
import re
import tomllib
from pathlib import Path

import pytest
from mcp.server.fastmcp.exceptions import ToolError

import lookup
import mcp_server

BUILD_DIR = Path(__file__).resolve().parent.parent


def _pyproject_version() -> str:
    with open(BUILD_DIR / "pyproject.toml", "rb") as f:
        return tomllib.load(f)["project"]["version"]


def _server_info():
    return mcp_server.mcp._mcp_server.create_initialization_options()


def test_server_reports_its_own_version_not_the_sdks():
    info = _server_info()
    assert info.server_version == _pyproject_version()


def test_reported_version_is_not_the_mcp_package_version():
    """The exact failure this guards: serverInfo answering with the SDK's version."""
    from importlib.metadata import version
    assert _server_info().server_version != version("mcp")


def test_server_name_is_stable():
    """Clients key their config on this; renaming it breaks every configured host."""
    assert _server_info().server_name == "bible-references"


def test_instructions_name_the_entry_point_and_the_silent_failures():
    text = mcp_server.mcp.instructions
    assert "passage_brief" in text
    assert "study-notes.db" in text
    assert "never" in text.lower() and "memory" in text.lower()


TOOLS = {t.name: t for t in mcp_server.mcp._tool_manager.list_tools()}


def _call(tool, **args) -> str:
    return asyncio.run(mcp_server.mcp.call_tool(tool, args))[0].text


@pytest.mark.parametrize("name", lookup.REGISTRY)
def test_every_lookup_is_a_tool_with_the_librarys_own_parameters(name):
    spec = lookup.REGISTRY[name]
    ours = {k: p.default for k, p in lookup._parameters(TOOLS[name].fn).items()}
    assert ours == {k: p.default for k, p in lookup._parameters(spec.fn, tuple(spec.hidden)).items()}


def test_the_readme_lists_the_tools_there_are():
    readme = (BUILD_DIR.parent / "README.md").read_text(encoding="utf-8")
    listed = readme.split("<!-- mcp-tools:start -->")[1].split("<!-- mcp-tools:end -->")[0]
    assert set(re.findall(r"^\| `(\w+)`", listed, re.M)) == set(TOOLS)


def test_a_batchs_inner_arguments_are_described_where_it_is_called():
    assert "bible_verse: book, chapter, verse, [translation]" in TOOLS["research_batch_run"].description


def test_a_tool_reads_a_request_as_the_library_does_and_answers_compactly():
    answer = _call("bible_passage", reference="Romans 8:28-30", work_id="WEB")
    assert len(json.loads(answer)["verses"]) == 3
    assert "\n" not in answer


def test_an_argument_no_tool_has_is_an_error_and_not_ignored():
    """FastMCP drops an argument it does not know, so a misspelt filter was silently no filter."""
    with pytest.raises(ToolError, match="does not take 'boook'. It takes: strongs"):
        _call("bible_concordance", strongs="G932", boook="Matt")


def test_no_answer_is_too_long_to_show_and_a_cut_one_says_so():
    whole = json.loads(_call("bible_word", strongs="H7725"))
    assert whole["shortened"].startswith("first ")
    batch = _call("research_batch_run", requests=[
        {"id": "long", "tool": "bible_word", "args": {"strongs": "H7725"}},
        {"id": "short", "tool": "bible_verse", "args": {"reference": "John 6:34"}}])
    out = json.loads(batch)
    assert len(batch) < 49_000
    assert out["summary"]["shortened"] == ["long"] and out["results"]["short"]["result"]["text"]
