# The video script

`docs/data/videos/<slug>.toml`, beside the comic `docs/data/comics/<slug>.toml` it animates. Start the
file with a comment that says how the video orders the story and where each kind of line comes from,
as the reference script does.

## Top level

| Field | What it is |
|---|---|
| `study` | Optional: the study's path under `docs/content/` without `.md`. Needed only when more than one study page embeds the comic (youth and index pages are never counted) |
| `column_notes` | For a comic with `headers`: a short label for each column, shown under its banner on every card (`["a story Jesus told", "a man Jesus met"]`) |
| `title_speak` | What the narrator says over the title card: the comic's title and its question |
| `point_speak` | The comic's `point`, without its references, as spoken |

## `[[panel]]`, one per comic panel, in the comic's order

The Nth `[[panel]]` belongs to the comic's Nth panel, the word thread included.

| Field | What it is |
|---|---|
| `say` | One string per bubble with words, in the comic's order: the BSB of the same words, `*starred*` where the comic stars. Checked against the panel's `ref`. A fire bubble (`style = "fire"`) has no words and takes no string |
| `words` | Thread panel only: `{ text, translit, gloss, lang }` for each original-language word; `lang` is `el` or `he` |
| `line`, `speak` | Thread panel only: the gold line as shown, and as spoken (numbers in words) |

The script has exactly one `[[panel]]` per comic panel and one `say` string per worded bubble; the
build stops on a mismatch rather than speak the ESV unchecked. Each panel is shown in one beat only.

## `[[beat]]`, in the order they play

| `kind` | Fields |
|---|---|
| `title` | none |
| `chapter` | `title` (two to four words), `line` (a sentence of the study), `emblem` (a prop in `utils/lib/comic.py` `PROPS`: `hoard`, `sheep`, `load`, ...), and `emblem_scale` (default 5.5) for a tall prop that would run off the top, such as `cedar` at 3.2 |
| `panels` | `show` (one panel index, or two for a pair; indices count the comic's panels from 0, thread included); `intro` (first pair only: one signpost per column, then the study's sentence that joins them); `after` (a study sentence shown and spoken below the panels) |
| `thread` | `panel`: the thread's index |
| `contrast` | `title`, `title_speak` (the study's sentence the title shortens); `rows`: `{ cells = [left, right], speak, key?, greek? = [[word, translit], [word, translit]] }`, `key = true` reddening the row the comparison turns on; `after`: the study's sentences, the last landing on "you". On a comic with no `headers`, `columns` (a label for each side) and `notes` (a line under each) name the two sides |
| `lines` | Whole lines in Hebrew or Greek, one at a time, for a poem's shape: `title`, `ref` (the BSB the English is checked against), `lines`: `{ label, lang, text, translit, english, speak? }` (`speak` is what the voice reads when it differs from what is shown: יְהוָה is read אֲדֹנָי), `highlight` (words drawn gold), `after` (the study's sentences on what the shape does), `note` (how the language is pronounced) |
| `point` | none |
| `end` | `question` (verbatim from the study's Discussion questions), `hold` (seconds the card stays after the question, default 6) |

A pair (`show` with two indices) makes the video 1920×1080; a script of single panels makes it a
1080×1080 square.

## `[[extra]]`, panels the video adds

Appended after the comic's panels, so the first `[[extra]]` is index (number of comic panels), and so
on. Each redraws an existing panel's scene and cast with other words.

| Field | What it is |
|---|---|
| `base` | The index of the comic panel whose scene, sky and cast to reuse |
| `ref` | The verses the new bubbles come from; checked like any other |
| `say` | Bubbles as in a comic TOML: `{ by, text, at = [x, y], w }`; `by` is a cast `who` or `id` |

The build reports a bubble that overlaps another; move `at` or narrow `w` until it is quiet.

## Who speaks

A bubble's `by` picks the voice from `docs/data/videos/voices.toml`; a speaker with no entry falls back
to `man` (or `woman`). Captions, chapter lines, intros, rows, the point and the question are the
narrator's. Every spoken line carries a kind (scripture, original, comic, narration, row, title, point,
question) that the assessment uses; `utils/build_video.py` sets it from where the line came from.
