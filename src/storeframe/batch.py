"""Frame a directory of captures laid out the fastlane way: ``<dir>/<locale>/*.png``."""

from __future__ import annotations

import shutil
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from . import banners, platforms, render
from .design import Design


@dataclass
class Report:
    written: list[Path] = field(default_factory=list)
    skipped: list[tuple[Path, str]] = field(default_factory=list)
    missing_locales: list[str] = field(default_factory=list)


def discover_locales(captured: Path) -> list[str]:
    """The folders of ``captured`` that hold captures directly.

    Folders without PNGs are not locales: fastlane trees often keep other things
    next to the locale folders (another app's captures, for example), and taking
    one of those for a locale would empty the output folder of the same name.
    """
    if not captured.is_dir():
        return []
    return sorted(p.name for p in captured.iterdir() if p.is_dir() and any(p.glob("*.png")))


def frame_directory(
    design: Design,
    platform: str,
    captured: str | Path,
    out: str | Path,
    *,
    locales: Iterable[str] | None = None,
    feature_graphic: bool = False,
    clean: bool = True,
    progress: Callable[[Path], None] | None = None,
) -> Report:
    """Frame every capture under ``captured/<locale>/`` into ``out/<locale>/``.

    Without ``locales``, every folder of ``captured`` that holds PNGs is a locale.
    Each locale's output folder is emptied first (``clean``), so a renamed screen
    does not leave a stale picture behind for the upload to find. Files that match
    no screen of the design are skipped and reported.
    """
    captured, out = Path(captured), Path(out)
    platforms.get(platform)
    report = Report()

    if locales is None:
        locales = discover_locales(captured)

    for locale in locales:
        folder = captured / locale
        if not folder.is_dir():
            report.missing_locales.append(locale)
            continue
        target = out / locale
        if clean:
            shutil.rmtree(target, ignore_errors=True)
        target.mkdir(parents=True, exist_ok=True)

        feature_source: Path | None = None
        for path in sorted(folder.glob("*.png")):
            screen = design.match(path.stem)
            if screen is None:
                report.skipped.append((path, "matches no screen of the design"))
                continue
            with Image.open(path) as shot:
                shot = shot.convert("RGB")
                try:
                    where = platforms.detect(platform, path.stem, shot.size)
                except platforms.UnknownShape as error:
                    report.skipped.append((path, str(error)))
                    continue
                picture = render.screenshot(shot, design, screen, kind=where.kind, device=where.device,
                                            locale=locale, canvas_size=where.canvas)
            destination = target / path.name
            picture.save(destination, optimize=True)
            report.written.append(destination)
            if progress:
                progress(destination)
            if (feature_graphic and screen is design.screens[0] and screen.name in path.stem
                    and where.kind == next(iter(platforms.get(platform)))):
                feature_source = path

        if feature_graphic and design.banner:
            # the two-phone banner, when the design has one
            picture = banner_pictures(design, platform, captured, locale, ["featureGraphic"]).get(
                "featureGraphic")
            if picture is None:
                report.skipped.append((folder, "no captures for the feature graphic's screens"))
        elif feature_graphic and feature_source is not None:
            with Image.open(feature_source) as shot:
                picture = render.feature_graphic(shot.convert("RGB"), design, design.screens[0],
                                                 locale=locale)
        else:
            picture = None
        if picture is not None:
            destination = target / f"{platforms.FEATURE_GRAPHIC_NAME}.png"
            picture.save(destination, optimize=True)
            report.written.append(destination)
            if progress:
                progress(destination)

    return report


def find_capture(design: Design, platform: str, folder: Path, name: str) -> Path | None:
    """The phone capture of screen ``name`` in ``folder``: by its name exactly
    (``04-edit`` does not take ``04-edit-lite``), else by one of the screen's
    aliases, so a folder of the free app's captures serves too."""
    try:
        wanted = [name, *(alias for alias in design.screen(name).aliases if alias != name)]
    except KeyError:
        wanted = [name]
    phone = next(iter(platforms.get(platform)))
    for candidate in wanted:
        for path in sorted(folder.glob("*.png"), reverse=True):
            stem = path.stem
            if not (stem == candidate or stem.endswith(("-" + candidate, "_" + candidate))):
                continue
            with Image.open(path) as shot:
                try:
                    if platforms.detect(platform, stem, shot.size).kind == phone:
                        return path
                except platforms.UnknownShape:
                    continue
    return None


