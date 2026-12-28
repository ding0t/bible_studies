"""Book-name/code normalization to OSIS codes.

morphhb and sblgnt filenames already follow OSIS-compatible abbreviations
(Gen, Exod, ... 1Chr, Matt, ... Rev) so those are used as-is (stem of the
filename). scrollmapper's *_books tables use full English names, which need
mapping.
"""

SCROLLMAPPER_NAME_TO_OSIS = {
    "Genesis": "Gen", "Exodus": "Exod", "Leviticus": "Lev", "Numbers": "Num",
    "Deuteronomy": "Deut", "Joshua": "Josh", "Judges": "Judg", "Ruth": "Ruth",
    "I Samuel": "1Sam", "II Samuel": "2Sam", "I Kings": "1Kgs", "II Kings": "2Kgs",
    "I Chronicles": "1Chr", "II Chronicles": "2Chr", "Ezra": "Ezra", "Nehemiah": "Neh",
    "Esther": "Esth", "Job": "Job", "Psalms": "Ps", "Proverbs": "Prov",
    "Ecclesiastes": "Eccl", "Song of Solomon": "Song", "Isaiah": "Isa", "Jeremiah": "Jer",
    "Lamentations": "Lam", "Ezekiel": "Ezek", "Daniel": "Dan", "Hosea": "Hos",
    "Joel": "Joel", "Amos": "Amos", "Obadiah": "Obad", "Jonah": "Jonah",
    "Micah": "Mic", "Nahum": "Nah", "Habakkuk": "Hab", "Zephaniah": "Zeph",
    "Haggai": "Hag", "Zechariah": "Zech", "Malachi": "Mal",
    "Matthew": "Matt", "Mark": "Mark", "Luke": "Luke", "John": "John",
    "Acts": "Acts", "Romans": "Rom", "I Corinthians": "1Cor", "II Corinthians": "2Cor",
    "Galatians": "Gal", "Ephesians": "Eph", "Philippians": "Phil", "Colossians": "Col",
    "I Thessalonians": "1Thess", "II Thessalonians": "2Thess", "I Timothy": "1Tim",
    "II Timothy": "2Tim", "Titus": "Titus", "Philemon": "Phlm", "Hebrews": "Heb",
    "James": "Jas", "I Peter": "1Pet", "II Peter": "2Pet", "I John": "1John",
    "II John": "2John", "III John": "3John", "Jude": "Jude", "Revelation of John": "Rev",
}

# scrollmapper's *_books tables use Roman-numeral prefixes ("I Samuel"), but its
# separate cross_references files (from openbible.info) use Arabic ("1 Samuel").
# Same repo, two conventions -- add the Arabic-numeral variants too rather than
# maintaining a second dict.
_ARABIC_VARIANTS = {
    "1 Samuel": "1Sam", "2 Samuel": "2Sam", "1 Kings": "1Kgs", "2 Kings": "2Kgs",
    "1 Chronicles": "1Chr", "2 Chronicles": "2Chr", "1 Corinthians": "1Cor",
    "2 Corinthians": "2Cor", "1 Thessalonians": "1Thess", "2 Thessalonians": "2Thess",
    "1 Timothy": "1Tim", "2 Timothy": "2Tim", "1 Peter": "1Pet", "2 Peter": "2Pet",
    "1 John": "1John", "2 John": "2John", "3 John": "3John",
    # the cross_references shards say "Revelation"; the *_books tables say "Revelation of John"
    "Revelation": "Rev",
}
SCROLLMAPPER_NAME_TO_OSIS.update(_ARABIC_VARIANTS)

