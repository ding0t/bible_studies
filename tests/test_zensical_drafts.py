import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "utils"))
import zensical_drafts as zd  # noqa: E402


def test_only_pages_marked_draft_are_listed(tmp_path):
    (tmp_path / "salvation").mkdir()
    (tmp_path / "salvation" / "done.md").write_text("---\ntitle: Done\ndraft: false\n---\nText\n")
    (tmp_path / "salvation" / "wip.md").write_text("---\ntitle: Wip\ndraft: true\n---\nText\n")
    (tmp_path / "quoted.md").write_text('---\ndraft: "true"\n---\n')
    (tmp_path / "none.md").write_text("No frontmatter. draft: true\n")
    assert zd.drafts(tmp_path) == ["/quoted.md", "/salvation/wip.md"]


def test_the_marked_block_is_rewritten_and_the_rest_kept():
    config = f'[project]\nsite_name = "The Way"\n{zd.START}\ndraft_docs = """\n/old.md\n"""\n{zd.END}\n\n[project.theme]\n'
    new = zd.rewrite(config, ["/a.md", "/b/c.md"])
    assert '"""\n/a.md\n/b/c.md\n"""' in new and "/old.md" not in new
    assert new.startswith('[project]\nsite_name = "The Way"\n') and new.endswith("\n\n[project.theme]\n")
    assert zd.rewrite(new, ["/a.md", "/b/c.md"]) == new


def test_the_repo_config_lists_every_draft():
    assert zd.main(["--check"]) == 0
