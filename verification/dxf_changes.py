"""Exercise the A4 round-trip probes on the built site and the standalone DXF checker."""
import functools
import http.server
import io
import os
from pathlib import Path
import re
import tempfile
import threading
from zipfile import ZipFile

import ezdxf
from playwright.sync_api import expect, sync_playwright

from dxf_ui import INDICATOR, Local
from transfer_probes import edits, exercise


PAGES = Path("build/pages")


def labels(*items, mtext=False):
    """A CAD resave may reorder handles. These labels have no source XDATA."""
    drawing = ezdxf.new("R2010")
    drawing.units = 4
    model = drawing.modelspace()
    for name, x in items:
        if mtext:
            model.add_mtext(name, dxfattribs={"insert": (x, 12), "char_height": 2.5})
        else:
            model.add_text(name, dxfattribs={"insert": (x, 12)})
    stream = io.StringIO()
    drawing.write(stream)
    return stream.getvalue().encode("utf-8")


def demo_copy(index=0, delta=None, *, reverse=False, hole=False):
    drawing = ezdxf.readfile(PAGES / "demo.dxf")
    fill = list(drawing.modelspace().query('HATCH[layer=="SP_FILL"]'))[index]
    points = fill.paths[0].vertices
    if delta:
        i, dx, dy = delta
        x, y, bulge = points[i]
        points[i] = x + dx, y + dy, bulge
    if reverse:
        fill.discard_xdata("SPLAN8")
        points.reverse()
    if hole:
        fill.paths.add_polyline_path([(78,55), (83,55), (83,56)], is_closed=True, flags=0)
    stream = io.StringIO()
    drawing.write(stream)
    return stream.getvalue().encode("utf-8")


