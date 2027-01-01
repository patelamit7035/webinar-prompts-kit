# Video Kit: slides + voice -> webinar video

For Claude. This kit makes the approved look: real slide full screen (1920x1080, 30 fps), small round photo, captions with the spoken word lit, a pencil that marks and writes on the spoken word, reveals, a wait bar in the chat box, a big QR screen, soft music. You write **one plan file**. You do not write drawing code and you do not guess pixels.

**Rule:** never change files in `kit/` for one business. Change the plan.

## 1. Put the files in one project folder

Make a folder **outside** the kit, for example `my-webinar/`. All paths in the plan are relative to the folder of `plan.json`.

| File | What |
|---|---|
| `deck.pptx` | the final 16:9 PPT |
| `block-01.wav`, `block-02.wav` ... | the finished voice (wav, mp3 or m4a). Each slide must be whole inside one file |
| `me.png` | presenter photo. Remove the background first, see below. No photo: leave `presenter` out |
| `payment-qr.png` | the user's own QR, as they sent it. The kit only crops the edges |
| `my-work.mp4` | the user's clips or photos, if any |
| `plan.json` | you write this. Start from `example/plan.json` |

## 2. Commands, in this order

`KIT` is the folder of this README. Keep the quotes, the path has a space.

```bash
python3 "$KIT/vk.py" setup                                   # first time only: installs what is needed in a private folder
python3 "$KIT/vk.py" look my-webinar/deck.pptx --out my-webinar/build    # add --slides 1-4,7 for only some slides
python3 "$KIT/vk.py" cutout photo.jpg my-webinar/me.png      # Mac only. Look at the result
# now write my-webinar/plan.json
python3 "$KIT/vk.py" voice   my-webinar/plan.json            # word times, dead gaps cut, waits added
python3 "$KIT/vk.py" prep    my-webinar/plan.json            # places everything, prints FAIL lines
python3 "$KIT/vk.py" preview my-webinar/plan.json            # pictures of every event, in seconds
python3 "$KIT/vk.py" render  my-webinar/plan.json            # makes the video
python3 "$KIT/vk.py" check   my-webinar/plan.json            # checks the finished video
```

- `look` writes `build/look/slide-001.png` and `slide-001.txt` (every shape with its exact box, the words on it, and the notes), and `all-1.jpg`. **Read these before you write the plan.**
- After every change of the plan: words changed -> start again at `voice`. Anything else -> start again at `prep`.
- `prep` must say `PREP OK`. Then **look at `build/preview/sheet-*.jpg` yourself** before you render.
- `render` makes only the parts that changed. One place alone: `render plan.json --slides 3` (3 = the third entry in the plan).
- `check` must say `ALL CHECKS PASSED`. Then look at `build/check-sheet-*.jpg`. It also writes `timing-sheet.txt`.
- `all` runs voice, prep, preview, render and check in one go.
- The plan must be a real file. Do not commit `build/`.
- The first `voice` run downloads a speech model once (about 1.6 GB, free). Tell the user before.

Needs: Python 3.10 to 3.12 or `uv`. Slide pictures: LibreOffice on any system, or Google Chrome on a Mac. ffmpeg is used if present, else a private copy is installed.

## 3. The plan

Full small example: `example/plan.json`.

**Top level**

| Name | Meaning |
|---|---|
| `deck` | the .pptx |
| `language` | code of the SPOKEN language: `hi` (also for Hinglish), `en`, `mr`, `gu`, `ta`, `te`, `bn` ... See "Languages" |
| `voice` | list of `{"file", "slides"}`: which slide numbers are spoken in which file |
| `presenter` | cut-out photo |
| `output` | name of the video |
| `look` | colours. Take them from the deck. All have defaults. `qr_screen`: background of the big QR screen, default = the darkest slide background of the deck. `waiting_cards`: `false` takes away the faint outlines of cards that wait for their word |
| `music_level` | 1 is normal, 0.7 softer |
| `photo_spot`, `photo_spot_join` | middle of the photo, `[x, y]`. Default `[1790, 940]`; on Join slides left of the panel |
| `qr` | see "Payment" |

**One entry per slide in `slides`, in the order of the video**

| Name | Meaning |
|---|---|
| `slide` | slide number in the deck |
| `say` | exactly the words in the voice file (Devanagari for Hindi), with the marks `[pause]` and `[wait 6 seconds]` |
| `caption` | the same words in the letters people read (Hinglish in English letters). **Same marks in the same places.** Leave out if `say` is already in English letters |
| `show` | parts that appear later: `{"what", "on"}`. Everything not listed is visible from the start. A waiting card shows as a faint empty outline |
| `pencil` | 1 to 4 actions |
| `chat` | `{"at": "card: words in the chat box"}`. No chat box on the slide: `{"text": "YES"}` draws a small bubble |
| `clip` | `{"file", "on", "seconds": 4, "from": 0}`: full screen for 3 to 7 seconds. Photos work too |
| `mood` | music: `quiet` (story, price), `normal`, `up` |
| `hide_photo` | `true` if the slide already shows the presenter's big photo |
| `join` | `true` on every slide from the first payment link to the end. Or a spoken phrase, if a panel made by the kit must slide in |
| `big_qr` | `{"on": "scan kijiye"}`: big QR until the next wait ends |
| `move` | `[{"what": "card: PRICE", "dx": 0, "dy": -40}]`: moves parts to make room. Also `"scale": 0.9` |
| `remove` | `["shape: s7"]`: takes a part off the slide, for example an old SAMPLE label |