# macula-greek/macula-hebrew use USFM 3.0 book codes (their `ref` column, e.g.
# "MAT 1:1!1") rather than OSIS -- map to the same OSIS codes as everything else.
MACULA_USFM_TO_OSIS = {
    "GEN": "Gen", "EXO": "Exod", "LEV": "Lev", "NUM": "Num", "DEU": "Deut",
    "JOS": "Josh", "JDG": "Judg", "RUT": "Ruth", "1SA": "1Sam", "2SA": "2Sam",
    "1KI": "1Kgs", "2KI": "2Kgs", "1CH": "1Chr", "2CH": "2Chr", "EZR": "Ezra",
    "NEH": "Neh", "EST": "Esth", "JOB": "Job", "PSA": "Ps", "PRO": "Prov",
    "ECC": "Eccl", "SNG": "Song", "ISA": "Isa", "JER": "Jer", "LAM": "Lam",
    "EZK": "Ezek", "DAN": "Dan", "HOS": "Hos", "JOL": "Joel", "AMO": "Amos",
    "OBA": "Obad", "JON": "Jonah", "MIC": "Mic", "NAM": "Nah", "HAB": "Hab",
    "ZEP": "Zeph", "HAG": "Hag", "ZEC": "Zech", "MAL": "Mal",
    "MAT": "Matt", "MRK": "Mark", "LUK": "Luke", "JHN": "John", "ACT": "Acts",
    "ROM": "Rom", "1CO": "1Cor", "2CO": "2Cor", "GAL": "Gal", "EPH": "Eph",
    "PHP": "Phil", "COL": "Col", "1TH": "1Thess", "2TH": "2Thess", "1TI": "1Tim",
    "2TI": "2Tim", "TIT": "Titus", "PHM": "Phlm", "HEB": "Heb", "JAS": "Jas",
    "1PE": "1Pet", "2PE": "2Pet", "1JN": "1John", "2JN": "2John", "3JN": "3John",
    "JUD": "Jude", "REV": "Rev",
}

# BibleOrgSys.getBookList() doesn't return the raw USFM marker codes above -- it normalizes to
# its own internal BBB codes, which flip numbered-book prefixes (1SA -> SA1) and rename five
# others outright (EZK -> EZE, JAS -> JAM, JON -> JNA, JUD -> JDE, NAM -> NAH). Route through this
# before a MACULA_USFM_TO_OSIS lookup on anything sourced via BibleOrgSys (see ingest_ebible in
# build.py); every other consumer of MACULA_USFM_TO_OSIS reads real USFM codes and doesn't need it.
BOS_CODE_TO_USFM = {
    "SA1": "1SA", "SA2": "2SA", "KI1": "1KI", "KI2": "2KI", "CH1": "1CH", "CH2": "2CH",
    "CO1": "1CO", "CO2": "2CO", "TH1": "1TH", "TH2": "2TH", "TI1": "1TI", "TI2": "2TI",
    "PE1": "1PE", "PE2": "2PE", "JN1": "1JN", "JN2": "2JN", "JN3": "3JN",
    "EZE": "EZK", "JAM": "JAS", "JNA": "JON", "JDE": "JUD", "NAH": "NAM",
}

# The Septuagint books outside the Hebrew canon, as Brenton's LXX ships them. Keyed by BibleOrgSys
# BBB code (its MA1, GES and LJE are not USFM's 1MA, 1ES and LJE spellings), valued by the OSIS
# code the lxx-lemmas files already use, so a verse here and its lemmas share an address. Kept out
# of NUM_TO_OSIS on purpose: that is the 66-book numbering the study-Bible ids and commentary
# directories are built on, and none of those carry these books.
DEUTEROCANON_BOS_TO_OSIS = {
    "TOB": "Tob", "JDT": "Jdt", "WIS": "Wis", "SIR": "Sir", "BAR": "Bar", "LJE": "EpJer",
    "SUS": "Sus", "BEL": "Bel", "MA1": "1Macc", "MA2": "2Macc", "MA3": "3Macc", "MA4": "4Macc",
    "GES": "1Esd", "MAN": "PrMan",
}
# The Odes and the Psalms of Solomon are not in Brenton; they come from Swete (work swete-lxx).
SWETE_ONLY_OSIS = {"Odes", "PsSol"}
DEUTEROCANON_OSIS = set(DEUTEROCANON_BOS_TO_OSIS.values()) | SWETE_ONLY_OSIS
# Books the lxx-lemmas files carry in two textual forms (Old Greek Daniel beside Theodotion's, the A
# and B texts of Judges), plus 2 Esdras. They hold morphology only; no work has their verses.
LXX_WITNESS_BOOKS = {"2Esd", "BelOG", "DanOG", "JoshA", "JoshB", "JudgA", "JudgB", "SusOG", "TobBA", "TobS"}