def check(tab, url, variants):
    tab.goto(url)
    report = tab.locator("#dxf-content")
    status = tab.locator("#dxf-status")
    compare = tab.locator("#second-dxf")
    stats = tab.locator("#dxf-results dd")
    tab.click("#try-indicator")
    expect(status).to_have_text("indicator.dxf")
    expect(stats).to_have_text(INDICATOR)
    expect(report).to_be_hidden()

    def file(name, data):
        return {"name": name + ".dxf", "mimeType": "image/vnd.dxf", "buffer": data}

    def original(name, data):
        tab.set_input_files("#dxf-input", file(name, data))
        expect(status).to_have_text(name + ".dxf")
        expect(report).to_be_hidden()

    def copy(name, data, changes):
        compare.set_input_files(file(name, data))
        # Wait for this file, even when two consecutive reports have identical totals.
        expect(status).to_have_text(re.compile(r" → " + re.escape(name + ".dxf") + "$"))
        expect(report).to_be_visible()
        expect(report).to_have_attribute("data-changes", str(changes))
        assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth")

    copy("clean", variants["resave"], 0)
    expect(report).to_have_attribute("data-ambiguous", "0")
    scope = report.locator("details:not(.dxf-styles):not(.dxf-inline)")
    scope.locator("summary").click()
    expect(scope.locator("small")).to_be_visible()
    expect(report).to_contain_text("SP_HIDDEN")
    words = tab.locator("#inspect").evaluate("el => JSON.parse(el.dataset.labels).content")
    for name in ("reversed", "arcs"):
        copy(name, variants[name], 0)
        expect(report).to_have_attribute("data-ambiguous", "0")
        expect(report).to_contain_text(words["pairs"] + " 162")
        expect(report).to_contain_text(words["skipped"] + " 0 → 0")

    edit = report.locator(".dxf-edit")
    copy("junction", variants["junction"], 1)
    expect(edit).to_contain_text(words["junction"])
    expect(edit).to_contain_text(words["centreShift"] + " 1 " + words["mm"])
    expect(edit).to_contain_text("(55 / 255) → (56 / 255)")
    copy("radius", variants["radius"], 1)
    expect(edit).to_contain_text(words["junction"])
    expect(edit).to_contain_text(words["radius"])
    expect(edit).to_contain_text(re.compile(r"0[.,]75\s*(?:mm|мм) → 0[.,]5\s*(?:mm|мм)"))
    expect(edit).not_to_contain_text(words["centreShift"])
    copy("polygon", variants["polygon"], 0)
    expect(report).to_contain_text(words["unmatched"] + " 1 → 0")
    expect(report).to_contain_text(words["skipped"] + " 0 → 1")

    for name, expected in (
        ("bend", ("LWPOLYLINE", re.compile(r"0[.,]40*\s*(?:mm|мм)"))),
        ("tip", ("SOLID", re.compile(r"0[.,]50*\s*(?:mm|мм)"))),
        ("value", ("330", "470")),
        ("letter", ("XT1", "ХТ1")),
        ("terminal", (re.compile(r"(?<![\d.,])1(?:[.,]0+)?\s*(?:mm|мм)"),)),
        ("wire", (re.compile(r"0[.,]30*\s*(?:mm|мм)"),)),
    ):
        copy(name, variants[name], 1)
        expect(stats).to_have_text(INDICATOR)
        for item in expected:
            expect(report).to_contain_text(item)

    copy("closure", variants["closure"], 1)
    expect(report).to_contain_text(words["openPath"] + " → " + words["closedPath"])
    expect(report).not_to_contain_text(words["moved"])

    # Counts can be shared, drawing text and file names must stay local.
    tab.evaluate("Object.defineProperty(navigator, 'clipboard', {value:undefined})")
    copy("private", variants["letter"], 1)
    tab.click("#copy-dxf")
    note = tab.locator("#copy-note")
    expect(note).to_contain_text("model=162")
    expect(note).to_contain_text("paired=162 · changed=1 · unmatched=0/0 · skipped=0/0")
    assert all(s not in note.inner_text() for s in ("XT1", "ХТ1", "private", ".dxf"))

    compare.set_input_files(file("invalid", b"not DXF"))
    expect(tab.locator("#dxf-status[data-error]")).to_be_visible()
    expect(report).to_be_hidden()
    expect(stats).to_have_text(INDICATOR)
    copy("retry", variants["resave"], 0)
    expect(report).not_to_contain_text("ХТ1")

    original("demo", (PAGES / "demo.dxf").read_bytes())
    for name, data in (("resaved", demo_copy()), ("reversed", demo_copy(reverse=True))):
        copy(name, data, 0)
        expect(report).to_contain_text(words["pairs"] + " 26")
        expect(report).to_contain_text(words["skipped"] + " 0 → 0")
    copy("resistor", demo_copy(delta=(0, 1, 0)), 1)
    expect(report).to_contain_text(words["pairs"] + " 26")
    expect(edit).to_contain_text(words["fill"])
    expect(edit).to_contain_text(words["vertices"] + " 4")
    expect(edit).to_contain_text(words["moved"] + " 1 " + words["mm"])
    expect(edit).to_contain_text("(74 / 58) → (75 / 58)")
    expect(edit).not_to_contain_text(words["centreShift"])
    copy("triangle", demo_copy(1, (2, .3, .4), reverse=True), 1)
    expect(report).to_contain_text(words["pairs"] + " 26")
    expect(edit).to_contain_text(words["vertices"] + " 3")
    expect(edit).to_contain_text(re.compile(r"0[.,]5\s*(?:mm|мм)"))
    expect(edit).to_contain_text(re.compile(r"\(127 / 31\) → \(127[.,]3 / 31[.,]4\)"))
    copy("hole", demo_copy(hole=True), 0)
    expect(report).to_contain_text(words["unmatched"] + " 1 → 0")
    expect(report).to_contain_text(words["skipped"] + " 0 → 1")

    original("ordered", labels(("K8", 10), ("K9", 30)))
    copy("reordered", labels(("K9", 30), ("K8", 10)), 0)
    copy("renamed", labels(("K9", 30), ("K1", 10)), 1)
    expect(report).to_contain_text("K8")
    expect(report).to_contain_text("K1")
    copy("literal", labels(("<em>literal</em>", 10), ("K9", 30)), 1)
    expect(report).to_contain_text("<em>literal</em>")
    expect(report.locator("em")).to_have_count(0)
    # With two candidates at a single anchor there is no justified pairing.
    original("overlap", labels(("K8", 10), ("K9", 10)))
    copy("ambiguous", labels(("K1", 10), ("K2", 10)), 0)
    expect(report).to_have_attribute("data-ambiguous", re.compile(r"[1-9]\d*"))

    # Use the real worker for the built-in pair, also with the network disabled.
    button = tab.locator("#letters")
    if tab.evaluate("navigator.maxTouchPoints"):
        button.tap()
    else:
        button.press("Enter")
    expect(status).to_have_text("start.dxf → edit.dxf")
    expect(report).to_have_attribute("data-changes", "1")
    expect(report).to_contain_text(words["pairs"] + " 2")
    expect(edit).to_contain_text("MTEXT")
    expect(edit).to_contain_text(words["cyrillic"] + " → " + words["latin"])
    expect(edit).to_contain_text("U+041A → U+004B")
    assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth")
    tab.click("#copy-dxf")
    expect(note).to_contain_text("paired=2 · changed=1 · unmatched=0/0 · skipped=0/0")
    assert all(s not in note.inner_text() for s in ("Ключ", "Kлюч", "U+", ".dxf"))

    tab.locator("#font-example").click()
    styles = report.locator(".dxf-styles")
    expect(styles).to_contain_text("arialbd.ttf → arial.ttf")
    expect(report).to_have_attribute("data-changes", "0")
    expect(styles).to_contain_text(words["styleFont"] + " 1")
    expect(styles).to_contain_text(words["styleRef"] + " 0")
    expect(edit).to_have_count(0)
    tab.click("#copy-dxf")
    expect(note).to_contain_text("styleLabels=1 · styleRefs=0 · fonts=1 · styleUnknown=0")
    assert all(s not in note.inner_text() for s in ("Ключ", "Notes", "arial", ".ttf", ".dxf"))

    demo = (PAGES / "demo.dxf").read_bytes()
    original("styles", demo)
    copy("font-change", demo.replace(b"arialbd.ttf", b"C:/private/font.ttf"), 0)
    expect(styles).to_contain_text(words["styleFont"] + " 5")
    expect(styles).to_contain_text("arialbd.ttf → font.ttf")
    expect(report).not_to_contain_text("private")
    copy("no-change", demo, 0)
    expect(styles).not_to_have_attribute("open", "")
    expect(report).not_to_contain_text("font.ttf")

    inline = report.locator(".dxf-inline")
    base = labels((r"{\fArial|i0|b0;Ключ}", 10), ("R2", 20), mtext=True)
    original("inline", base)
    copy("face", base.replace(b"Arial|i0|b0", b"Calibri|b0|i0"), 0)
    expect(inline).to_contain_text(words["inlineEdits"] + " 1 / 1")
    regular = words["regular"]
    expect(inline).to_contain_text(f"Arial ({regular}) → Calibri ({regular})")
    expect(inline).to_contain_text("XY (10 / 12) " + words["mm"])
    expect(inline).not_to_contain_text("|b0")
    tab.click("#copy-dxf")
    expect(note).to_contain_text("inlineEdits=1/1")
    assert all(s not in note.inner_text() for s in ("Ключ", "Arial", "Calibri", ".dxf"))
    copy("mixed", base.replace(b"i0|b0;", b"i0|b0;A}{\\fB;"), 0)
    expect(inline).to_contain_text(words["inlineUnknown"] + " 0 → 1")
    copy("partial", labels(("R2", 20), mtext=True), 0)
    expect(report.locator(".dxf-loss")).to_contain_text(words["fewer"] + " 2 → 1")
    copy("none", labels(), 0)
    expect(report.locator(".dxf-loss")).to_contain_text(words["fewer"] + " 2 → 0")
    copy("control", base, 0)
    expect(report.locator(".dxf-loss")).to_have_count(0)
    expect(inline).not_to_have_attribute("open", "")

    original("shared", labels(("X", 10), ("{Y}", 10), mtext=True))
    copy("regrouped", labels(("{X}", 10), ("Y", 10), mtext=True), 0)
    expect(report).to_contain_text(words["uncertain"] + " ≤ 1")
    expect(report).to_contain_text(words["markup"] + " 1 → 1")
    original("unicode", labels(("Ключ", 10), mtext=True))
    copy("legacy", labels(("Ключ", 10), mtext=True).replace(b"AC1024", b"AC1018"), 0)
    expect(report).to_contain_text(words["encoding"] + " 0 → 1")

    reading = tab.locator("#dxf-reading")
    expect(reading).to_contain_text(words["readAmbiguous"] + " 1")
    expect(reading).to_contain_text("Ключ")
    tab.click("#copy-dxf")
    expect(note).to_contain_text("encoding.ambiguous=0/1")
    assert "Ключ" not in note.inner_text()

    # Legacy TEXT and MTEXT are encoded in the file, not in the web page.
    current = labels(("Ключ", 1), ("Реле", 2))
    old = current.replace(b"AC1024", b"AC1018").replace(b"ANSI_1252", b"ANSI_1251")
    windows = old.replace("Ключ".encode(), "Ключ".encode("cp1251")).replace(
        "Реле".encode(), "Реле".encode("cp1251"))
    original("windows", windows)
    expect(reading).to_contain_text(words["readDeclared"] + " 2")
    expect(reading).to_contain_text("Ключ")
    copy("utf8", current, 0)
    expect(report).to_contain_text(words["pairs"] + " 2")
    copy("damaged", windows.replace(b"AC1018", b"AC1024"), 0)
    expect(reading).to_contain_text(words["readInvalid"] + " 2")
    original("clean", current)
    expect(reading).to_be_hidden()
    no_units = old.replace(b"$INSUNITS", b"$NO_UNITS")
    copy("ambiguous", no_units, 0)
    expect(report).to_contain_text(words["units"])
    expect(reading).to_contain_text(words["readAmbiguous"] + " 2")
    expect(reading).to_contain_text("Ключ")
    tab.click("#copy-dxf")
    expect(note).to_contain_text("encoding.ambiguous=0/2")
    assert all(s not in note.inner_text() for s in ("Ключ", "Реле", ".dxf"))

    # The same three segments can change units with or without rescaling.
    def lengths(unit, divisor=1, *, imperial=False):
        fields = [0,"SECTION",2,"HEADER"]
        if unit is not None:
            fields.extend([9,"$INSUNITS",70,unit])
        if imperial:
            fields.extend([9,"$MEASUREMENT",70,0])
        fields.extend([0,"ENDSEC",0,"SECTION",2,"ENTITIES"])
        for y, length in enumerate((8, 14, 18)):
            fields.extend([0,"LINE",10,0,20,y/divisor,11,length/divisor,21,y/divisor])
        return "\n".join(map(str, fields + [0,"ENDSEC",0,"EOF",""])).encode()

    original("mm", lengths(4))
    scale = report.locator(".dxf-scale")
    copy("header", lengths(1), 0)
    expect(scale).to_have_attribute("data-scale", "header")
    expect(scale).to_contain_text(words["insertion"])
    expect(scale).to_contain_text(re.compile(r"×\s*25[.,]4"))
    expect(report).to_contain_text(words["units"])
    tab.click("#copy-dxf")
    expect(note).to_contain_text("scale=header · segments=3 · content=skipped")
    assert ".dxf" not in note.inner_text()
    copy("converted", lengths(1, 25.4), 0)
    expect(scale).to_have_attribute("data-scale", "converted")
    expect(scale).to_contain_text(words["convertedLengths"])
    expect(scale).not_to_contain_text("×")
    copy("absent", lengths(None, imperial=True), 0)
    expect(scale).to_have_count(0)
    expect(tab.locator("#check-unit")).to_contain_text(words["imperial"])
    copy("zero", lengths(0, imperial=True), 0)
    expect(tab.locator("#check-unit")).to_contain_text(words["imperial"])
    expect(report).to_contain_text(words["units"])
    copy("original", lengths(4), 0)
    expect(tab.locator("#check-unit")).to_be_hidden()
    expect(report).to_contain_text(words["pairs"] + " 3")
    expect(scale).to_have_count(0)


