# Design Kit: how to use it (for Claude)

This folder gives every webinar PPT the same premium 3D look, in the user's own colours.

1. **Look at `look-reference.jpg` first.** It shows the level of finish to reach: one strong headline, one large 3D object, soft gradient background, clear cards, lots of space. Copy the quality only. Never copy its words, its story or its slide order, and follow the prompt for positions such as the slide number.
2. **Make the kit in the user's colours** (main, accent, problem colour):
   `uv run --no-project --python 3.12 --with pillow --with numpy python make_kit.py OUT_FOLDER 1E4FA8 FF9F1C E0452B`
   No `uv`? `pip install pillow numpy`, then `python make_kit.py ...`. Keep the main colour dark or strong, and the accent bright. Use the same three colours for the cards. For text in the accent colour, use a darker shade on light backgrounds and a paler shade on the problem background, so it always has a contrast of at least 4.5 to 1. Do all this yourself. Never show commands or colour codes to the user.
3. **Backgrounds** (`OUT_FOLDER/backgrounds`): `dark-hero`, `light-hero`, `problem-hero`, `accent-hero` have their glow on the right, behind a big object. `dark-content`, `light-content`, `white-content` are for slides with more text.
4. **Objects** (`OUT_FOLDER/objects`, transparent PNG). One large object per slide, 1.5 to 5 inches wide, never stretched, with `glow_main`, `glow_accent`, `glow_white` or `glow_problem` behind it at 1.6 times its width.

| Object | Good for |
|---|---|
| funnel-losing-leads | leads, enquiries or customers that get lost |
| coin-stack / coins-falling | earning, price, value / money lost |
| moon-night | late nights, worry, rest |
| locked-box / open-box | a secret / the secret opened, the offer |
| gears | system, process, automation |
| phone-messages | follow-up, chat, replies |
| alarm-clock | time, delay, deadline |
| gift-box | bonus |
| light-bulb | idea, clarity |
| hub-connected | everything in one place |
| brick-wall-problem | a block, a doubt |
| shield-trust | safety, refund terms, proof |
| chat-bubbles | question, Q&A, community |

5. If the business needs an object that is not here (a price tag, a key, a house), draw it in the same style: rounded solid shapes, light from the upper left, soft shadow, the same three colours. If it does not look as good as the kit beside it, use a kit object or a simple shape from it instead.