# Full names as a study would type them, for the resolvers that take a name as well as a code.
DEUTEROCANON_NAME_TO_OSIS = {
    "Tobit": "Tob", "Judith": "Jdt", "Wisdom": "Wis", "Wisdom of Solomon": "Wis",
    "Sirach": "Sir", "Ecclesiasticus": "Sir", "Baruch": "Bar", "Letter of Jeremiah": "EpJer",
    "Epistle of Jeremiah": "EpJer", "Susanna": "Sus", "Bel and the Dragon": "Bel",
    "1 Maccabees": "1Macc", "2 Maccabees": "2Macc", "3 Maccabees": "3Macc", "4 Maccabees": "4Macc",
    "1 Esdras": "1Esd", "Prayer of Manasseh": "PrMan", "Odes": "Odes",
    "Psalms of Solomon": "PsSol",
}

# NIV/NKJV Cultural Backgrounds Study Bible epub verse-anchor IDs (e.g. "com41005025")
# use a 2-digit canonical book number (Gen=1 ... Mal=39, Matt=40 ... Rev=66) -- same
# numbering macula-greek's own xml:id scheme uses (John's ids start "n43...").
NUM_TO_OSIS = {
    1: "Gen", 2: "Exod", 3: "Lev", 4: "Num", 5: "Deut", 6: "Josh", 7: "Judg", 8: "Ruth",
    9: "1Sam", 10: "2Sam", 11: "1Kgs", 12: "2Kgs", 13: "1Chr", 14: "2Chr", 15: "Ezra",
    16: "Neh", 17: "Esth", 18: "Job", 19: "Ps", 20: "Prov", 21: "Eccl", 22: "Song",
    23: "Isa", 24: "Jer", 25: "Lam", 26: "Ezek", 27: "Dan", 28: "Hos", 29: "Joel",
    30: "Amos", 31: "Obad", 32: "Jonah", 33: "Mic", 34: "Nah", 35: "Hab", 36: "Zeph",
    37: "Hag", 38: "Zech", 39: "Mal",
    40: "Matt", 41: "Mark", 42: "Luke", 43: "John", 44: "Acts", 45: "Rom", 46: "1Cor",
    47: "2Cor", 48: "Gal", 49: "Eph", 50: "Phil", 51: "Col", 52: "1Thess", 53: "2Thess",
    54: "1Tim", 55: "2Tim", 56: "Titus", 57: "Phlm", 58: "Heb", 59: "Jas", 60: "1Pet",
    61: "2Pet", 62: "1John", 63: "2John", 64: "3John", 65: "Jude", 66: "Rev",
}

# Full, lowercase-hyphenated book names for commentary directory naming (docs/content/bible/
# commentaries/<NN>-<slug>/), matching the convention already established by the four existing
# books (01-genesis, 19-psalms, 20-proverbs, 27-daniel). Same 1-66 numbering as NUM_TO_OSIS.
NUM_TO_SLUG = {
    1: "genesis", 2: "exodus", 3: "leviticus", 4: "numbers", 5: "deuteronomy",
    6: "joshua", 7: "judges", 8: "ruth", 9: "1-samuel", 10: "2-samuel",
    11: "1-kings", 12: "2-kings", 13: "1-chronicles", 14: "2-chronicles", 15: "ezra",
    16: "nehemiah", 17: "esther", 18: "job", 19: "psalms", 20: "proverbs",
    21: "ecclesiastes", 22: "song-of-solomon", 23: "isaiah", 24: "jeremiah", 25: "lamentations",
    26: "ezekiel", 27: "daniel", 28: "hosea", 29: "joel", 30: "amos",
    31: "obadiah", 32: "jonah", 33: "micah", 34: "nahum", 35: "habakkuk",
    36: "zephaniah", 37: "haggai", 38: "zechariah", 39: "malachi",
    40: "matthew", 41: "mark", 42: "luke", 43: "john", 44: "acts", 45: "romans",
    46: "1-corinthians", 47: "2-corinthians", 48: "galatians", 49: "ephesians", 50: "philippians",
    51: "colossians", 52: "1-thessalonians", 53: "2-thessalonians", 54: "1-timothy", 55: "2-timothy",
    56: "titus", 57: "philemon", 58: "hebrews", 59: "james", 60: "1-peter",
    61: "2-peter", 62: "1-john", 63: "2-john", 64: "3-john", 65: "jude", 66: "revelation",
}

