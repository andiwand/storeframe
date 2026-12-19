# storeframe

[![CI](https://github.com/andiwand/storeframe/actions/workflows/publish.yml/badge.svg)](https://github.com/andiwand/storeframe/actions/workflows/publish.yml)
[![PyPI](https://img.shields.io/pypi/v/storeframe.svg)](https://pypi.org/project/storeframe/)
[![Python](https://img.shields.io/pypi/pyversions/storeframe.svg)](https://pypi.org/project/storeframe/)
[![License: MIT](https://img.shields.io/badge/License-MIT-brightgreen.svg)](LICENSE)

Turn raw app captures into App Store and Google Play screenshots.

`storeframe` puts each capture inside a **drawn** device (a Pixel, Pixel Tablet,
iPhone or iPad, with no mockup images involved) on a gradient background, sets a
localized two-line headline above it, and can run a decoration across the whole
gallery so the pictures read as one strip when swiped. It works on fastlane's
folder layout, so it slots in between `snapshot`/`screengrab` and `deliver`/`supply`.

From the same captures and design file it also draws the store's banners (Play's
feature graphic, the App Store's product page header and search result image)
and In-App Event media, and the frames around a store video.

![Sonnseite: the arc style, one dashed sun path across the whole gallery](https://raw.githubusercontent.com/andiwand/storeframe/main/docs/arc.jpg)

It was built for the store listings of
[OpenDocument Reader](https://opendocument.app/) and the
[almucantar](https://github.com/andiwand/almucantar) apps, and replaces the
framing scripts they used to carry.

## Install

```sh
pip install storeframe
# or run it without installing
uvx storeframe devices
pipx run storeframe devices
```

Requires Python 3.10 or newer and Pillow (installed with it).

## Command line

```sh
# a fastlane-style tree: captures/<locale>/*.png -> framed/<locale>/*.png
storeframe frame design.json --platform android --captured fastlane/screenshots --out fastlane/framed
storeframe frame design.json --platform ios     --captured fastlane/screenshots --out fastlane/framed --locale en-US

# also draw Play's 1024x500 feature graphic from the first screen's phone capture
storeframe frame design.json --platform android --captured ... --out ... --feature-graphic

# a single picture
storeframe one design.json capture.png framed.png --screen 01-path --platform ios

# banners and In-App Event media, one folder per locale
storeframe banners design.json --platform ios --captured fastlane/screenshots --out fastlane/banners
storeframe banners design.json --platform android ... --only featureGraphic --swap 04-edit=04-edit-lite

# overlays for a store video, one per beat of the design's "video" section
storeframe video design.json --size play   --platform android --recording-size 720x1600 --out video/
storeframe video design.json --size iphone --platform ios --device none --recording-size 1320x2868 --out preview/

storeframe check design.json   # "best", "free" or a price in any headline, caption or line? exits 1
storeframe devices             # the devices, platforms, styles, drawings and sizes there are
```

`frame`, `banners` and `video` warn about the same words. Both stores turn
down "best", "#1", "free" and prices in store pictures; the check knows them in
the stores' main languages.

Each locale folder of the output is emptied first, so a renamed screen never
leaves a stale picture behind for the upload to find. Without `--locale`
(repeatable), every folder that holds PNGs is a locale; other folders, such as
another app's captures, are left alone.

## Styles

**`tabs`**: the device off-centre, coloured tabs running off the left edge, and a
dashed line that crosses every picture. Each picture picks the line up at the
height where the previous one left it.

![OpenDocument Reader: the tabs style](https://raw.githubusercontent.com/andiwand/storeframe/main/docs/tabs.jpg)

**`arc`**: a dashed parabola spanning the whole gallery, with the sun rising in the
first picture and the moon up in the last (see the top of this page).

**`sketch`**: the `tabs` layout with thin line drawings in place of the dashed
lines: a city, sound waves, a page and pencil, in a lighter shade of each
picture's background.

![OpenDocument Reader: the sketch style](https://raw.githubusercontent.com/andiwand/storeframe/main/docs/sketch.jpg)

**`plain`**: the device centred, headline above, nothing else.

### Line drawings

A screen's `drawing` key puts a line drawing behind its device, in any style:

| Drawing | | Drawing | |
|---|---|---|---|
| `city` | houses and towers on a ground line | `pdf` | a page marked with a highlighter |
| `sound` | sound waves either side, a loudspeaker | `office` | a fan of pages |
| `edit` | a page with a pencil | `search` | a magnifier and a page |
| `new` | a blank page with a plus | `settings` | a cog |
| `sheet` | a grid with a cell picked out | `dark` | a crescent moon and stars |

The drawings are drawn in code rather than read from SVG files, so `storeframe`
keeps Pillow as its only dependency. `storeframe.drawings` has the motifs
(`skyline`, `page`, `speaker`, `waveform`, `moon`...) for drawings of your own.

## Devices and platforms

![iPhone Pro Max, iPad Pro 13-inch, iPhone with the tabs style, Pixel Tablet](https://raw.githubusercontent.com/andiwand/storeframe/main/docs/devices.jpg)

| Platform | Kind | Device | Output size |
|---|---|---|---|
| `android` | `phone` | `pixel-pro` | 1440×2560 (Play refuses anything longer than 2:1) |
| `android` | `tablet` | `pixel-tablet` | 1600×2560 |
| `ios` | `iphone` | `iphone-pro-max` | the capture's size (the App Store wants the device's) |
| `ios` | `ipad` | `ipad-pro-13` | the capture's size |

A capture named `<kind>-<screen>.png` (`phone-01-path.png`) says which kind it
is. Anything else, such as fastlane snapshot's `iPhone 17 Pro Max-01-path.png`,
is matched to the device with the closest aspect ratio, and skipped (with a
note in the report) if no device of the platform is within 5% of its shape, so
a device storeframe does not draw yet, such as the iPhone Duo, is never framed
as an iPad. The screen is the one whose name (or alias) the file name ends with.

The devices are drawn from their real proportions: bezel width, how much of it is
black glass versus metal, corner shape (near-circular on a Pixel, a continuous
curve on an iPhone), punch hole or Dynamic Island, keys and SIM tray. Every
measure is a fraction of the screen, so a device looks the same at any size.

## Banners and In-App Events

![The Play feature graphic, the App Store search result image and an In-App Event card](https://raw.githubusercontent.com/andiwand/storeframe/main/docs/banners.jpg)

`storeframe banners` draws one composition (two phones, the logo, the app's
name and one line) at each size a store takes, with the key art inside the
format's safe area and the background and drawing running to the edges:

| Name | Size | Safe area | |
|---|---|---|---|
| `featureGraphic` | 1024×500 | the whole, less a margin | Google Play; also the video's cover |
| `productPageHeader` | 3840×1646 (21:9) | 1646×661 at 1097, 493 | App Store, iOS 27 and later |
| `searchResult` | 3840×2560 (3:2) | 2168×1030 at 836, 765 | App Store |
| `universal` | 5244×2950 (16:9) | 1402×962 at 1921, 660 | App Store, serves both places |
| `eventCard` | 3840×2160 (16:9) | lower part left clear | In-App Event card, JPEG |
| `eventDetail` | 2160×3840 (9:16) | lower part left clear | In-App Event details page, JPEG |

The sizes are from Apple's [creative asset specifications](https://developer.apple.com/help/app-store-connect/reference/app-information/creative-assets-specifications)
and Play Console Help, as of December 2026. Every picture is RGB with no alpha.
In-App Event media take no text, logos, borders or gradients, so the event
pictures are three phones (one in the details page) on a flat colour with line
drawings behind.

The event pictures are drawn when the design has an `event` section (or when
asked for with `--only`). A screen's capture is found by its name, else by one
of its aliases, so a folder of the free app's captures works as it is; `--swap
04-edit=04-edit-lite` picks the free app's capture where both are present.

`frame --feature-graphic` draws the banner when the design has a `banner`
section, and the 0.1 one-phone layout otherwise.

![The 0.1 feature graphic](https://raw.githubusercontent.com/andiwand/storeframe/main/docs/feature-graphic.jpg)

## Store videos

`storeframe video` draws, for each beat of the design's `video` section, the
picture around the footage: background, drawing, the beat's caption in the
headline's place and the device, with the device's screen left transparent
(rounded corners, punch hole and Dynamic Island included). No capture is
needed, but the recording's size is (`--recording-size`): the screen box takes
its shape, so the footage is scaled without stretching. `video.json` gives each
beat's screen box, on even pixels, and an ffmpeg filter that scales the
recording into it:

```sh
storeframe video design.json --size play --platform android --recording-size 720x1600 --out video/
ffmpeg -i clip-01-home.mp4 -i video/overlay-01-home.png \
       -filter_complex "$(jq -r '.beats[0].ffmpeg_filter' video/video.json)" -r 30 beat-01.mp4
```

| `--size` | | |
|---|---|---|
| `play` | 1080×1920 | YouTube, for Play's preview video |
| `iphone` | 886×1920 | App Store app preview, iPhone 6.9" |
| `ipad` | 1200×1600 | App Store app preview, iPad 13" |

`--device none` leaves out the device: the footage fills the canvas below a
caption band, with rounded corners, for app previews that should show the app
and nothing drawn around it. `end.png` is the closing card (logo, name, a line,
and with `--lite` the design's `pro_line`). `--caption "..." --screen 04-edit`
draws one overlay without a `video` section.

## The design file

One JSON file per app describes its gallery:

```json
{
  "style": "arc",
  "backgrounds": { "evening": ["#f2a65a", "#c9655b"], "night": ["#25365e", "#0b1429"] },
  "screens": [
    {
      "name": "01-path",
      "background": "evening",
      "headline": { "en-US": ["See when the sun", "is where."], "de-DE": ["Sieh, wann die Sonne", "wo steht."] }
    },
    {
      "name": "04-moon",
      "background": "night",
      "headline": { "en-US": ["And at night,", "the moon."] },
      "aliases": ["04-moon-lite"]
    }
  ]
}
```

| Key | |
|---|---|
| `style` | `plain`, `arc`, `tabs` or `sketch` |
| `backgrounds` | named top/bottom gradient colours; a screen may also give a pair inline |
| `screens` | in store order; `headline` per locale, one string per line (the first line light, the rest bold) |
| `chips` | `tabs` style: tab colours by name at the top level, and a list of tab names on each screen |
| `font`, `weights` | a font file relative to the design, and the named weights per line; the bundled Nunito by default |
| `fallback_locale` | used when a locale has no headline (`de-AT` tries `de` first); `en-US` by default |
| `layouts`, `params` | per-kind overrides (`phone`, `tablet`, `iphone`, `ipad`, `feature`) of where things sit and of the style's numbers |
| `options` | style switches, e.g. `{"moon": false}` for `arc` |
| `drawing` | on a screen: the line drawing behind its device (see above) |
| `brand` | `name`, `logo` (a file relative to the design; a square icon gets rounded corners) and `line` per locale, for the banners and the end card |
| `banner` | `screens` (two: the phone behind, the phone in front), `background`, `drawing`, `line` |
| `event` | `screens` (three: left, middle, right) and `background`; the first colour of the pair is used, flat |
| `video` | `beats`: `name`, `caption` per locale, `seconds`, and `screen` to take its background, chips and drawing from (or its own); `end`: `background`, `drawing`, `line`, `pro_line`, and `pro_size` (of the width, 0.048), `pro_weight`, `pro_opacity` for it; `start`: `seconds`, for a start card (`--app-name` puts another name than `brand.name` on both cards) (the end card without `pro_line`, written as `start.png`); `weights` for the captions (`["Bold"]` by default) |

Hindi, Greek, Japanese, Korean and Chinese headlines are set in a system font: Noto
(`fonts-noto-core`, `fonts-noto-cjk`) on Linux and the system fonts on macOS. Latin words
in a Hindi headline keep the design's font, since the Hindi one has no Latin letters.
Chinese is set in Traditional letterforms for `zh-Hant`, `zh-TW`, `zh-HK` and `zh-MO`,
and in Simplified ones otherwise. Without one, framing stops with an error instead of drawing empty boxes in place of the text.

## Python

```python
from PIL import Image
import storeframe

design = storeframe.Design.load("design.json")

picture = storeframe.screenshot(
    Image.open("phone-01-path.png"), design, "01-path",
    kind="phone", device="pixel-pro", locale="de-DE", canvas_size=(1440, 2560),
)
picture.save("framed.png")

report = storeframe.frame_directory(design, "ios", "fastlane/screenshots", "fastlane/framed")

banner = storeframe.banners.banner(design, [home, edit], "searchResult", device="iphone-pro-max")
storeframe.video.write(design, "video/", size=(886, 1920), kind="iphone", device=None)
```

## Development

```sh
uv venv && uv pip install -e '.[dev]'
.venv/bin/pytest
.venv/bin/ruff check src tests
```

Releases are published to PyPI by GitHub Actions when a GitHub release is
created; the tag has to match `__version__` in `src/storeframe/__init__.py`.

## License

MIT. The bundled Nunito font is under the SIL Open Font License 1.1
(`src/storeframe/fonts/OFL.txt`). The sample pictures show
[Sonnseite](https://github.com/andiwand/almucantar) and
[OpenDocument Reader](https://opendocument.app/).