def check_exercise(variants):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "copies.zip"
        exercise(path, PAGES, variants)
        with ZipFile(path) as z:
            assert z.testzip() is None
            files = {"indicator.dxf", "indicator.pdf", "DXFCheck.html", "LICENSE", "NOTICES.txt"}
            header, _, *answers = z.read("teacher/answers.txt").decode("utf-8-sig").splitlines()
            assert "162 paired · 0 skipped" in header
            order = ("wire", "resave", "letter", "bend", "terminal", "reversed", "value", "closure", "tip",
                     "junction", "radius")
            expected = {"student/" + name for name in files}
            for name in files:
                assert z.read("student/" + name) == (PAGES / name).read_bytes()
            for letter, key, answer in zip("ABCDEFGHIJK", order, answers, strict=True):
                name = f"student/{letter}.dxf"
                assert answer.startswith(letter + " ")
                assert z.read(name) == variants[key]
                expected.add(name)
            assert sorted(z.namelist()) == sorted(expected | {"student/START.txt", "teacher/answers.txt"})
        try:
            exercise(path, PAGES, variants)
        except FileExistsError:
            pass
        else:
            raise AssertionError("Overwrote an existing exercise")


def main():
    variants = dict(edits(PAGES))
    check_exercise(variants)
    handler = functools.partial(Local, directory=PAGES)
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as p:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        root = f"http://127.0.0.1:{server.server_port}/"
        for url, width in [(root + "splan-to-dxf/", 320), (root + "ru/splan-v-dxf/", 390),
                           (root + "de/splan-in-dxf/", 1280), ((PAGES / "DXFCheck.html").resolve().as_uri() + "#ru", 320)]:
            offline = url.startswith("file:")
            tab = browser.new_page(offline=offline, has_touch=width < 400, viewport={"width": width, "height": 820})
            errors = []
            tab.on("pageerror", lambda error: errors.append(str(error)))
            check(tab, url, variants)
            assert not errors, errors
            tab.close()
            print("PASS ", width, url, "nine A4 edits, two demo edits, reordered arcs, unsupported fill, reversed paths, resave, retry, privacy, MTEXT scripts, fonts, omissions and ambiguous labels")
        browser.close()
        server.shutdown()


if __name__ == "__main__":
    main()
