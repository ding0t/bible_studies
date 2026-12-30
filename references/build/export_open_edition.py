"""Make the copy of bible-text.db that anyone may download: the openly licensed texts and nothing else.

The full database also holds texts we may use here and may not pass on: non-commercial ones, the Dead Sea
Scrolls among them, and ones whose terms nobody states. A work goes in when its tier is `open`, unless
LEFT_OUT says why its label is not enough, and VERIFIED adds those whose publisher says more than the label
does. The copy is checked before it is packed, so a new table or a new licence stops the export.

Usage: uv run python export_open_edition.py     # writes out/open/, publishes nothing
"""
import hashlib
import lzma
import re
import shutil
import sqlite3
import subprocess
import tomllib
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
FULL = HERE / "out" / "bible-text.db"
OUT = HERE / "out" / "open"
VERSION = tomllib.loads((HERE / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]

# Labelled open, and left out. Read on each publisher's page on 2026-12-29.
LEFT_OUT = {
    "scrollmapper-BBE": "its public domain claim is for the United States only",
    "scrollmapper-UKJV": "its author calls it public domain and then sets conditions on its use",
    "scrollmapper-RNKJV": "a modern text whose own publisher states no terms",
}

_CROSSWIRE = "https://www.crosswire.org/sword/modules/ModInfo.jsp?modName="
# Not labelled open, and included on the publisher's own words: (licence, credit). Read on 2026-12-29.
VERIFIED = {
    "scrollmapper-KJV": (
        "General public license to use this text for any purpose (CrossWire); distributed as GPL",
        f"CrossWire Bible Society, KJV2003 Project, © 2003-2023, {_CROSSWIRE}KJV"),
    "scrollmapper-NHEB": (
        "Public Domain (dedicated by its editors and translators)",
        f"Wayne A. Mitchell, New Heart English Bible, {_CROSSWIRE}NHEB"),
}

# The CC BY texts that reach us through scrollmapper, whose credit belongs to the editors
CREDITS = {
    "scrollmapper-StatResGNT": "Alan Bunning, ed., Statistical Restoration Greek New Testament, Center for New "
                               "Testament Restoration, 2022, https://github.com/Center-for-New-Testament-Restoration/SR",
    "scrollmapper-MapM": "Miqra `al pi ha-Mesorah, https://bdenckla.github.io/MAM-OSIS/, by way of CrossWire and "
                         "scrollmapper/bible_databases",
}

# MACULA is CC BY, but its domain codes are the United Bible Societies', "used with permission" given to MACULA
DOMAIN_CODES = "UPDATE morphology SET domain_code = NULL WHERE domain_code IS NOT NULL"

# These name no work, so nothing else would notice what they hold. Each is dealt with for the reason given.
WITHOUT_A_WORK = {
    "dss_lines": "the scrolls, CC BY-NC: emptied",
    "scripture_links": "found by this project, and named by from_work and to_work",
    "sense_uses": "the UBS dictionaries' verse lists, CC BY-SA",
}

_NOT_OPEN = re.compile(r"\b(?:NC|ND|unknown|null|non-?commercial)\b", re.I)

NOTE = ("This is the open edition of the database. It leaves out the Dead Sea Scrolls, MACULA's semantic-domain "
        "codes and the translations we may not pass on, so an empty answer about those means 'not in this copy'. "
        "For all of them, build the full database: references/README.md.")


def _tables(conn) -> dict[str, list[str]]:
    names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    return {name: [r[1] for r in conn.execute(f'PRAGMA table_info("{name}")')] for name in names}


def reduce_to_open(conn: sqlite3.Connection) -> None:
    """Take out of this copy everything that may not be passed on."""
    for work, (terms, credit) in VERIFIED.items():
        conn.execute("UPDATE works SET license=?, license_tier='open', attribution=? WHERE work_id=?", (terms, credit, work))
    for work, credit in CREDITS.items():
        conn.execute("UPDATE works SET attribution=? WHERE work_id=?", (credit, work))
    conn.execute("CREATE TEMP TABLE kept AS SELECT work_id FROM works WHERE license_tier='open' "
                 f"AND work_id NOT IN ({','.join('?' * len(LEFT_OUT))})", list(LEFT_OUT))
    for table, columns in _tables(conn).items():
        for column in {"work_id", "from_work", "to_work"} & set(columns):
            conn.execute(f'DELETE FROM "{table}" WHERE "{column}" NOT IN (SELECT work_id FROM kept)')
    conn.execute("DELETE FROM dss_lines")
    conn.execute(DOMAIN_CODES)
    conn.execute("CREATE TABLE edition (version TEXT NOT NULL, made TEXT NOT NULL, note TEXT NOT NULL)")
    conn.execute("INSERT INTO edition VALUES (?,?,?)", (VERSION, date.today().isoformat(), NOTE))
    conn.commit()


def problems(conn: sqlite3.Connection) -> list[str]:
    """What would make this copy wrong to publish, or broken to use."""
    found = [f"{w} is {tier}" for w, tier in conn.execute("SELECT work_id, license_tier FROM works WHERE license_tier<>'open'")]
    found += [f"{w} is labelled {terms!r}" for w, terms in conn.execute("SELECT work_id, license FROM works")
              if not terms or _NOT_OPEN.search(terms)]
    found += [f"{w} is here" for (w,) in conn.execute("SELECT work_id FROM works") if w in LEFT_OUT]
    found += [f"{w} is numbered as {n}, which is not here" for w, n in conn.execute(
        "SELECT work_id, numbered_as FROM works WHERE numbered_as IS NOT NULL "
        "AND numbered_as NOT IN (SELECT work_id FROM verse_map)")]
    if conn.execute("SELECT 1 FROM morphology WHERE domain_code IS NOT NULL LIMIT 1").fetchone():
        found.append("morphology still has domain codes")
    if conn.execute("SELECT 1 FROM dss_lines LIMIT 1").fetchone():
        found.append("dss_lines still has the scrolls")
    for table, columns in _tables(conn).items():
        named = {"work_id", "from_work", "to_work"} & set(columns)
        if not named and table not in {*WITHOUT_A_WORK, "edition"}:
            found.append(f"{table} names no work: say in WITHOUT_A_WORK why it may be passed on")
        for column in named:
            found += [f"{table}.{column} has {w}, which is not in works" for (w,) in conn.execute(
                f'SELECT DISTINCT "{column}" FROM "{table}" WHERE "{column}" NOT IN (SELECT work_id FROM works)')]
    return found


def credits(conn: sqlite3.Connection) -> str:
    rows = conn.execute("SELECT work_id, title, license, attribution FROM works ORDER BY work_id").fetchall()
    lines = [
        f"# Credits for the open Bible database {VERSION}", "",
        "Made from [bible_studies](https://github.com/ding0t/bible_studies). Each text keeps its own licence, listed "
        "below; the collection adds no terms of its own. CC BY asks you to credit the source. CC BY-SA also asks you "
        "to share anything you adapt from it under the same licence.", "",
        "**What was changed.** The texts were put into one set of tables. Stray codes, numbers and spacing were taken "
        "out of verses, and no words of a text. Verse numbers were matched across texts, and the links between verses "
        "were worked out by this project. None of the publishers below has endorsed this copy. \"World English Bible\" "
        "is a trademark of eBible.org.", "",
        "**What is left out.** The Dead Sea Scrolls and other non-commercial texts, texts with no clear terms, and the "
        "semantic-domain codes in MACULA, which the United Bible Societies gave MACULA permission to use.", "",
        "| Text | Name in the database | Licence | Credit |", "|---|---|---|---|"]
    lines += ["| " + " | ".join(str(v or "").replace("|", "/") for v in (title, f"`{work}`", terms, credit)) + " |"
              for work, title, terms, credit in rows]
    return "\n".join(lines) + "\n"


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    copy = OUT / "bible-text.db"
    shutil.copyfile(FULL, copy)
    conn = sqlite3.connect(copy)
    reduce_to_open(conn)
    if found := problems(conn):
        raise SystemExit("not fit to publish:\n  " + "\n  ".join(found))
    conn.execute("VACUUM")  # deleted rows stay in the file until this runs
    (OUT / "CREDITS.md").write_text(credits(conn), encoding="utf-8")
    texts = conn.execute("SELECT COUNT(*) FROM works").fetchone()[0]
    conn.close()

    packed = OUT / f"bible-text-open-{VERSION}.db.xz"
    if shutil.which("xz"):  # the same format, on every core
        with packed.open("wb") as out:
            subprocess.run(["xz", "-6", "-T0", "-c", str(copy)], stdout=out, check=True)
    else:
        with copy.open("rb") as source, lzma.open(packed, "wb") as out:
            shutil.copyfileobj(source, out, 1 << 20)
    with packed.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    (OUT / f"{packed.name}.sha256").write_text(f"{digest}  {packed.name}\n", encoding="utf-8")
    print(f"{texts} texts, {copy.stat().st_size / 1e6:.0f} MB, packed to {packed.stat().st_size / 1e6:.0f} MB\n{digest}  {packed}")


if __name__ == "__main__":
    main()
