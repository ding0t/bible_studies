# Assessing a video: engaging, clear, useful

`python3 utils/build_video.py --assess <slug>` scores the build before it is recorded, from what the
build wrote (every spoken line with its source and timing, every animation event, the soundtrack, the
subtitles) and the study itself. It prints ✓ pass, ! warn, ✗ fail, writes
`assessment.md` beside the build, and exits 1 on any fail. Fix every fail; answer every warn.

The three qualities are what a small group needs from a video: something that holds the room
(**engaging**), that a newcomer follows at one viewing (**clear**), and that leaves them with the
study's truth and something to talk about (**useful**).

## Engaging

| Check | Pass | Why |
|---|---|---|
| Opens on a question | first words by 2.5 s, and a question | The comic's subtitle is a question; a question asked is a reason to keep watching |
| No dead air | nothing said and nothing new on screen for at most 2.5 s (warn to 5) | Silence with a still picture reads as a stall. The end card's hold is exempt: it is the pause to talk |
| The picture keeps moving | a new visual event at least every 12 s (warn to 18) | A long line over a still picture is a lecture; every line pops, pulses or makes its speaker move |
| No card outstays its welcome | 30 s (warn to 45) | A card is a shot; past half a minute the eye has finished with it |
| Several voices | three or more | The text spoken by its own speakers is the video's first advantage over the page |
| Scripture does the talking | 30% of the speaking is Scripture (warn from 20%) | The narrator explains; the text should be heard |
| Length | 3 minutes (warn to 5) | Long enough for the argument, short enough to play before a discussion |

## Clear

| Check | Pass | Why |
|---|---|---|
| Unhurried speech | median 3.8 syllables a second or under, no line over 4.6 | Learners and a room need a slower voice than a podcast. Syllables, because words a minute punishes monosyllables (Romans 8:32 read calmly is 230+ wpm) |
| Time to read every line | each shown line stays up a second for every three words | A viewer reads along; a line that leaves before it is read is noise |
| Legible lettering | smallest text 26 px at 1080p (warn from 20) | About subtitle size: readable on a phone and from the back of a room. The comic's reference tag is usually the smallest |
| Signposted | an echo comic has `column_notes` and an `intro`; past 90 s, two chapters or more | The parallel columns took viewers a while to grasp until they were introduced |
| One voice at a time | no overlap | Two voices at once are neither heard |
| Subtitles readable | two lines of 42 characters, 17 characters a second | Broadcast subtitle limits; the track is for the deaf, a noisy room and a muted phone |
| Even, safe loudness | −16 LUFS ± 1.5, true peak −1 dBTP or under | The loudness of spoken-word platforms; even from voice to voice |
| Original-language words clean | each clip under 1.2 s + 0.2 s a letter | Chatterbox sometimes babbles past a short word; the worker retries, this catches what gets through |
| Layout faults | none | The comic renderer's own checks (bubble overlaps, text past an edge) on every redrawn panel |

## Useful

| Check | Pass | Why |
|---|---|---|
| Scripture verified (BSB) | every bubble found in its panel's ref | The build stops otherwise; the line lists what is condensed |
| The study's own words | every narrated line found in the study | The video argues what the study argues and nothing else. A line of the video's own over twelve words fails; shorter ones (signposts, contrast rows) are listed for the author |
| Says the comic's point | the point card speaks the comic's `point` | One point, the same in comic and video |
| Lands on you | a second-person line in the last third | The style guide's rule: land it on the reader |
| Names what God has done | a narrated line names God, the Father, Christ or His Son | Write the theology as the subject |
| Starts a conversation | an end question, verbatim from the study's Discussion questions | The video is the start of a group's study, so it ends where the study's questions begin |
| Points to the study | an end card with the address and QR code | Someone who wants the depth can reach it from the screen |

## What the numbers cannot see

Read `transcript.md` aloud and look at `sheet.png`, then answer these before recording:

1. **Could a newcomer say the point after one viewing?** If not, the order is wrong, not the words.
2. **Is what God has done kept apart from what you do?** One chapter for each, God's first.
3. **Does it work with the sound off, and with the eyes closed?** Subtitles carry the first, the
   voices the second; a card whose meaning lives only in the picture fails the second.
4. **Does every card earn its time?** Name the card you would cut if it had to be a minute shorter.
5. **Does the question grow out of what was shown?** A group should be able to start answering it from
   the video alone.
