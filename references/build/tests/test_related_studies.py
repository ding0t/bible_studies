"""Related studies: suggested only over a passage both treat, and written into a study without touching its own words."""
import pytest
import related_studies as rs

OWN = "# A\n\nWords.\n\n## References\n\n### On this site\n\n- [C](c.md) — reason.\n\n### Sources\n\n- A book.\n"
LINK = [("salvation/b.md", "B", "it also treats Isaiah 53:5.")]


class Same:
    """Finds every study alike, so that only the passages can tell them apart."""
    available = True

    def learn(self, texts):
        self.cache = {t: [1.0, 0.0] for t in texts}


def study(path, passages, body="", main=""):
    return rs.Study(path, {"title": path, "bible_references": passages, "primary_passage": main}, body, {("Isa", 53): 12})


def pairs(*found, decided=()):
    others = [study(f"sin/{n}.md", [f"Genesis {n}:1"]) for n in range(1, 9)]
    return rs.suggest({s.path: s for s in (*found, *others)}, Same(), dict.fromkeys(decided))


def test_studies_on_one_passage_are_suggested_and_others_never():
    a, b, c = study("jesus/a.md", ["Isaiah 53:4-6"]), study("sin/b.md", ["Isaiah 53:5"]), study("sin/c.md", ["John 3:16"])
    (found,) = pairs(a, b, c)
    assert (found["kind"], found["passages"]) == ("new", ["Isaiah 53:5"])
    assert [p["line"] for p in found["pages"]] == ["it also treats Isaiah 53:5."] * 2


def test_a_pair_linked_one_way_needs_only_the_link_back():
    a, b = study("jesus/a.md", ["Isaiah 53:5"], "[B](../sin/b.md#part)"), study("sin/b.md", ["Isaiah 53:5"])
    (found,) = pairs(a, b)
    assert found["kind"] == "back" and [bool(p["line"]) for p in found["pages"]] == [False, True]
    assert not pairs(a, study("sin/b.md", ["Isaiah 53:5"], "[A](../jesus/a.md)"))


@pytest.mark.parametrize("text", [OWN, "# A\n\nWords.\n\n## References\n\n- A book.\n", "# A\n\nWords.\n",
                                  "# A\n\n## On this site\n\n- [C](c.md) — reason.\n"])
def test_links_go_in_once_and_come_out_again(text):
    once = rs.with_links(text, "jesus/a.md", LINK)
    assert "- [B](../salvation/b.md) — it also treats Isaiah 53:5." in once
    assert once.count("On this site") == 1
    assert rs.with_links(once, "jesus/a.md", LINK) == once
    assert rs.with_links(once, "jesus/a.md", []) == text


def test_the_block_stands_in_the_list_it_adds_to():
    once = rs.with_links(OWN, "jesus/a.md", LINK)
    assert once.index("[C]") < once.index("[B]") < once.index("### Sources")


def test_a_written_link_does_not_count_as_the_authors_own():
    body = rs.with_links(OWN, "jesus/a.md", LINK)
    assert study("jesus/a.md", [], body).links == {"jesus/c.md"}


def test_a_draft_is_never_linked(tmp_path, monkeypatch):
    for page, draft in (("jesus/a.md", "false"), ("sin/b.md", "true")):
        (tmp_path / page).parent.mkdir(exist_ok=True)
        (tmp_path / page).write_text(f"---\ntitle: {page}\ndraft: {draft}\n---\n# X\n", encoding="utf-8")
    monkeypatch.setattr(rs, "decisions", lambda: {"x": {"decision": "accept", "pages": ["jesus/a.md", "sin/b.md"], "lines": ["it is.", ""]}})
    with pytest.raises(SystemExit, match="draft"):
        rs.write(tmp_path)
    assert "sin/b.md)" not in (tmp_path / "jesus/a.md").read_text(encoding="utf-8")