def captures_for(design: Design, platform: str, captured: Path, locale: str,
                 names: list[str]) -> list[Image.Image] | None:
    """The captures of ``names`` for a locale, falling back on the fallback locale's."""
    found = []
    for name in names:
        path = None
        for folder in (captured / locale, captured / design.fallback_locale):
            if folder.is_dir():
                path = find_capture(design, platform, folder, name)
                if path:
                    break
        if path is None:
            return None
        with Image.open(path) as shot:
            found.append(shot.convert("RGB"))
    return found


PHONE_DEVICE = {name: next(iter(targets.values())).device for name, targets in platforms.PLATFORMS.items()}


def banner_pictures(design: Design, platform: str, captured: str | Path, locale: str,
                    which: list[str], swap: dict[str, str] | None = None) -> dict[str, Image.Image]:
    """The banners and event pictures named in ``which``, for one locale. A
    picture whose captures are missing is left out."""
    captured = Path(captured)
    swap = swap or {}
    device = PHONE_DEVICE[platform]
    pictures: dict[str, Image.Image] = {}

    def names(section: dict, count: int) -> list[str]:
        listed = section.get("screens") or [screen.name for screen in design.screens[:count]]
        return [swap.get(name, name) for name in listed]

    wanted_banners = [name for name in which if name in banners.FORMATS]
    if wanted_banners:
        shots = captures_for(design, platform, captured, locale, names(design.banner, 2))
        if shots:
            for name in wanted_banners:
                pictures[name] = banners.banner(design, shots, name, device=device, locale=locale)
    wanted_events = [name for name in which if name in banners.DRAWERS]
    if wanted_events:
        listed = names(design.event, 3)
        if len(listed) != 3:
            raise ValueError(f"the event pictures take three screens; event.screens names {len(listed)}")
        shots = captures_for(design, platform, captured, locale, listed)
        if shots:
            for name in wanted_events:
                pictures[name] = banners.DRAWERS[name](design, shots, device=device)
    return pictures


BANNERS = [*banners.FORMATS, *banners.DRAWERS]


def banners_directory(
    design: Design,
    platform: str,
    captured: str | Path,
    out: str | Path,
    *,
    locales: Iterable[str] | None = None,
    which: Iterable[str] | None = None,
    swap: dict[str, str] | None = None,
    progress: Callable[[Path], None] | None = None,
) -> Report:
    """Draw banners and event pictures into ``out/<locale>/``: PNG, except the
    event pictures, which are JPEG. Nothing is emptied first. By default every
    banner, and the event pictures if the design has an ``event`` section."""
    captured, out = Path(captured), Path(out)
    if which is None:
        which = [name for name in BANNERS if name in banners.FORMATS or design.event]
    which = list(which)
    unknown = set(which) - set(BANNERS)
    if unknown:
        raise ValueError(f"unknown banner {', '.join(sorted(unknown))}; one of {', '.join(BANNERS)}")
    report = Report()
    for locale in (list(locales) if locales is not None else discover_locales(captured)):
        pictures = banner_pictures(design, platform, captured, locale, which, swap)
        for name in which:
            if name not in pictures:
                report.skipped.append((captured / locale, f"{name}: captures missing"))
        if not pictures:
            continue
        target = out / locale
        target.mkdir(parents=True, exist_ok=True)
        for name, picture in pictures.items():
            if name in banners.DRAWERS:
                destination = target / f"{name}.jpg"
                picture.save(destination, quality=90, optimize=True, progressive=True)
            else:
                destination = target / f"{name}.png"
                picture.save(destination, optimize=True)
            report.written.append(destination)
            if progress:
                progress(destination)
    return report
