# Frost Vision Studio brand

The mark is a gauge ring around a frost crystal: the round cooler screen, the
reading it shows, and the cold it stands for. The dot in the ring's gap is the
live indicator.

| File | Use |
|---|---|
| `mark.svg` | App mark at 40 px and larger |
| `mark-small.svg` | Simplified mark for 32 px and smaller |
| `lockup-dark.svg` | Mark and wordmark on dark backgrounds |
| `lockup-light.svg` | Mark and wordmark on light backgrounds |
| `tokens.json` | Colour values used by the app and the artwork |

`python scripts/make_icons.py` renders `assets/icon.png` and `assets/icon.ico`
from the two marks. Do not edit those files by hand.

## Rules

- Keep the brand SVGs free of `<text>`. Builds render them on machines without
  fonts, where text turns into empty boxes. A test enforces this.
- Leave clear space around the mark of at least the width of its ring stroke.
- Do not recolour the ring, stretch the artwork, or place it beside a cooler
  manufacturer's logo in a way that suggests endorsement.

The wordmark outlines come from [Inter](https://github.com/rsms/inter)
(SIL Open Font License 1.1). No font file is included.