# bible_references-style full names (as authors actually type them in frontmatter) -> book number.
# Deliberately permissive about singular/plural and "of John"-type suffixes that trip up
# SCROLLMAPPER_NAME_TO_OSIS (built for a different source's naming, not free-text frontmatter).
REFERENCE_NAME_TO_NUM = {name.replace("-", " ").title(): num for num, name in NUM_TO_SLUG.items()}
REFERENCE_NAME_TO_NUM.update({
    "Psalm": 19, "Psalms": 19, "Song of Songs": 22, "Revelation of John": 66,
    "1 Corinthians": 46, "2 Corinthians": 47, "1 Thessalonians": 52, "2 Thessalonians": 53,
    "1 Timothy": 54, "2 Timothy": 55, "1 Peter": 60, "2 Peter": 61,
    "1 John": 62, "2 John": 63, "3 John": 64, "1 Samuel": 9, "2 Samuel": 10,
    "1 Kings": 11, "2 Kings": 12, "1 Chronicles": 13, "2 Chronicles": 14,
})

# Standard 66-book canonical order, used by the study-Bible EPUBs' "BBCCCVVV"
# numeric ids (e.g. id="v01001001" -> book 01 -> Genesis, chapter 1, verse 1).
_CANONICAL_ORDER = [
    "Gen", "Exod", "Lev", "Num", "Deut", "Josh", "Judg", "Ruth", "1Sam", "2Sam",
    "1Kgs", "2Kgs", "1Chr", "2Chr", "Ezra", "Neh", "Esth", "Job", "Ps", "Prov",
    "Eccl", "Song", "Isa", "Jer", "Lam", "Ezek", "Dan", "Hos", "Joel", "Amos",
    "Obad", "Jonah", "Mic", "Nah", "Hab", "Zeph", "Hag", "Zech", "Mal",
    "Matt", "Mark", "Luke", "John", "Acts", "Rom", "1Cor", "2Cor", "Gal", "Eph",
    "Phil", "Col", "1Thess", "2Thess", "1Tim", "2Tim", "Titus", "Phlm", "Heb",
    "Jas", "1Pet", "2Pet", "1John", "2John", "3John", "Jude", "Rev",
]
BOOK_NUM_TO_OSIS = {f"{i+1:02d}": code for i, code in enumerate(_CANONICAL_ORDER)}

# STEPBible's three-letter book codes ("Exo.4.14", "1Ki.4.6", "Jhn.1.1"), as TIPNR writes them.
STEP_ABBREV_TO_OSIS = dict(zip(
    "Gen Exo Lev Num Deu Jos Jdg Rut 1Sa 2Sa 1Ki 2Ki 1Ch 2Ch Ezr Neh Est Job Psa Pro Ecc Sng Isa "
    "Jer Lam Ezk Dan Hos Jol Amo Oba Jon Mic Nam Hab Zep Hag Zec Mal Mat Mrk Luk Jhn Act Rom 1Co "
    "2Co Gal Eph Php Col 1Th 2Th 1Ti 2Ti Tit Phm Heb Jas 1Pe 2Pe 1Jn 2Jn 3Jn Jud Rev".split(),
    _CANONICAL_ORDER,
))

