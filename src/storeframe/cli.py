"""Command line: ``storeframe frame``, ``storeframe one``, ``storeframe devices``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, banners, devices, drawings, platforms, render, styles, words
from . import video as videos
from .batch import BANNERS, banners_directory, frame_directory
from .design import Design
from .text import MissingFont


def _warn(design: Design) -> None:
    for problem in words.check(design):
        print(f"warning: {problem}", file=sys.stderr)


def _check(args: argparse.Namespace) -> int:
    design = Design.load(args.design)
    problems = words.check(design)
    for problem in problems:
        print(problem, file=sys.stderr)
    print(f"{args.design}: {len(problems)} problem{'' if len(problems) == 1 else 's'}")
    return 1 if problems else 0


def _frame(args: argparse.Namespace) -> int:
    design = Design.load(args.design)
    _warn(design)
    report = frame_directory(
        design, args.platform, args.captured, args.out,
        locales=args.locale, feature_graphic=args.feature_graphic, clean=not args.keep,
        progress=(lambda path: print(path)) if args.verbose else None,
    )
    for locale in report.missing_locales:
        print(f"{locale}: no captures in {Path(args.captured) / locale}", file=sys.stderr)
    for path, why in report.skipped:
        print(f"skipped {path}: {why}", file=sys.stderr)
    print(f"framed {len(report.written)} pictures into {args.out}")
    return 0 if report.written else 1


def _one(args: argparse.Namespace) -> int:
    from PIL import Image

    design = Design.load(args.design)
    with Image.open(args.capture) as shot:
        shot = shot.convert("RGB")
        if args.feature_graphic:
            picture = render.feature_graphic(shot, design, args.screen, locale=args.locale,
                                             device=args.device or "pixel-pro")
        else:
            where = platforms.detect(args.platform, Path(args.capture).stem, shot.size)
            if args.kind:
                where = platforms.get(args.platform).get(args.kind) or platforms.Target(
                    args.kind, args.device or where.device, where.canvas)
            canvas = tuple(args.canvas) if args.canvas else where.canvas
            picture = render.screenshot(shot, design, args.screen, kind=where.kind,
                                        device=args.device or where.device, locale=args.locale,
                                        canvas_size=canvas)
    picture.save(args.output, optimize=True)
    print(args.output)
    return 0


def _size(value: str) -> tuple[int, int]:
    if value in videos.SIZES:
        return videos.SIZES[value]
    try:
        width, height = (int(part) for part in value.lower().split("x"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not WIDTHxHEIGHT or one of "
                                         f"{', '.join(videos.SIZES)}") from None
    return width, height


def _video(args: argparse.Namespace) -> int:
    design = Design.load(args.design)
    _warn(design)
    targets = platforms.get(args.platform)
    kind = args.kind or next(iter(targets))
    device = None if args.device == "none" else (args.device or (targets[kind].device if kind in targets
                                                               else next(iter(targets.values())).device))
    size = args.size or tuple(design.video.get("size") or ())
    if len(size) != 2:
        raise ValueError("no --size, and the design's video section gives none")
    screens = None
    if args.recording_size is None:
        raise ValueError("--recording-size is needed: the footage is scaled to the screen box, so the box "
                         "takes the recording's shape")
    if args.caption:
        # one overlay, captioned on the command line, styled like a screen of the design
        from .design import DEFAULT_BACKGROUND, Screen, screen_from
        base = design.screen(args.screen) if args.screen else (
            design.screens[0] if design.screens else Screen("caption", DEFAULT_BACKGROUND))
        entry = {"name": args.name or base.name, "background": list(base.background), "chips": base.chips,
                 "drawing": base.drawing, "headline": {args.locale or design.fallback_locale: [args.caption]}}
        screens = [screen_from(entry, design.backgrounds, design.chips)]
    manifest = videos.write(design, args.out, size=size, kind=kind, device=device, locale=args.locale,
                            recording_size=args.recording_size, screens=screens, lite=args.lite,
                            end=not args.no_end, name=args.app_name)
    for beat in manifest["beats"]:
        box = beat["screen"]
        print(f"{Path(args.out) / beat['overlay']}  screen {box['w']}x{box['h']} at {box['x']},{box['y']}")
    for card in ("start", "end"):
        if card in manifest:
            print(Path(args.out) / manifest[card]["image"])
    return 0


def _banners(args: argparse.Namespace) -> int:
    design = Design.load(args.design)
    _warn(design)
    if any("=" not in pair for pair in args.swap or []):
        raise ValueError("--swap takes SCREEN=OTHER, e.g. 04-edit=04-edit-lite")
    swap = dict(pair.split("=", 1) for pair in args.swap or [])
    report = banners_directory(design, args.platform, args.captured, args.out, locales=args.locale,
                               which=args.only, swap=swap,
                               progress=(lambda path: print(path)) if args.verbose else None)
    for path, why in report.skipped:
        print(f"skipped {path}: {why}", file=sys.stderr)
    print(f"drew {len(report.written)} pictures into {args.out}")
    return 0 if report.written else 1


def _devices(args: argparse.Namespace) -> int:
    for device in devices.DEVICES.values():
        print(f"{device.name:16} {device.title}")
    print()
    for name, targets in platforms.PLATFORMS.items():
        for target in targets.values():
            canvas = "x".join(map(str, target.canvas)) if target.canvas else "capture size"
            print(f"{name:8} {target.kind:8} {target.device:16} {canvas}")
    print()
    print("styles:", ", ".join(styles.STYLES))
    print("drawings:", ", ".join(drawings.SCENES))
    print()
    for fmt in banners.FORMATS.values():
        print(f"{fmt.name:18} {fmt.size[0]}x{fmt.size[1]}  {fmt.title}")
    print(f"{'eventCard':18} {banners.EVENT_CARD[0]}x{banners.EVENT_CARD[1]}  App Store In-App Event card (16:9)")
    print(f"{'eventDetail':18} {banners.EVENT_DETAIL[0]}x{banners.EVENT_DETAIL[1]}  "
          "App Store In-App Event details page (9:16)")
    print()
    for name, (width, height) in videos.SIZES.items():
        print(f"video {name:12} {width}x{height}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="storeframe", description="Frame app screenshots for the stores.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    frame = commands.add_parser("frame", help="frame a fastlane-style directory of captures")
    frame.add_argument("design", type=Path, help="the design JSON")
    frame.add_argument("--platform", required=True, choices=sorted(platforms.PLATFORMS))
    frame.add_argument("--captured", required=True, type=Path, help="captures, one folder per locale")
    frame.add_argument("--out", required=True, type=Path, help="framed output, one folder per locale")
    frame.add_argument("--locale", action="append", help="only this locale (repeatable)")
    frame.add_argument("--feature-graphic", action="store_true",
                       help="also draw Play's feature graphic from the first screen's phone capture")
    frame.add_argument("--keep", action="store_true", help="don't empty the output locale folders first")
    frame.add_argument("-v", "--verbose", action="store_true")
    frame.set_defaults(run=_frame)

    one = commands.add_parser("one", help="frame a single capture")
    one.add_argument("design", type=Path)
    one.add_argument("capture", type=Path)
    one.add_argument("output", type=Path)
    one.add_argument("--screen", required=True, help="screen name in the design")
    one.add_argument("--platform", default="android", choices=sorted(platforms.PLATFORMS))
    one.add_argument("--kind", help="layout kind (default: detected from file name / aspect)")
    one.add_argument("--device", choices=sorted(devices.DEVICES), help="device body (default: platform's)")
    one.add_argument("--canvas", type=int, nargs=2, metavar=("W", "H"), help="output size")
    one.add_argument("--locale")
    one.add_argument("--feature-graphic", action="store_true")
    one.set_defaults(run=_one)

    video = commands.add_parser("video", help="overlays for a store video: the frame with the screen left clear")
    video.add_argument("design", type=Path)
    video.add_argument("--out", required=True, type=Path, help="folder for the overlays, end card and video.json")
    video.add_argument("--size", type=_size,
                       help=f"WIDTHxHEIGHT, or one of {', '.join(videos.SIZES)} "
                            "(default: the video section's size)")
    video.add_argument("--platform", default="android", choices=sorted(platforms.PLATFORMS))
    video.add_argument("--kind", help="layout kind (default: the platform's phone)")
    video.add_argument("--device", choices=[*sorted(devices.DEVICES), "none"],
                       help="device body, or none for the footage under a caption band")
    video.add_argument("--recording-size", type=_size, metavar="WxH",
                       help="the recording's size; the screen box takes its shape (required)")
    video.add_argument("--locale")
    video.add_argument("--lite", action="store_true", help="add the end card's pro_line")
    video.add_argument("--no-end", action="store_true", help="no end card")
    video.add_argument("--caption", help="one overlay with this caption, instead of the design's beats")
    video.add_argument("--screen", help="with --caption: the screen whose background and drawing to use")
    video.add_argument("--name", help="with --caption: the overlay's name")
    video.add_argument("--app-name", help="the name on the start and end card, in place of brand.name "
                       "(say for a Pro edition)")
    video.set_defaults(run=_video)

    banner = commands.add_parser("banners", help="feature graphic, App Store banners and In-App Event media")
    banner.add_argument("design", type=Path)
    banner.add_argument("--platform", required=True, choices=sorted(platforms.PLATFORMS))
    banner.add_argument("--captured", required=True, type=Path, help="captures, one folder per locale")
    banner.add_argument("--out", required=True, type=Path, help="output, one folder per locale")
    banner.add_argument("--locale", action="append", help="only this locale (repeatable)")
    banner.add_argument("--only", action="append", choices=BANNERS, help="only this picture (repeatable)")
    banner.add_argument("--swap", action="append", metavar="SCREEN=OTHER",
                        help="use another capture for a screen, e.g. 04-edit=04-edit-lite (repeatable)")
    banner.add_argument("-v", "--verbose", action="store_true")
    banner.set_defaults(run=_banners)

    check = commands.add_parser("check", help="find words the stores turn down (best, free, prices) "
                                              "in the design's text; exits 1 if there are any")
    check.add_argument("design", type=Path)
    check.set_defaults(run=_check)

    listing = commands.add_parser("devices", help="list devices, platforms, styles, drawings and sizes")
    listing.set_defaults(run=_devices)

    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except (MissingFont, ValueError, KeyError, FileNotFoundError) as error:
        print(f"storeframe: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