A card between two parts of a test clip: `{"title_card": "Next: the payment part", "sub": "Test clip", "seconds": 2.4}`.

**`on` (when):** a phrase copied from `caption` or `say`. The action starts on its first word. Said twice? `"paisa#2"` is the second time. `"on": "start"` = from the beginning. `"delay": 0.3` adds seconds. `"until": "phrase"` takes a pencil mark away again.

**`what` and `at` (where):**

| Write | Means |
|---|---|
| `"No follow-up"` | these words on the slide |
| `"₹2,000#2"` | the second of several. Without `#` the biggest one is used, this is nearly always right. Text in a Join panel can count first |
| `"card: THE COST"` | the card with these words, and everything in it |
| `"shape: s13"` or `"shape: Locked box"` | one shape, by id or name from `slide-001.txt` |
| `["You join", "shape: s14"]` | several parts together (only in `show`) |
| `[x0, y0, x1, y1]` | a box in pixels, only if nothing else works |

**Pencil actions (`do`):** `underline`, `circle` (becomes an underline if there is no clear space), `tick`, `cross` (a small x beside it), `strike` (a line through a false belief), `box`, `write` (`"text"`, 1 to 4 words; the kit finds a place with at least 24 empty pixels on all sides, near `at`. No such place: it leaves the words out and says so). Do not tick a card that already has its own tick icon, underline it. Colour is chosen for the background; `"color": "red"`, `"green"` or `"white"` if you need it.
On the big QR screen only `write` with `"where": "qr_screen"`, at most about 15 letters ("Take your time"). A box around the QR of the panel: `{"do": "box", "at": "qr", "on": "..."}`.

**Payment (`qr`):** `image`, `link`, `name`, `amount`, `amount_note`, `after`, `note`, `deadline`.
- The deck has its own Join panel: add `"place": "shape: NAME"`, the name or id of the QR picture in the panel (also if it is on the layout, ids `l6`). The kit puts the user's QR there. Names and prices in the panel stay as in the PPT.
- No panel in the deck: leave `place` out. The kit draws a panel at x 1440 to 1846. Keep that space free with `move`.
- Test without the real QR: `python3 "$KIT/vk.py" sample-qr https://example.com/join my-webinar/payment-qr.png` and add `"sample": true`. Never publish that video.

## Languages

- `say` = the words in the real script of the voice, or in English letters. `caption` = the same words in English letters, the way people type on WhatsApp ("aap kaise hain", "tame kem chho"). The kit matches them by sound.
- Captions and everything else the kit writes must be in English letters. Other scripts and emoji stop the kit with a clear message.
- Really tested: **Hindi / Hinglish** (`hi`) and **Indian English** (`en`, one short clip with an en_IN voice).
- Marathi, Gujarati, Tamil, Telugu, Bengali, Punjabi, Kannada, Malayalam: should work, make a short test first (1 slide, 1 wait), and read `build/voice-report.txt`. Write numbers as words in `say`, because number names are known only in Hindi and English.
- Languages that are written without spaces between words (Chinese, Japanese, Thai) do not work.

## 4. Fix

| Message | Do this |
|---|---|
| trigger phrase ... not in the spoken text | copy the phrase letter by letter from `caption` or `say` |
| was not heard clearly, its time is a guess | look at that moment in the preview. Use a neighbour word if it is late or early |
| `say` and `caption` need the same marks | count `[pause]` and `[wait]` in both |
| LOW: only x% of the words heard | wrong file or wrong `slides` in `voice`, or the voice skipped lines. Read `build/voice-report.txt` and remake that block |
| pencil target is not on the slide | use the exact words from `slide-00N.txt` |
| would cover the word / no empty place / LEFT OUT | other target, fewer words, or `until` on an earlier mark |
| already has its own tick | change `tick` to `underline` |
| letters the kit cannot draw | write that text in English letters, no emoji |
| chat box too small / no room for the wait bar | name the box with its words (`"card: ..."`), or take the underline inside the box away |
| card is on screen empty | use `"card: ..."` in `show` |
| round photo covers ... | `move` that part left or up, or `hide_photo` |
| captions cover ... | `move` the lowest text up. The last 50 pixels must stay free |
| a wait, but no "chat" | add `chat` |
| big QR needs a wait | put `[wait 10 seconds]` right after the scan line |
| nothing moves for x seconds | add a reveal or a pencil action there |
| QR cannot be read | sharper QR from the user. Nothing may lie on it |
| wait shorter than planned | run `voice` again, then `prep` and `render` |
| black, or a thin line, at the edges | the slide itself has a black edge, or a clip has black bars. Use another clip or change the slide background |
| loudness | change `music_level`, or the voice file is damaged |
| lengths differ / plan changed | run `prep`, `render`, `check` again |
| the slides are not 16:9 | change the slide size in the PPT |

## 5. Long webinar

Same commands with all slides in one plan. Add voice files as they arrive. Finished parts are kept in `build/parts`, so you can stop and go on, and a change on one slide makes only that slide (and the change to the next one) again.

## What the kit does not do
No lip-sync. No camera video in the round photo (only a still photo). Captions only in English letters. It cannot judge if a voice sounds right: the user must listen.