# CSB Ancient Faith Study Bible's "start-BookName.C.V" anchors use a THIRD
# naming convention: underscore before numbered-book digits ("1_Samuel"), and
# multi-word names concatenated with no separator ("SongofSongs"). Confirmed
# against the actual ids in the EPUB, not assumed -- don't extrapolate this
# pattern to other CSB-family products without checking.
CSB_NAME_TO_OSIS = {
    "Genesis": "Gen", "Exodus": "Exod", "Leviticus": "Lev", "Numbers": "Num",
    "Deuteronomy": "Deut", "Joshua": "Josh", "Judges": "Judg", "Ruth": "Ruth",
    "1_Samuel": "1Sam", "2_Samuel": "2Sam", "1_Kings": "1Kgs", "2_Kings": "2Kgs",
    "1_Chronicles": "1Chr", "2_Chronicles": "2Chr", "Ezra": "Ezra", "Nehemiah": "Neh",
    "Esther": "Esth", "Job": "Job", "Psalms": "Ps", "Proverbs": "Prov",
    "Ecclesiastes": "Eccl", "SongofSongs": "Song", "Isaiah": "Isa", "Jeremiah": "Jer",
    "Lamentations": "Lam", "Ezekiel": "Ezek", "Daniel": "Dan", "Hosea": "Hos",
    "Joel": "Joel", "Amos": "Amos", "Obadiah": "Obad", "Jonah": "Jonah",
    "Micah": "Mic", "Nahum": "Nah", "Habakkuk": "Hab", "Zephaniah": "Zeph",
    "Haggai": "Hag", "Zechariah": "Zech", "Malachi": "Mal",
    "Matthew": "Matt", "Mark": "Mark", "Luke": "Luke", "John": "John",
    "Acts": "Acts", "Romans": "Rom", "1_Corinthians": "1Cor", "2_Corinthians": "2Cor",
    "Galatians": "Gal", "Ephesians": "Eph", "Philippians": "Phil", "Colossians": "Col",
    "1_Thessalonians": "1Thess", "2_Thessalonians": "2Thess", "1_Timothy": "1Tim",
    "2_Timothy": "2Tim", "Titus": "Titus", "Philemon": "Phlm", "Hebrews": "Heb",
    "James": "Jas", "1_Peter": "1Pet", "2_Peter": "2Pet", "1_John": "1John",
    "2_John": "2John", "3_John": "3John", "Jude": "Jude", "Revelation": "Rev",
}

# Tyndale's NLT Life Application Study Bible / Christian Basics Bible epubs use a FOURTH
# convention in their "vs-BookAbbrev.C.V" verse anchors and "BookAbbrev.C.V(-range).letter_*"
# note ids: dotted, no separator before numbered-book digits ("1Sam", not "1_Samuel" or "I
# Samuel"), and its own idiosyncratic short forms for a few books (Pr for Proverbs, Hagg for
# Haggai, 1Thes/2Thes for Thessalonians, 1Jn/2Jn/3Jn for John's epistles, Jon for Jonah --
# confirmed against the actual ids in both epubs, all 66 present, not assumed).
TYNDALE_ABBREV_TO_OSIS = {
    "Gen": "Gen", "Exod": "Exod", "Lev": "Lev", "Num": "Num", "Deut": "Deut",
    "Josh": "Josh", "Judg": "Judg", "Ruth": "Ruth", "1Sam": "1Sam", "2Sam": "2Sam",
    "1Kgs": "1Kgs", "2Kgs": "2Kgs", "1Chr": "1Chr", "2Chr": "2Chr", "Ezra": "Ezra",
    "Neh": "Neh", "Esth": "Esth", "Job": "Job", "Ps": "Ps", "Pr": "Prov",
    "Eccl": "Eccl", "Song": "Song", "Isa": "Isa", "Jer": "Jer", "Lam": "Lam",
    "Ezek": "Ezek", "Dan": "Dan", "Hos": "Hos", "Joel": "Joel", "Amos": "Amos",
    "Obad": "Obad", "Jon": "Jonah", "Mic": "Mic", "Nah": "Nah", "Hab": "Hab",
    "Zeph": "Zeph", "Hagg": "Hag", "Zech": "Zech", "Mal": "Mal",
    "Matt": "Matt", "Mark": "Mark", "Luke": "Luke", "John": "John", "Acts": "Acts",
    "Rom": "Rom", "1Cor": "1Cor", "2Cor": "2Cor", "Gal": "Gal", "Eph": "Eph",
    "Phil": "Phil", "Col": "Col", "1Thes": "1Thess", "2Thes": "2Thess", "1Tim": "1Tim",
    "2Tim": "2Tim", "Titus": "Titus", "Phlm": "Phlm", "Heb": "Heb", "Jas": "Jas",
    "1Pet": "1Pet", "2Pet": "2Pet", "1Jn": "1John", "2Jn": "2John", "3Jn": "3John",
    "Jude": "Jude", "Rev": "Rev",
}

