"""The design file: one JSON per app describing its gallery.

    {
      "style": "plain" | "arc" | "tabs" | "sketch",
      "font": "Nunito[wght].ttf",          # optional, relative to this file; default bundled Nunito
      "weights": ["Regular", "Bold"],      # optional, per headline line
      "fallback_locale": "en-US",          # optional
      "backgrounds": {"evening": ["#f2a65a", "#c9655b"]},
      "chips": {"odt": "#4bb3e8"},         # tabs style: tab colours
      "options": {},                       # style options, e.g. {"sun": false}
      "layouts": {"phone": {"screen_top": 0.22}},   # optional per-device-kind overrides
      "params": {"phone": {"arc_peak": 0.15}},      # optional per-kind style-parameter overrides
      "screens": [
        {"name": "01-path", "background": "evening",
         "headline": {"en-US": ["See when the sun", "is where."]},
         "chips": ["odt"], "drawing": "city", "aliases": ["01-path-lite"]}
      ],
      "brand": {"name": "Sonnseite", "logo": "icon.png",      # banners and the video's end card
                "line": {"en-US": "Where the sun is, any day."}},
      "banner": {"screens": ["01-path", "03-day"], "background": "evening", "drawing": "city"},
      "event": {"screens": ["01-path", "02-map", "03-day"], "background": "evening"},
      "video": {"beats": [{"name": "01-path", "screen": "01-path", "seconds": 3,
                           "caption": {"en-US": "See the sun"}}],
                "end": {"background": "evening", "seconds": 3,
                        "pro_line": {"en-US": "Some tools need Pro."}}}
    }

The ``frames.json`` files of OpenDocument.ios/.droid and almucantar load
unchanged: ``"arc": true`` means the arc style, a top-level ``chips`` palette
means the tabs style, ``_comment`` is ignored.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .paint import Colour


@dataclass
class Screen:
    name: str
    background: tuple[Colour, Colour]
    headline: dict[str, list[str]] = field(default_factory=dict)
    chips: list[str] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)
    drawing: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def names(self) -> list[str]:
        return [self.name, *self.aliases]


@dataclass
class Design:
    screens: list[Screen]
    style: str = "plain"
    font: str | None = None
    weights: tuple[str, ...] = ("Regular", "Bold")
    fallback_locale: str = "en-US"
    chips: dict[str, str] = field(default_factory=dict)
    options: dict[str, Any] = field(default_factory=dict)
    layouts: dict[str, dict[str, Any]] = field(default_factory=dict)
    params: dict[str, dict[str, Any]] = field(default_factory=dict)
    backgrounds: dict[str, tuple[Colour, Colour]] = field(default_factory=dict)
    brand: dict[str, Any] = field(default_factory=dict)
    banner: dict[str, Any] = field(default_factory=dict)
    event: dict[str, Any] = field(default_factory=dict)
    video: dict[str, Any] = field(default_factory=dict)
    root: Path | None = None
    path: Path | None = None

    @classmethod
    def load(cls, path: str | Path) -> Design:
        path = Path(path)
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")), root=path.parent, path=path)

    @classmethod
    def from_dict(cls, data: dict[str, Any], root: Path | None = None, path: Path | None = None) -> Design:
        data = {k: v for k, v in data.items() if not k.startswith("_")}
        backgrounds = data.get("backgrounds", {})
        palette = data.get("chips", {})

        style = data.get("style")
        if style is None:
            style = "arc" if data.get("arc") else "tabs" if palette else "plain"

        font = data.get("font")
        if font is not None:
            candidate = Path(font)
            if not candidate.is_absolute() and root is not None:
                candidate = root / candidate
            font = str(candidate)

        screens = [screen_from(entry, backgrounds, palette) for entry in data.get("screens", [])]
        for section in ("brand", "banner", "event", "video"):
            if not isinstance(data.get(section, {}), dict):
                raise ValueError(f"{section!r} must be an object")  # noqa: TRY004 (the command line reports ValueError)

        return cls(
            screens=screens,
            style=style,
            font=font,
            weights=tuple(data.get("weights", ("Regular", "Bold"))),
            fallback_locale=data.get("fallback_locale", "en-US"),
            chips=dict(palette),
            options=dict(data.get("options", {})),
            layouts=dict(data.get("layouts", {})),
            params=dict(data.get("params", {})),
            backgrounds={name: tuple(pair) for name, pair in backgrounds.items()},
            brand=dict(data.get("brand", {})),
            banner=dict(data.get("banner", {})),
            event=dict(data.get("event", {})),
            video=dict(data.get("video", {})),
            root=root,
            path=path,
        )

    def background(self, value: str | list | tuple | None, default: tuple[Colour, Colour]) -> tuple:
        """A background given by name or as a colour pair."""
        if value is None:
            return default
        if isinstance(value, str):
            if value not in self.backgrounds:
                raise ValueError(f"no background named {value!r}")
            return self.backgrounds[value]
        return tuple(value)

    def file(self, name: str) -> Path:
        """A path the design names, relative to the design file."""
        candidate = Path(name)
        if not candidate.is_absolute() and self.root is not None:
            candidate = self.root / candidate
        return candidate

    def text(self, by_locale: dict[str, Any] | str | None, locale: str) -> Any:
        """A localized value: that locale, its language, then the fallback locale."""
        if by_locale is None or isinstance(by_locale, (str, list)):
            return by_locale
        if locale in by_locale:
            return by_locale[locale]
        language = locale.replace("_", "-").split("-")[0]
        for key, value in by_locale.items():
            if key == language or key.split("-")[0] == language:
                return value
        return by_locale.get(self.fallback_locale)

    def screen(self, name: str) -> Screen:
        for screen in self.screens:
            if name in screen.names:
                return screen
        raise KeyError(name)

    def match(self, stem: str) -> Screen | None:
        """The screen a capture file belongs to: the longest screen name or alias
        that the file stem ends with (so ``phone-01-path`` and
        ``iPhone 17 Pro Max-01-path`` both match ``01-path``)."""
        best: tuple[int, Screen] | None = None
        for screen in self.screens:
            for name in screen.names:
                matches = stem == name or stem.endswith(("-" + name, "_" + name))
                if matches and (best is None or len(name) > best[0]):
                    best = (len(name), screen)
        return best[1] if best else None

    def order(self, screen: Screen) -> int:
        return self.screens.index(screen)

    def lines(self, screen: Screen, locale: str) -> list[str]:
        """The headline in that locale, falling back on its language, then the fallback locale."""
        return self.text(screen.headline, locale) or []


DEFAULT_BACKGROUND = ("#5b9be0", "#3a6fb8")


def screen_from(entry: dict[str, Any], backgrounds: dict[str, Any], palette: dict[str, str]) -> Screen:
    background = entry.get("background", DEFAULT_BACKGROUND)
    if isinstance(background, str):
        if background not in backgrounds:
            raise ValueError(f"screen {entry['name']}: no background named {background!r}")
        background = backgrounds[background]
    chips = list(entry.get("chips", []))
    missing = [name for name in chips if name not in palette]
    if missing:
        raise ValueError(f"screen {entry['name']}: no chip colour for {', '.join(missing)}")
    drawing = entry.get("drawing")
    if drawing is not None:
        from .drawings import SCENES
        if drawing not in SCENES:
            raise ValueError(f"screen {entry['name']}: unknown drawing {drawing!r}; one of {', '.join(SCENES)}")
    known = {"name", "background", "headline", "chips", "aliases", "drawing"}
    return Screen(
        name=entry["name"],
        background=tuple(background),
        headline={locale: [lines] if isinstance(lines, str) else list(lines)
                  for locale, lines in entry.get("headline", {}).items()},
        chips=chips,
        aliases=list(entry.get("aliases", [])),
        drawing=drawing,
        extra={k: v for k, v in entry.items() if k not in known},
    )
