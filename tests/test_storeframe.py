from pathlib import Path

import pytest
from PIL import Image

import storeframe
from storeframe import cli, devices, platforms
from storeframe.design import Design

SCREENS = [
    {"name": "01-home", "background": "day", "chips": ["odt"], "drawing": "city",
     "headline": {"en-US": ["First line", "second line."], "de-DE": ["Erste Zeile", "zweite Zeile."]}},
    {"name": "02-detail", "background": "night", "chips": [], "aliases": ["02-detail-lite"], "drawing": "sound",
     "headline": {"en-US": ["Another", "screen."]}},
]


def design(style: str, **extra) -> Design:
    return Design.from_dict({
        "style": style,
        "backgrounds": {"day": ["#5b9be0", "#3a6fb8"], "night": ["#25365e", "#0b1429"]},
        "chips": {"odt": "#4bb3e8"},
        "screens": SCREENS,
        **extra,
    })


def capture(size=(1344 // 4, 2992 // 4)) -> Image.Image:
    return Image.new("RGB", size, "#e0e0e0")


@pytest.mark.parametrize("style", ["plain", "arc", "tabs", "sketch"])
@pytest.mark.parametrize("kind,device,canvas", [
    ("phone", "pixel-pro", (360, 640)),
    ("tablet", "pixel-tablet", (400, 640)),
    ("iphone", "iphone-pro-max", None),
    ("ipad", "ipad-pro-13", None),
])
def test_screenshot_every_style_and_device(style, kind, device, canvas):
    shot = capture((round(devices.DEVICES[device].aspect * 700), 700))
    for screen in ("01-home", "02-detail"):
        out = storeframe.screenshot(shot, design(style), screen, kind=kind, device=device,
                                    canvas_size=canvas)
        assert out.mode == "RGB"
        assert out.size == (canvas or shot.size)


def test_feature_graphic_size():
    out = storeframe.feature_graphic(capture(), design("tabs"), "01-home")
    assert out.size == platforms.FEATURE_GRAPHIC


def test_device_fits_inside_canvas():
    layout = storeframe.Layout(screen_top=0.2, screen_width=0.9, foot=0.05)
    for device in devices.DEVICES.values():
        placed = devices.place((1000, 1600), (round(device.aspect * 1000), 1000), device, layout)
        assert placed.body[3] <= 1600 * (1 - 0.05) + 1e-6
        assert placed.body[0] >= 0 and placed.body[2] <= 1000


def test_legacy_design_files_pick_their_style():
    base = {"backgrounds": {"a": ["#000", "#111"]}, "screens": []}
    assert Design.from_dict({**base, "arc": True}).style == "arc"
    assert Design.from_dict({**base, "chips": {"odt": "#fff"}}).style == "tabs"
    assert Design.from_dict(base).style == "plain"
    assert Design.from_dict({**base, "_comment": ["x"], "style": "arc"}).style == "arc"


def test_unknown_background_or_chip_is_an_error():
    with pytest.raises(ValueError):
        Design.from_dict({"screens": [{"name": "x", "background": "nope"}]})
    with pytest.raises(ValueError):
        Design.from_dict({"screens": [{"name": "x", "background": ["#000", "#000"], "chips": ["odt"]}]})


def test_screen_matching():
    d = design("plain")
    assert d.match("phone-01-home").name == "01-home"
    assert d.match("iPhone 17 Pro Max-01-home").name == "01-home"
    assert d.match("phone-02-detail-lite").name == "02-detail"
    assert d.match("phone-03-other") is None
    assert d.match("phone-101-home") is None


def test_headline_locale_fallback():
    d = design("plain")
    home = d.screen("01-home")
    assert d.lines(home, "de-DE")[0] == "Erste Zeile"
    assert d.lines(home, "de-AT")[0] == "Erste Zeile"
    assert d.lines(home, "fr-FR")[0] == "First line"


def test_detect_kind():
    assert platforms.detect("android", "tablet-01-home", (10, 10)).kind == "tablet"
    assert platforms.detect("ios", "iPhone 17 Pro Max-01", (1320, 2868)).kind == "iphone"
    assert platforms.detect("ios", "iPad Pro 13-inch (M5)-01", (2064, 2752)).kind == "ipad"


def test_layout_overrides():
    d = design("plain", layouts={"phone": {"screen_top": 0.3}})
    with pytest.raises(ValueError):
        storeframe.Layout().updated({"nonsense": 1})
    from storeframe import render, styles
    layout, _ = render.resolve(d, styles.get("plain"), "phone")
    assert layout.screen_top == 0.3


def test_frame_directory(tmp_path: Path):
    captured = tmp_path / "captured" / "en-US"
    captured.mkdir(parents=True)
    capture().save(captured / "phone-01-home.png")
    capture().save(captured / "phone-02-detail.png")
    capture().save(captured / "phone-99-unknown.png")
    out = tmp_path / "framed"
    (out / "en-US").mkdir(parents=True)
    (out / "en-US" / "stale.png").write_bytes(b"")

    report = storeframe.frame_directory(design("tabs"), "android", tmp_path / "captured", out,
                                        feature_graphic=True)
    names = sorted(p.name for p in (out / "en-US").iterdir())
    assert names == ["featureGraphic.png", "phone-01-home.png", "phone-02-detail.png"]
    assert len(report.skipped) == 1
    with Image.open(out / "en-US" / "phone-01-home.png") as picture:
        assert picture.size == (1440, 2560)


def test_cli(tmp_path: Path, capsys):
    import json
    spec = tmp_path / "design.json"
    spec.write_text(json.dumps({"backgrounds": {"day": ["#5b9be0", "#3a6fb8"],
                                                "night": ["#000", "#111"]},
                                "chips": {"odt": "#4bb3e8"}, "screens": SCREENS, "arc": True}))
    source = tmp_path / "shot.png"
    capture((330, 717)).save(source)
    target = tmp_path / "out.png"
    assert cli.main(["one", str(spec), str(source), str(target), "--screen", "01-home",
                     "--platform", "ios"]) == 0
    assert Image.open(target).size == (330, 717)
    assert cli.main(["devices"]) == 0
    assert cli.main(["one", str(spec), str(source), str(target), "--screen", "missing"]) == 2


def test_folders_without_captures_are_not_locales(tmp_path: Path):
    # another app's captures nest beside the locale folders, as in almucantar
    captured = tmp_path / "captured"
    (captured / "en-US").mkdir(parents=True)
    capture().save(captured / "en-US" / "phone-01-home.png")
    (captured / "otherapp" / "en-US").mkdir(parents=True)
    capture().save(captured / "otherapp" / "en-US" / "phone-01-home.png")
    out = tmp_path / "framed"
    kept = out / "otherapp" / "en-US" / "framed-before.png"
    kept.parent.mkdir(parents=True)
    kept.write_bytes(b"")

    report = storeframe.frame_directory(design("plain"), "android", captured, out)
    assert [p.relative_to(out).as_posix() for p in report.written] == ["en-US/phone-01-home.png"]
    assert kept.exists()


# -- 0.2: drawings, video, banners ------------------------------------------------

from storeframe import banners, drawings, text
from storeframe import video as videos

BRAND = {"name": "Example Reader", "line": {"en-US": "Read anything.", "de-DE": "Lies alles."}}
VIDEO = {
    "beats": [
        {"name": "01-open", "screen": "01-home", "seconds": 3, "caption": {"en-US": "Open anything"}},
        {"name": "02-listen", "screen": "02-detail", "drawing": "sound", "caption": {"en-US": "Listen"}},
    ],
    "end": {"background": "day", "drawing": "city", "pro_line": {"en-US": "Some tools need Pro."}},
}


def full_design(style: str = "sketch", video=None, **extra) -> Design:
    return design(style, brand=BRAND, video=video or VIDEO,
                  banner={"screens": ["01-home", "02-detail"], "background": "day"},
                  event={"screens": ["01-home", "02-detail", "01-home"], "background": "night"}, **extra)


@pytest.mark.parametrize("name", sorted(drawings.SCENES))
def test_every_drawing_draws(name):
    canvas = Image.new("RGBA", (360, 640), "#3a6fb8")
    drawings.draw(canvas, name, (110, 120, 330, 620))
    assert canvas.getextrema()[0][1] > 0x3a     # something lighter than the background


def test_unknown_drawing_is_an_error():
    with pytest.raises(ValueError, match="unknown drawing"):
        Design.from_dict({"screens": [{"name": "x", "drawing": "volcano"}]})


def test_device_without_capture_has_a_screen_mask():
    canvas = Image.new("RGBA", (400, 800), "white")
    layout = storeframe.Layout(screen_top=0.1, screen_width=0.7, foot=0.05)
    placed = devices.draw(canvas, None, "iphone-pro-max", layout)
    mask = devices.screen_mask(canvas.size, "iphone-pro-max", placed.screen)
    x0, y0, x1, y1 = placed.screen
    assert mask.getpixel((round((x0 + x1) / 2), round((y0 + y1) / 2))) == 255
    assert mask.getpixel((round(x0) + 1, round(y0) + 1)) == 0                    # the rounded corner
    assert mask.getpixel((round((x0 + x1) / 2), round(y0 + (x1 - x0) * 0.07))) == 0   # the island


@pytest.mark.parametrize("device,size", [("pixel-pro", (1080, 1920)), ("iphone-pro-max", (886, 1920)),
                                         (None, (886, 1920)), (None, (1200, 1600))])
def test_video_overlays(tmp_path: Path, device, size):
    import json
    manifest = videos.write(full_design(), tmp_path, size=size, kind="phone", device=device,
                            recording_size=(720, 1600), lite=True)
    assert [b["name"] for b in manifest["beats"]] == ["01-open", "02-listen"]
    assert json.loads((tmp_path / "video.json").read_text()) == manifest
    for beat in manifest["beats"]:
        box = beat["screen"]
        assert all(value % 2 == 0 for value in box.values())
        assert box["x"] + box["w"] <= size[0] and box["y"] + box["h"] <= size[1]
        assert f"scale={box['w']}:{box['h']}" in beat["ffmpeg_filter"]
        with Image.open(tmp_path / beat["overlay"]) as overlay:
            assert overlay.mode == "RGBA" and overlay.size == size
            middle = (box["x"] + box["w"] // 2, box["y"] + box["h"] // 2)
            assert overlay.getpixel(middle)[3] == 0                       # the footage shows here
            assert overlay.getpixel((2, size[1] - 3))[3] == 255           # and not here
    with Image.open(tmp_path / "end.png") as end:
        assert end.mode == "RGB" and end.size == size


def test_video_start_card_and_quiet_pro_line(tmp_path: Path):
    from PIL import ImageChops
    video = {**VIDEO, "start": {"seconds": 1.2},
             "end": {**VIDEO["end"], "pro_size": 0.032, "pro_weight": "Light", "pro_opacity": 0.75}}
    made = full_design(video=video)
    manifest = videos.write(made, tmp_path, size=(1080, 1920), kind="phone", device=None,
                            recording_size=(720, 1600), lite=True)
    assert manifest["start"] == {"image": "start.png", "seconds": 1.2}
    with Image.open(tmp_path / "start.png") as start, Image.open(tmp_path / "end.png") as end:
        assert start.size == end.size and start.mode == "RGB"
        assert ImageChops.difference(start, end).getbbox() is not None      # only the end has the Pro line
    plain = videos.end_card(made, size=(1080, 1920), locale="en-US")
    assert ImageChops.difference(plain, Image.open(tmp_path / "start.png")).getbbox() is None
    # a line at 0.75 opacity is fainter than one at full, on RGB and RGBA alike
    for mode in ("RGB", "RGBA"):
        peaks = []
        for opacity in (1.0, 0.75):
            canvas = Image.new(mode, (400, 100), "black")
            text.line(canvas, "Pro", 200, 10, 60, 380, opacity=opacity)
            peaks.append(max(canvas.convert("L").getdata()))
        assert peaks[0] == 255 and 180 < peaks[1] < 200


def test_video_app_name_on_both_cards(tmp_path: Path):
    from PIL import ImageChops
    made = full_design(video={**VIDEO, "start": {"seconds": 1}})
    videos.write(made, tmp_path / "a", size=(886, 1920), kind="phone", device=None, recording_size=(720, 1600))
    videos.write(made, tmp_path / "b", size=(886, 1920), kind="phone", device=None, recording_size=(720, 1600),
                 name="Example Reader Pro")
    for card in ("start.png", "end.png"):
        with Image.open(tmp_path / "a" / card) as plain, Image.open(tmp_path / "b" / card) as pro:
            assert ImageChops.difference(plain, pro).getbbox() is not None
    named = videos.end_card(made, size=(886, 1920), locale="en-US", name="Example Reader Pro")
    assert ImageChops.difference(named, Image.open(tmp_path / "b" / "end.png")).getbbox() is None


def test_video_beat_takes_its_screen_and_overrides():
    beats = videos.beats(full_design())
    assert beats[0].background == full_design().screen("01-home").background
    assert beats[0].drawing == "city" and beats[1].drawing == "sound"
    assert beats[0].headline == {"en-US": ["Open anything"]}
    assert beats[0].extra["seconds"] == 3


def test_video_needs_beats():
    with pytest.raises(ValueError, match="no video beats"):
        videos.beats(design("plain"))


def test_video_cli_single_caption(tmp_path: Path):
    import json
    spec = tmp_path / "design.json"
    spec.write_text(json.dumps({"backgrounds": {"day": ["#5b9be0", "#3a6fb8"], "night": ["#000", "#111"]},
                                "chips": {"odt": "#4bb3e8"}, "screens": SCREENS, "style": "sketch"}))
    assert cli.main(["video", str(spec), "--size", "iphone", "--platform", "ios", "--device", "none",
                     "--recording-size", "1320x2868", "--caption", "Hello", "--screen", "02-detail",
                     "--out", str(tmp_path / "v")]) == 0
    manifest = json.loads((tmp_path / "v" / "video.json").read_text())
    assert manifest["beats"][0]["name"] == "02-detail" and manifest["beats"][0]["caption"] == ["Hello"]
    assert not (tmp_path / "v" / "end.png").exists()
    # without the recording's shape the footage would be stretched
    assert cli.main(["video", str(spec), "--size", "play", "--caption", "Hi", "--out", str(tmp_path / "w")]) == 2


@pytest.mark.parametrize("name", sorted(banners.FORMATS))
def test_banner_formats(name):
    fmt = banners.FORMATS[name]
    shot = capture()
    out = banners.banner(full_design(), [shot, shot], name, locale="de-DE")
    assert out.mode == "RGB" and out.size == fmt.size
    x0, y0, x1, y1 = fmt.safe
    assert 0 <= x0 < x1 <= fmt.size[0] and 0 <= y0 < y1 <= fmt.size[1]


def test_banner_safe_areas_match_apple():
    assert banners.FORMATS["productPageHeader"].safe == (1097, 493, 2743, 1154)
    assert banners.FORMATS["searchResult"].safe == (836, 765, 3004, 1795)
    assert banners.FORMATS["universal"].safe == (1921, 660, 3323, 1622)


def test_event_media_are_flat():
    shot = capture((1320 // 4, 2868 // 4))
    card = banners.event_card(full_design(), [shot, shot, shot])
    detail = banners.event_detail(full_design(), [shot, shot, shot])
    assert card.size == banners.EVENT_CARD and detail.size == banners.EVENT_DETAIL
    for picture in (card, detail):
        assert picture.mode == "RGB"
        # no gradient: both bottom corners are the same flat colour as the top
        assert picture.getpixel((1, 1)) == picture.getpixel((1, picture.height - 2))


def test_banners_directory_and_swap(tmp_path: Path):
    captured = tmp_path / "captured"
    (captured / "en-US").mkdir(parents=True)
    (captured / "de-DE").mkdir(parents=True)
    capture().save(captured / "en-US" / "phone-01-home.png")
    capture().save(captured / "en-US" / "phone-02-detail.png")
    capture().save(captured / "en-US" / "phone-02-detail-lite.png")
    capture().save(captured / "de-DE" / "phone-01-home.png")     # the rest from en-US
    report = storeframe.banners_directory(full_design(), "android", captured, tmp_path / "out",
                                          swap={"02-detail": "02-detail-lite"})
    names = sorted(p.relative_to(tmp_path / "out").as_posix() for p in report.written)
    assert "de-DE/featureGraphic.png" in names and "en-US/eventDetail.jpg" in names
    assert len(names) == 12 and not report.skipped
    from storeframe.batch import find_capture
    folder = captured / "en-US"
    assert find_capture(full_design(), "android", folder, "02-detail").name == "phone-02-detail.png"


def test_frame_draws_the_banner_feature_graphic(tmp_path: Path):
    captured = tmp_path / "captured" / "en-US"
    captured.mkdir(parents=True)
    capture().save(captured / "phone-01-home.png")
    capture().save(captured / "phone-02-detail.png")
    report = storeframe.frame_directory(full_design(), "android", tmp_path / "captured", tmp_path / "out",
                                        feature_graphic=True)
    assert any(p.name == "featureGraphic.png" for p in report.written)


def test_logo_gets_round_corners(tmp_path: Path):
    from storeframe import logo
    Image.new("RGB", (100, 100), "red").save(tmp_path / "icon.png")
    d = design("plain", brand={"logo": "icon.png"})
    d.root = tmp_path
    mark = logo.load(d)
    assert mark.getpixel((0, 0))[3] == 0 and mark.getpixel((50, 50))[3] == 255


def test_banners_without_event_section_skip_the_event(tmp_path: Path):
    captured = tmp_path / "captured" / "en-US"
    captured.mkdir(parents=True)
    capture().save(captured / "phone-01-home.png")
    capture().save(captured / "phone-02-detail.png")
    d = design("sketch", brand=BRAND)                  # two screens, no event section
    report = storeframe.banners_directory(d, "android", tmp_path / "captured", tmp_path / "out")
    assert sorted(p.stem for p in report.written) == sorted(banners.FORMATS)
    with pytest.raises(ValueError, match="three screens"):
        storeframe.banners_directory(d, "android", tmp_path / "captured", tmp_path / "out",
                                     which=["eventCard"])


def test_find_capture_wants_a_phone_and_knows_aliases(tmp_path: Path):
    from storeframe.batch import captures_for, find_capture
    de, en = tmp_path / "de-DE", tmp_path / "en-US"
    de.mkdir()
    en.mkdir()
    capture((1600 // 4, 2560 // 4)).save(de / "tablet-01-home.png")
    capture().save(en / "phone-01-home.png")
    assert find_capture(design("plain"), "android", de, "01-home") is None
    assert len(captures_for(design("plain"), "android", tmp_path, "de-DE", ["01-home"])) == 1
    capture().save(de / "phone-02-detail-lite.png")            # a folder of the free app's captures
    assert find_capture(design("plain"), "android", de, "02-detail").name == "phone-02-detail-lite.png"
    capture().save(de / "phone-02-detail.png")                 # the screen's own name wins
    assert find_capture(design("plain"), "android", de, "02-detail").name == "phone-02-detail.png"


def test_bare_hole_stays_inside_its_box(tmp_path: Path):
    made = videos.overlay(full_design(), videos.beats(full_design())[0], size=(1080, 1920), kind="phone",
                          device=None, locale="en-US", recording_size=(720, 1600))
    x, y, w, h = made.screen
    middle = y + h // 2
    assert made.image.getpixel((x - 1, middle))[3] == 255 and made.image.getpixel((x + w, middle))[3] == 255


def test_duo_shapes_are_refused_not_framed_as_ipads(tmp_path: Path):
    for size in ((1398, 2034), (2007, 2853)):
        with pytest.raises(platforms.UnknownShape):
            platforms.detect("ios", "iPhone Duo-01-home", size)
    assert platforms.detect("ios", "iPhone 16 Plus-01-home", (1290, 2796)).kind == "iphone"
    assert platforms.detect("android", "x-01-home", (1200, 2000)).kind == "tablet"
    assert platforms.detect("ios", "ipad-01-home", (1398, 2034)).kind == "ipad"   # named: framed anyway
    captured = tmp_path / "captured" / "en-US"
    captured.mkdir(parents=True)
    capture((1398 // 4, 2034 // 4)).save(captured / "iPhone Duo-01-home.png")
    capture((1320 // 4, 2868 // 4)).save(captured / "iPhone 17 Pro Max-01-home.png")
    report = storeframe.frame_directory(design("plain"), "ios", tmp_path / "captured", tmp_path / "out")
    assert [p.name for p in report.written] == ["iPhone 17 Pro Max-01-home.png"]
    assert "no ios device" in report.skipped[0][1]


def test_word_check():
    from storeframe import words
    assert words.refused("Read for free") == ["free"]
    assert words.refused("Freedom to edit") == []
    assert words.refused("Nur 4,99 €") == ["a price"]
    assert words.refused("無料で読む") == ["無料"]
    d = design("plain", brand={"name": "Best Reader", "line": {"de-DE": "Kostenlos lesen."}})
    problems = words.check(d)
    assert len(problems) == 2 and "brand line de-DE" in problems[1]
    assert words.check(full_design()) == []        # pro_line "Some tools need Pro." is fine


def test_check_command(tmp_path: Path, capsys):
    import json
    spec = tmp_path / "design.json"
    spec.write_text(json.dumps({"screens": [{"name": "a", "headline": {"en-US": ["The best", "reader."]}}]}))
    assert cli.main(["check", str(spec)]) == 1
    assert "says 'best'" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("locale", "script"),
    [
        ("de-DE", None),
        ("ru", None),
        ("hi-IN", "devanagari"),
        ("ja-JP", "japanese"),
        ("zh-CN", "chinese"),
        ("zh-Hans", "chinese"),
        ("zh", "chinese"),
        ("zh-TW", "chinese-traditional"),
        ("zh-Hant", "chinese-traditional"),
        ("zh_HK", "chinese-traditional"),
        ("zh-Hant-TW", "chinese-traditional"),
        ("ko-KR", "korean"),
        ("el-GR", "greek"),
        ("el", "greek"),
    ],
)
def test_script_of(locale, script):
    assert text.script_of(locale) == script


@pytest.mark.parametrize("locale", ["el-GR", "ko-KR", "zh-TW"])
def test_new_scripts_find_a_font_or_say_which(locale):
    try:
        face = text.font(None, 40, "Bold", locale)
    except text.MissingFont as error:
        assert "install" in str(error)
    else:
        assert face.getname()[0] != "Nunito"


def test_latin_in_hindi_is_set_in_the_design_font(monkeypatch):
    monkeypatch.setattr(text, "font", lambda path, size, weight, locale=None: locale)
    runs = text._runs(".docx, .xlsx और PDFको", None, 40, "Bold", "hi-IN")
    assert runs == [(".docx,", None), (" ", "hi-IN"), (".xlsx", None), (" और ", "hi-IN"),
                    ("PDF", None), ("को", "hi-IN")]


def test_a_latin_name_looks_the_same_in_hindi():
    def drawn(locale):
        canvas = Image.new("RGB", (600, 100))
        text.line(canvas, "OpenDocument", 300, 10, 60, 600, weight="Bold", locale=locale)
        return canvas.tobytes()

    assert drawn("hi-IN") == drawn("en-US")


def test_hindi_has_a_bold():
    try:
        face = text.font(None, 40, "Bold", "hi-IN")
    except text.MissingFont:
        pytest.skip("no Hindi font here")
    assert face.getname()[1] == "Bold"