# The Lockman Foundation's NASB 1995/2020 epubs are a FIFTH convention, and a different kind:
# a plain calibre-converted reflow with no per-verse ids at all. Chapter boundaries are marked
# only by an ALL-CAPS "<p class="head">BOOK NAME</p>" heading -- confirmed against both epubs
# (1995 and 2020 share this layout). Full names, Arabic numeral prefix with a space ("1
# SAMUEL"), "SONG OF SOLOMON" spelled out rather than abbreviated. One exception confirmed
# in the actual headings, not assumed from the pattern: Psalms alone renders "Psalm N" --
# singular, title case, no "S" -- while every other book is ALL CAPS plural/full-name. The
# extractor upper-cases before lookup, so both "PSALMS" and "PSALM" keys are needed here.
NASB_HEADER_TO_OSIS = {
    "GENESIS": "Gen", "EXODUS": "Exod", "LEVITICUS": "Lev", "NUMBERS": "Num",
    "DEUTERONOMY": "Deut", "JOSHUA": "Josh", "JUDGES": "Judg", "RUTH": "Ruth",
    "1 SAMUEL": "1Sam", "2 SAMUEL": "2Sam", "1 KINGS": "1Kgs", "2 KINGS": "2Kgs",
    "1 CHRONICLES": "1Chr", "2 CHRONICLES": "2Chr", "EZRA": "Ezra", "NEHEMIAH": "Neh",
    "ESTHER": "Esth", "JOB": "Job", "PSALMS": "Ps", "PSALM": "Ps", "PROVERBS": "Prov",
    "ECCLESIASTES": "Eccl", "SONG OF SOLOMON": "Song", "ISAIAH": "Isa", "JEREMIAH": "Jer",
    "LAMENTATIONS": "Lam", "EZEKIEL": "Ezek", "DANIEL": "Dan", "HOSEA": "Hos",
    "JOEL": "Joel", "AMOS": "Amos", "OBADIAH": "Obad", "JONAH": "Jonah",
    "MICAH": "Mic", "NAHUM": "Nah", "HABAKKUK": "Hab", "ZEPHANIAH": "Zeph",
    "HAGGAI": "Hag", "ZECHARIAH": "Zech", "MALACHI": "Mal",
    "MATTHEW": "Matt", "MARK": "Mark", "LUKE": "Luke", "JOHN": "John", "ACTS": "Acts",
    "ROMANS": "Rom", "1 CORINTHIANS": "1Cor", "2 CORINTHIANS": "2Cor", "GALATIANS": "Gal",
    "EPHESIANS": "Eph", "PHILIPPIANS": "Phil", "COLOSSIANS": "Col",
    "1 THESSALONIANS": "1Thess", "2 THESSALONIANS": "2Thess", "1 TIMOTHY": "1Tim",
    "2 TIMOTHY": "2Tim", "TITUS": "Titus", "PHILEMON": "Phlm", "HEBREWS": "Heb",
    "JAMES": "Jas", "1 PETER": "1Pet", "2 PETER": "2Pet", "1 JOHN": "1John",
    "2 JOHN": "2John", "3 JOHN": "3John", "JUDE": "Jude", "REVELATION": "Rev",
}
