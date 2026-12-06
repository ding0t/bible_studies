---
name: comic-video
description: Turns a study's one-minute comic into a voiced video of two to four minutes -- the comic's own panels animated layer by layer, the Scripture spoken in character voices (BSB), the study's own sentences as narration, chapter cards, a contrast ledger, an original-language word card, subtitles, and an end card with a discussion question and the study's QR code. Written as a script in docs/data/videos/ and built by utils/build_video.py, which also scores the build for being engaging, clear and useful before it is recorded. Use when the user asks for a video, an animation, a motion comic, a voiced or narrated comic, something to play in a small group, or "make the comic move" -- as opposed to one-minute-comic, which draws the still comic the video is made from.
---

# The comic video

A study's comic tells its point in a minute on the page. The video tells the same point aloud, to a
room: a small group watching on a screen, or one person on a phone. It adds three things a page cannot
do: **voices** (the text spoken by the people who said it), **order** (one thing at a time, in the
argument's sequence), and **pause** (a question to talk over at the end).

Everything drawn comes from the comic, so a video needs a finished comic (one-minute-comic) and a
study with an `**In one sentence:**` line and a `## Discussion questions` section. The reference
build is `docs/data/videos/the-treasure-and-the-pearl.toml`; open it beside this file.

```bash
python3 utils/build_video.py <slug>              # script -> build/video/<slug>/: page, soundtrack, subtitles, transcript
python3 utils/build_video.py --assess <slug>     # the scorecard; exit 1 on any fail
uv run --with playwright python utils/video/sheet.py <slug>     # every card's last frame in one image: look at it
uv run --with playwright python utils/video/capture.py <slug>   # the MP4: about 2.5 s of work per second of video
python3 utils/video/publish.py <slug>           # upload it to R2 (`npx wrangler login` first); prints its video_url
```

The script format is in [script.md](script.md), the checks and why each threshold sits where it does
in [assessment.md](assessment.md), and the voices, their licences and their setup in
[voices.md](voices.md). `build/video/` is gitignored: audio and MP4s never enter the repo.

## 1. Find the argument, then the order

Read the whole study. The comic is laid out for the eye, two columns or a grid; the video plays in
time, so it needs the **argument's order**, which is often not the page's. Showing an echo comic one
panel at a time, left, right, left, right, made "a little disjointed" video that blurred what God gave
with what we give (why-the-rules.md, under comic-video).

1. **Name the movements.** Most studies turn on two or three: what the text shows, what God has done,
   what you do. Take them from the study's outline or Key Takeaways and make each a `chapter` card.
   **Keep God's work and the reader's response in separate chapters**, the one before the other.
2. **Take every chapter line from the study, word for word.** The narration is the study speaking.
   The assessment checks each narrated line against the study and fails any long one it cannot find.
3. **Plan the beats** (`[[beat]]`, in the order they play). The usual shape:

| Beat | What it does | When |
|---|---|---|
| `title` | The comic's title and its question, read aloud | Always first |
| `chapter` | An emblem, a title and the study's sentence | At each movement |
| `panels` | One panel, or a row's pair side by side | The story |
| `thread` | The original-language words that join two scenes, spoken | When the comic has a word thread |
| `contrast` | A two-column ledger built row by row, then the study's sentences on what it means | When two people or scenes are compared |
| `point` | The comic's point under THE POINT | Always |
| `end` | A discussion question and the study's address and QR code | Always last |

## 2. Make it clear: one thing at a time

- **Echo and contrast comics play a row as a pair**, the panel not speaking veiled so the eye goes to
  the one that is. After a pair, both key words light together: that is the echo.
- **Explain the columns before they play.** `column_notes` puts a short label under each banner on
  every card ("a story Jesus told", "a man Jesus met"); `intro` on the first pair introduces each
  column in turn, then says why they belong together in the study's sentence.
- **Spell out the "so what" of a comparison** with a `contrast` card: rows that set the two sides'
  own words against each other, then the study's sentences, ending on the one that lands on "you".
- **Add the verses between** when the argument turns on them. `[[extra]]` redraws a comic panel's
  scene and cast with other words: Matthew 19:25-26 ("with God all things are possible") is the hinge
  from what the young man would not give to what God gave.
- The build does the rest: one voice at a time, every line on screen at least as long as reading it
  takes, a progress bar with a tick at each chapter, subtitles at two lines of 42 characters.

## 3. Write the words

- **Scripture is the BSB** (`reading_translation` in `references/sources.toml`), and the bubbles say
  what the voices say. Each `[[panel]]` `say` replaces the comic's ESV bubble with the BSB of the same
  verse; the build stops on any line not found in its panel's `ref`, and tags a condensed one.
- **Condense; never compose.** The one-minute-comic rules for bubbles hold here too. The build
  accepts a condensed line with at most two gaps and never one that drops a negation ("not", "no",
  "never"); the scorecard lists each with the words it leaves out, for the author.
- **Narration is the study's sentences.** The video's own words are allowed only for **signposts**
  ("On the left, a story Jesus told.") and **contrast rows** that restate the verses, each a short
  line. The assessment lists every one of them for the author to approve.
- **The question is the study's**, verbatim from its Discussion questions. Choose the one the
  video's last movement leads into.
- **Spoken numbers are words** in `speak` fields ("chapter thirteen, verse forty-four"); what is
  shown keeps the figures.

## 4. Cast the voices

`docs/data/videos/voices.toml` is shared by every video, so **a character sounds the same in every
video**, as a reserved figure looks the same in every comic. Jesus, Peter, Paul, Matthew, the
disciples and the narrator are cast; give a new speaker a voice there (male or female as the text
says), audition it (voices.md), and never reuse a cast voice for someone else. Greek and Hebrew are
spoken in the narrator's voice by a clone of it, in the modern pronunciation, and the card says so.

## 5. Build, assess, look, approve, record

1. `python3 utils/build_video.py <slug>`. The first build of new lines takes a minute or two (the
   voices); after that, seconds.
2. `--assess`. Fix every ✗; read every ! and either fix it or say why it stands. The checks and
   their thresholds are in [assessment.md](assessment.md).
3. `sheet.py`, and look at `sheet.png`: every tail on its speaker, nothing off the edge, no bubble
   over a head. Look at a moment with `sheet.py <slug> <seconds>`.
4. **Read `transcript.md` aloud**, then answer the five questions in
   [assessment.md](assessment.md#what-the-numbers-cannot-see).
5. **Show the author before recording**: the scorecard's "For the author to approve" list (the
   video's own words, the chapter titles, the question), the transcript and the sheet. Recording is
   the slow step.
6. `capture.py`, then check the MP4 has video, audio and subtitle streams
   (`ffprobe -v error -show_entries stream=codec_type -of csv=p=0 <mp4>`).

7. **Publish, once the author has watched the MP4.** `publish.py` uploads a web copy, its WebVTT
   subtitles and a poster (the title card) to the R2 bucket behind `media.the-way.lewy.au`, then
   prints a `video_url` line: add it to the script and commit. `hooks/videos.py` puts the player under
   the comic on the study page, and the deploy stops if the address does not answer. A re-recording
   uploads to the same address and needs no commit.

The video is built, recorded and uploaded from your own machine (the voices, the Bible text database
and the recording are all local), and only the page that plays it goes through the deploy. Commit the
script (and any change to `voices.toml` or the pipeline); never the build. A change to
`utils/build_video.py` runs `tests/test_build_video.py` (it is in `npm test`): add a test there for
any new check, and see it fail before the fix.
