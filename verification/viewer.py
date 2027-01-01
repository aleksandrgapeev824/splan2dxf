"""Chromium viewer and PDF checks. Run after python site/build.py."""
import functools
import http.server
import math
import os
from pathlib import Path
import tempfile
import threading

from playwright.sync_api import expect, sync_playwright

from fixtures import label, legacy7, legacy7_project, line, page, project, text


class Local(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def open_file(tab, data, name="check.spl8"):
    if tab.locator("#drawing").is_visible():
        tab.click("#close")
    tab.set_input_files("#file", {"name": name, "mimeType": "application/octet-stream", "buffer": data})
    tab.wait_for_selector("#drawing[open]")


def pdf(tab):
    import pymupdf

    tab.wait_for_selector("#print-sheet:enabled")
    return pymupdf.open(stream=tab.pdf(prefer_css_page_size=True), filetype="pdf")


def point(tab, x, y, width=160, height=80):
    # Map fixture positions to the screen independently of the viewer.
    box = tab.locator("#drawing-image").bounding_box()
    k = min(box["width"] / width, box["height"] / height)
    return (box["x"] + box["width"] / 2 + (x - width / 2) * k,
            box["y"] + box["height"] / 2 + (y - height / 2) * k)


def check_frame(tab):
    panel = tab.locator("#frame-check")
    layer = tab.locator("#frame-layer")
    result = tab.locator("#frame-result")
    expect(layer.locator("line")).to_have_count(8)
    expect(result).to_have_text(result.get_attribute("data-match"))
    expect(panel.locator("#frame-size")).to_have_text("A4")
    fields = tab.locator("#frame-fields")
    expect(fields).to_be_visible()
    expect(fields).to_contain_text("180°")
    for button, cx, cy in (("#frame-upper", 55, 12), ("#frame-lower", 140, 244.5)):
        tab.click(button)
        box = tab.locator("#paper").bounding_box()
        assert int(tab.get_attribute("#paper", "data-zoom")) >= 1
        x, y = point(tab, cx, cy, 210, 297)
        assert box["x"] <= x <= box["x"] + box["width"], (button, x, box)
        assert box["y"] <= y <= box["y"] + box["height"], (button, y, box)
        expect(tab.locator("#paper")).to_be_focused()
    tab.click("#fit")
    # Form 1 has a horizontal row at the Form 2a boundary. Box 2 distinguishes them.
    tab.select_option("#frame-form", "2a")
    expect(fields).to_be_hidden()
    expect(layer.locator(".gap")).to_have_count(1)
    expect(tab.locator("#frame-gaps button")).to_contain_text("15")
    tab.select_option("#frame-form", "1")
    expect(fields).to_be_visible()
    expect(layer.locator(".gap")).to_have_count(0)
    assert panel.evaluate("e => e.scrollWidth <= e.clientWidth + 1")
    tab.click("#parts-toggle")
    expect(panel).to_be_hidden()
    tab.click("#parts-toggle")
    expect(layer).to_be_visible()
    tab.click("#compare")
    expect(panel).to_be_hidden()
    expect(layer).to_be_hidden()
    tab.click("#diff-back")
    expect(panel).to_be_visible()
    expect(layer).to_be_hidden()


def check_frame_project(tab):
    # A3 with a split top edge, a later A3 sheet with Form 2a, A4 in
    # landscape and a custom page. sPlan records are in tenths of a mm.
    outline = line((200, 50), (200, 2920), (4150, 2920), (4150, 50), (1400, 50))
    first = page(outline, line((200, 50), (1300, 50)),
                 line((2300, 2920), (2300, 2370), (4150, 2370)),
                 line((2950, 2370), (2950, 2520), (4050, 2520), (4050, 2370)),
                 width=420, height=297)
    second = page(outline, line((1400, 50), (200, 50)),
                  line((2300, 2920), (2300, 2770), (4150, 2770)),
                  line((2950, 2770), (2950, 2920)), line((3950, 2770), (3950, 2920)),
                  width=420, height=297)
    open_file(tab, project(first, second, page(line()), page(line(), width=200, height=120)))
    panel = tab.locator("#frame-check")
    expect(tab.locator("#share-example")).to_be_hidden()
    expect(tab.locator("#frame-size")).to_have_text("A3")
    tab.click("#frame-check summary")
    expect(tab.locator("#frame-fields")).to_be_hidden()
    gap = tab.locator("#frame-gaps button")
    expect(gap).to_have_count(1)
    expect(gap).to_contain_text("10")
    gap.click()
    assert int(tab.get_attribute("#paper", "data-zoom")) > 0
    box = tab.locator("#paper").bounding_box()
    x, y = point(tab, 135, 5, 420, 297)
    assert box["x"] <= x <= box["x"] + box["width"] and box["y"] <= y <= box["y"] + box["height"]
    tab.select_option("#sheet", "1")
    expect(tab.locator("#frame-layer")).to_be_hidden()
    tab.click("#frame-check summary")
    expect(tab.locator("#frame-form")).to_have_value("2a")
    expect(tab.locator("#frame-layer line")).to_have_count(8)
    expect(gap).to_have_count(0)
    tab.select_option("#sheet", "2")
    tab.click("#frame-check summary")
    expect(tab.locator("#frame-orientation")).to_be_visible()
    expect(tab.locator("#frame-fields")).to_be_hidden()
    expect(tab.locator("#frame-layer")).to_be_hidden()
    tab.select_option("#sheet", "3")
    expect(panel).to_be_hidden()


def check_a4(tab, touch):
    from terminal_spacing import MM, terminal_centres

    expect(tab.locator("#drawing[open] #drawing-file")).to_have_text("indicator.spl8")
    binding = tab.locator("#paper-binding")
    expect(binding).to_be_hidden()
    with pdf(tab) as doc:
        clean = doc[0].get_pixmap().samples
    tab.click("#frame-check summary")
    expect(tab.locator("#frame-layer line")).to_have_count(8)
    with tab.expect_download() as saved:
        tab.click("#save-svg")
    assert saved.value.path().read_bytes() == Path("examples/indicator.svg").read_bytes()
    for button in ("#fit", "#measure"):
        assert tab.locator(button).evaluate("el => el.scrollWidth <= el.clientWidth + 1"), button
    tab.click("#measure")
    tab.locator("#paper").scroll_into_view_if_needed()
    # Aim both taps before the ruler instructions change and could move the sheet.
    terminals = [point(tab, 36, y, 210, 297) for y in (42, 144)]
    for step, target in enumerate(terminals, 1):
        (tab.touchscreen.tap if touch else tab.mouse.click)(*target)
        for start, y in zip(terminals, (42, 144)):
            now = point(tab, 36, y, 210, 297)
            assert math.dist(start, now) < 1, (step, start, now)
        assert tab.locator('#ruler .snapped[visibility="visible"]').count() == step
    result = tab.inner_text("#length").replace(",", ".")
    assert result.startswith("102.00") and "ΔX 0.00" in result and "ΔY -102.00" in result, result
    with pdf(tab) as doc:
        assert len(doc) == 1 and doc[0].search_for("Светодиод красный")
        assert doc[0].get_pixmap().samples == clean
    tab.select_option("#paper-size", "a4")
    expect(binding).to_be_visible()
    expect(binding).to_have_value("0")
    actual = tab.locator("#paper-length")
    expect(actual).to_be_visible()
    assert "97.14" in actual.inner_text().replace(",", ".")
    tab.locator("#paper").scroll_into_view_if_needed()
    # A second measurement must stay under the pointer on narrow screens.
    terminals = [point(tab, 36, y, 210, 297) for y in (42, 144)]
    for target in terminals:
        (tab.touchscreen.tap if touch else tab.mouse.click)(*target)
        now = point(tab, 36, 42, 210, 297)
        assert math.dist(terminals[0], now) < 1, (target, terminals[0], now, actual.inner_text())
    assert "97.14" in actual.inner_text().replace(",", ".")
    tab.fill("#paper-margin", "")
    expect(actual).to_be_hidden()
    tab.fill("#paper-margin", "0")
    expect(tab.locator("#print-sheet")).to_be_enabled()
    expect(actual).to_be_hidden()
    tab.fill("#paper-margin", "5")
    error = tab.locator("#print-error")
    for invalid in ("", "-1", "50.1", "0.01"):
        binding.fill(invalid)
        expect(binding).to_have_attribute("aria-invalid", "true")
        expect(error).to_have_text(error.get_attribute("data-binding"))
        expect(tab.locator("#print-sheet")).to_be_disabled()
        expect(tab.locator("#print-output")).to_have_count(0)
        expect(actual).to_be_hidden()
    tab.press("#paper-size", "Control+p")
    expect(binding).to_be_focused()
    binding.fill("15")
    expect(error).to_be_empty()
    expect(actual).to_be_visible()
    assert "89.86" in actual.inner_text().replace(",", ".")
    # Fit A4 by width, centre it unscaled on A3 and fit it by height on Letter.
    for stock, width, scale in (("a4", 210, 185 / 210), ("a3", 297, 1), ("letter", 215.9, 269.4 / 297)):
        tab.select_option("#paper-size", stock)
        with pdf(tab) as doc:
            top, bottom = terminal_centres([p for p in doc[0].get_drawings() if p["type"] == "s"], scale)
            assert abs(math.dist(top, bottom) * MM - 102 * scale) < .1
            expected_x = (width + 15) / 2 + (36 - 105) * scale
            assert abs(top.x * MM - expected_x) < .4, (stock, top.x * MM, expected_x)
    tab.click("#parts-toggle")
    expect(binding).to_be_hidden()
    tab.click("#parts-toggle")
    expect(binding).to_be_visible()
    tab.select_option("#paper-size", "source")
    expect(binding).to_be_hidden()
    expect(actual).to_be_hidden()
    with pdf(tab) as doc:
        assert doc[0].get_pixmap().samples == clean


def dxf_entities(path):
    # Independent exports have different file and version GUIDs in the header.
    return path.read_text(encoding="utf-8").split("\nENTITIES\n")[1].split("\nENDSEC\n")[0]


def check_frame_copy(tab):
    expect(tab.locator("#frame-copy")).to_be_visible()
    tab.click("#frame-copy summary")
    expect(tab.locator("#frame-count")).to_have_text("99")
    expect(tab.locator("#copy-limit")).to_contain_text("SP_FRAME")
    assert tab.locator("#drawing").evaluate("e => e.scrollWidth <= e.clientWidth + 1")
    with tab.expect_download() as saved:
        tab.click("#save-unframed")
    assert saved.value.suggested_filename == "indicator_001_no_frame.dxf"
    clean = dxf_entities(saved.value.path())
    assert "SP_FRAME" not in clean and "Светодиод жёлтый" not in clean
    assert "XT1" in clean and "XT2" in clean and clean.count("\nTEXT\n") == 16
    with tab.expect_download() as full:
        tab.click("#save-cad")
    assert full.value.suggested_filename == "indicator.dxf"
    assert "Светодиод жёлтый" in full.value.path().read_text(encoding="utf-8")
    tab.click("#frame-copy summary")
    return clean


def check_kompas(tab, url):
    tab.goto(url + "?local=private.spl8#trial")
    expect(tab.locator("#trial-title")).to_be_in_viewport()
    for value, kind in (("99", "rims"), ("100,5", "rims"), ("102", "centres"), ("102.0", "centres"),
                        ("103,5", "rims"), ("105", "rims"), ("105.01", "other"),
                        ("2590,8", "inch"), ("4.0157", "inch"), ("4,02", "inch"), ("4.03", "other"),
                        ("102000", "metric"), ("0,102", "metric"), ("0.098", "other"),
                        ("1.02", "scale"), ("10,2", "scale"), ("1020", "scale"), ("10200", "scale"),
                        ("97,14", "other"),
                        ("0", "invalid"), ("1,2.3", "invalid"), ("", "empty")):
        tab.fill("#terminal-reading", value)
        expect(tab.locator("#terminal-hint")).to_have_attribute("data-kind", kind)
        assert tab.locator("#terminal-hint").inner_text().strip()
        assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth")
    tab.click("#share-open")
    canonical = tab.locator('link[rel="canonical"]').get_attribute("href")
    expect(tab.locator("#share-url")).to_have_value(canonical + "#trial")
    tab.click("#share-close")
    open_file(tab, Path("examples/demo.spl8").read_bytes(), "private.spl8")
    original = tab.locator("#save-cad").get_attribute("href")
    tab.click("#close")
    tab.check("#librecad")
    tab.route("**/indicator.spl8", lambda route: route.abort(), times=1)
    tab.click("#trial-unframed")
    expect(tab.locator("#trial-unframed")).to_be_enabled()
    expect(tab.locator("#trial-status")).not_to_be_empty()
    with tab.expect_download() as quick:
        tab.click("#trial-unframed")
    assert quick.value.suggested_filename == "indicator_001_no_frame.dxf"
    assert not tab.locator("#drawing").evaluate("e => e.open")
    assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth")
    with tab.expect_download() as again:
        tab.click('#trial a[download="indicator_001_no_frame.dxf"]')
    assert again.value.path().read_bytes() == quick.value.path().read_bytes()
    expect(tab.locator("#librecad")).to_be_checked()
    tab.click("#view")
    expect(tab.locator("#save-cad")).to_have_attribute("href", original)
    tab.click("#close")
    tab.uncheck("#librecad")
    # A local file clears both public share targets. The quick download must
    # leave them cleared. Start the separate public A4 trial on a fresh page.
    tab.click("#share-open")
    expect(tab.locator("#share-url")).to_have_value(canonical)
    tab.click("#share-close")
    tab.goto(url + "#trial")
    tab.click("#indicator")
    tab.wait_for_selector("#drawing[open]")
    viewer_copy = check_frame_copy(tab)
    assert viewer_copy == dxf_entities(quick.value.path())
    tab.click("#share-example")
    expect(tab.locator("#share-url")).to_have_value(canonical + "#a4")
    tab.click("#share-close")
    tab.click("#close")
    tab.click("#share-open")
    expect(tab.locator("#share-url")).to_have_value(canonical + "#trial")
    tab.click("#share-close")
    assert tab.locator(".languages a").evaluate_all("a => a.every(x => x.hash === '#trial' && !x.search)")
    for fragment in ("#steps", "#formats"):
        tab.click(f'.kompas-hero a[href="{fragment}"]')
        tab.wait_for_function("""hash => [...document.querySelectorAll('.languages a')]
                              .every(a => a.hash === hash && !a.search)""", arg=fragment)
        tab.click("#share-open")
        expect(tab.locator("#share-url")).to_have_value(canonical + fragment)
        tab.click("#share-close")
    tab.click("#view")
    tab.click("#share-example")
    expect(tab.locator("#share-url")).to_have_value(canonical + "#a4")
    tab.click("#share-close")
    tab.click("#close")
    tab.click("#demo")
    tab.wait_for_selector("#drawing[open]")
    expect(tab.locator("#frame-copy")).to_be_hidden()
    expect(tab.locator("#export-status")).to_be_hidden()
    tab.click("#close")
    print("PASS  KOMPAS reference, local frame export and original DXF", url)


def check_demo(tab, touch):
    tab.wait_for_selector("#drawing[open]")
    expect(tab.locator("#sheet option")).to_have_text("1 / 1 · Тест")
    with pdf(tab) as doc:
        assert len(doc) == 1
        clean = doc[0].get_pixmap().samples
        assert "Ключ" in doc[0].get_text() and "330 Ω" in doc[0].get_text()
        assert not doc[0].get_images() and len(doc[0].get_drawings()) >= 15
    tab.click("#measure")
    for y in (26, 60):
        (tab.touchscreen.tap if touch else tab.mouse.click)(*point(tab, 14, y))
    result = tab.inner_text("#length").replace(",", ".")
    assert result.startswith("34.00") and "ΔX 0.00" in result and "ΔY -34.00" in result, result
    assert tab.locator("#ruler .snapped").count() == 2
    tab.keyboard.press("Control+f")
    expect(tab.locator("#find-label")).to_be_focused()
    tab.fill("#find-label", "кЛюЧ")
    expect(tab.locator("#match")).to_have_text("1 / 1")
    assert tab.get_attribute("#paper", "data-zoom") != "0"
    with pdf(tab) as doc:
        assert doc[0].get_pixmap().samples == clean
    with tab.expect_download() as received:
        tab.click("#save-svg")
    svg = received.value.path().read_text(encoding="utf-8")
    assert "Ключ" in svg and "#ffdf63" not in svg and "segment" not in svg
    tab.keyboard.press("Escape")
    expect(tab.locator("#measure")).to_have_attribute("aria-pressed", "false")
    expect(tab.locator("#drawing")).to_be_visible()
    tab.click("#fit")
    assert tab.locator("#drawing").evaluate("d => d.scrollWidth <= d.clientWidth + 1")


def check_wheel(tab):
    tab.click("#measure")
    tab.locator("#paper").scroll_into_view_if_needed()
    x, y = map(round, point(tab, 14, 26))
    tab.mouse.move(x, y)
    image = tab.locator("#drawing-image")
    start = image.bounding_box()
    u = (x - start["x"]) / start["width"]
    v = (y - start["y"]) / start["height"]
    for step in range(1, 6):
        tab.mouse.wheel(0, -120)
        expect(tab.locator("#paper")).to_have_attribute("data-zoom", str(step))
        box = image.bounding_box()
        assert abs(box["x"] + u * box["width"] - x) < 1, (step, box)
        assert abs(box["y"] + v * box["height"] - y) < 1, (step, box)
        if step == 3:
            tab.mouse.click(x, y)
            expect(tab.locator("#start-point.snapped")).to_have_count(1)
    tab.click("#fit")
    tab.click("#measure")


def check_project(tab):
    first = page(label("Общая"), line())
    last = page(label("Общая"), label("Узел"), width=420, height=297)
    name = "Насос <b>\u202e" + "X" * 90
    last = text(name) + last[len(text("Тест")):]
    open_file(tab, project(first, page(), last))
    opt = tab.locator("#sheet option").last
    assert opt.text_content().startswith("3 / 3 · Насос <b>X")
    assert opt.text_content().endswith("…")
    tab.fill("#find-label", "общАЯ")
    expect(tab.locator("#match")).to_have_text("1 / 2")
    tab.press("#find-label", "Enter")
    expect(tab.locator("#sheet")).to_have_value("2")
    tab.press("#find-label", "Shift+Enter")
    expect(tab.locator("#sheet")).to_have_value("0")
    tab.uncheck("#all-sheets")
    expect(tab.locator("#match")).to_have_text("1 / 1")
    tab.fill("#find-label", "узел")
    expect(tab.locator("#match")).not_to_have_text("1 / 1")
    tab.check("#all-sheets")
    expect(tab.locator("#sheet")).to_have_value("2")
    tab.fill("#print-range", "3,1–2,1")
    with pdf(tab) as doc:
        assert len(doc) == 3
        assert "Узел" in doc[0].get_text() and "Общая" in doc[1].get_text()
        assert not doc[2].get_text().strip()
        for item, width in zip(doc, [420, 297, 297]):
            assert abs(item.rect.width * 25.4 / 72 - width) < .4
    assert tab.inner_text("#print-note")
    for invalid in ("0", "3-0", "1,4", "1,,2", "100000000000000"):
        tab.fill("#print-range", invalid)
        expect(tab.locator("#print-sheet")).to_be_disabled()
        assert tab.inner_text("#print-error") and not tab.locator("#print-output").count()
    tab.fill("#print-range", "*")
    with pdf(tab) as doc:
        assert len(doc) == 3
    # First sheet too dense for a preview, second still available for search.
    open_file(tab, project(page(*([line()] * 12001)), first))
    expect(tab.locator("#unavailable")).to_be_visible()
    tab.fill("#find-label", "Общая")
    expect(tab.locator("#sheet")).to_have_value("1")
    assert tab.inner_text("#scope-note").endswith("1")
    tab.fill("#print-range", "*")
    expect(tab.locator("#print-sheet")).to_be_disabled()
    assert tab.inner_text("#print-error").endswith("1")
    expect(tab.locator("#save-cad")).to_be_visible()
    tab.click("#close")
    expect(tab.locator("#print-output")).to_have_count(0)


def check_search_fit(tab):
    boxes = {
        "Horizontal": ((100, 300), (2800, 300), (2800, 400), (100, 400)),
        "Vertical": ((1300, 100), (1300, 2000), (1200, 2000), (1200, 100)),
        "Small": ((500, 500), (550, 500), (550, 510), (500, 510)),
    }
    open_file(tab, project(*(page(label(s, box=box)) for s, box in boxes.items())))
    for idx, (name, corners) in enumerate(boxes.items()):
        tab.fill("#find-label", name)
        tab.press("#find-label", "Enter")
        expect(tab.locator("#match")).to_have_text("1 / 1")
        expect(tab.locator("#sheet")).to_have_value(str(idx))
        pane = tab.locator("#paper").bounding_box()
        for u, v in corners:
            x, y = point(tab, u / 10, v / 10, 297, 210)
            assert pane["x"] <= x <= pane["x"] + pane["width"], (name, x, pane)
            assert pane["y"] <= y <= pane["y"] + pane["height"], (name, y, pane)
    assert tab.get_attribute("#paper", "data-zoom") != "0"
    tab.click("#close")


def check_recode_selection(tab):
    # Encoding changes text only. The active sheet and the explicit print
    # order survive decoding, then reset on a new file with the same name.
    data = legacy7_project(("A", "A"), ("B", "Ключ"), ("C", "C"))
    open_file(tab, data, "test.spl7")
    tab.select_option("#sheet", "1")
    tab.fill("#print-range", "3,1")
    tab.select_option("#encoding", "1252")
    expect(tab.locator("#drawing[open] #encoding")).to_have_value("1252")
    expect(tab.locator("#sheet")).to_have_value("1")
    expect(tab.locator("#print-range")).to_have_value("3,1")
    with pdf(tab) as doc:
        assert [p.get_text().strip() for p in doc] == ["C", "A"]
    tab.fill("#print-range", "")
    with pdf(tab) as doc:
        assert doc[0].get_text().strip() == "Êëþ÷"
    tab.fill("#print-range", "3,1")
    open_file(tab, legacy7_project(("D", "D"), ("E", "E")), "test.spl7")
    expect(tab.locator("#sheet")).to_have_value("0")
    expect(tab.locator("#print-range")).to_have_value("")
    tab.click("#close")


def check_print_selection(tab):
    data = project(*(page(label(name)) for name in ("FIRST", "MIDDLE", "LAST")))
    open_file(tab, data)
    tab.fill("#print-range", "3,1")
    tab.fill("#find-label", "MIDDLE")
    expect(tab.locator("#sheet")).to_have_value("1")
    expect(tab.locator("#print-range")).to_have_value("3,1")
    with pdf(tab) as doc:
        assert [p.get_text().strip() for p in doc] == ["LAST", "FIRST"]
    tab.click("#compare")
    tab.click("#diff-back")
    expect(tab.locator("#print-range")).to_have_value("3,1")
    tab.fill("#print-range", "*")
    tab.select_option("#sheet", "2")
    with pdf(tab) as doc:
        assert [p.get_text().strip() for p in doc] == ["FIRST", "MIDDLE", "LAST"]
    tab.fill("#print-range", "1,4")
    tab.select_option("#sheet", "0")
    expect(tab.locator("#print-sheet")).to_be_disabled()
    open_file(tab, data, "other.spl8")
    expect(tab.locator("#print-range")).to_have_value("")
    tab.select_option("#sheet", "1")
    with pdf(tab) as doc:
        assert [p.get_text().strip() for p in doc] == ["MIDDLE"]
    tab.click("#close")


def check_drop(tab):
    def drop(name, data):
        transfer = tab.evaluate_handle("""([name, bytes]) => {
            const files = new DataTransfer();
            files.items.add(new File([Uint8Array.from(bytes)], name));
            return files;
        }""", [name, list(data)])
        tab.dispatch_event("#paper", "drop", {"dataTransfer": transfer})
        transfer.dispose()

    tab.click("#demo")
    if not tab.get_attribute("body", "data-viewer"):
        tab.click("#view")
    tab.wait_for_selector("#drawing[open]")
    view = tab.locator("#view")
    view_label = view.text_content()
    previous = tab.locator("#save-cad").get_attribute("href")
    drop("bad.spl8", b"")
    expect(tab.locator("#drawing")).to_be_hidden()
    expect(tab.locator("#status.error")).to_be_visible()
    expect(tab.locator("#previous a")).to_have_attribute("href", previous)
    expect(view).to_have_text(view.get_attribute("data-previous") + " ↗")
    tab.click("#view")
    expect(tab.locator("#save-cad")).to_have_attribute("href", previous)
    drop("new.spl8", project(page(label("REPLACEMENT"))))
    expect(tab.locator("#drawing[open] #drawing-file")).to_have_text("new.spl8")
    expect(tab.locator("#save-cad")).not_to_have_attribute("href", previous)
    expect(view).to_have_text(view_label)
    with pdf(tab) as doc:
        assert doc[0].get_text().strip() == "REPLACEMENT"
    tab.click("#close")


def check_label(tab, caption):
    # Read DXF group 1 from the downloaded TEXT, independently of the preview.
    with tab.expect_download() as received:
        tab.click("#save-cad")
    assert received.value.suggested_filename == "check.dxf"
    lines = received.value.path().read_text(encoding="utf-8").splitlines()
    fields = [(code.strip(), value) for code, value in zip(lines[::2], lines[1::2])]
    start = fields.index(("2", "ENTITIES"))
    stop = fields.index(("0", "ENDSEC"), start)
    captions = []
    entity = None
    for code, value in fields[start:stop]:
        if code == "0":
            entity = value
        elif code == "1" and entity == "TEXT":
            captions.append(value)
    assert captions == [caption], captions
    with pdf(tab) as doc:
        assert len(doc) == 1 and doc[0].get_text().strip() == caption


def check_offline(browser, root):
    # Copy just the standalone HTML to catch dependencies on sibling assets.
    with tempfile.TemporaryDirectory() as tmp:
        viewer = Path(tmp).resolve() / "SPlanViewer.html"
        viewer.write_bytes((root / viewer.name).read_bytes())
        url = viewer.as_uri()
        tab = browser.new_page(offline=True)
        tab.set_default_timeout(10000)
        errors = []
        tab.on("pageerror", lambda err: errors.append(str(err)))
        tab.context.on("request", lambda req: errors.append(req.url[:120]) if
                       req.url.split("#")[0] != url and not req.url.startswith(("blob:", "data:")) else None)
        tab.goto(url + "#ru")
        open_file(tab, legacy7("Лист", "Ключ"), "check.SPL7")
        for index, encoding in enumerate(("1251", "1252", "1251")):
            if index:
                tab.select_option("#encoding", encoding)
            expect(tab.locator("#drawing[open] #encoding")).to_have_value(encoding)
            expect(tab.locator("#drawing-file")).to_have_text("check.SPL7")
            title, caption = (s.encode("cp1251").decode("cp" + encoding) for s in ("Лист", "Ключ"))
            expect(tab.locator("#sheet option")).to_have_text("1 / 1 · " + title)
            tab.fill("#find-label", caption)
            expect(tab.locator("#match")).to_have_text("1 / 1")
            check_label(tab, caption)
        tab.click("#close")
        tab.click("#demo")
        check_demo(tab, touch=False)
        check_wheel(tab)
        expect(tab.locator("#encoding")).to_be_hidden()
        open_file(tab, project(page(label("Схема"))))
        expect(tab.locator("#drawing-file")).to_have_text("check.spl8")
        expect(tab.locator("#encoding")).to_be_hidden()
        check_label(tab, "Схема")
        check_print_selection(tab)
        check_recode_selection(tab)
        check_drop(tab)
        tab.click("#indicator")
        check_frame_copy(tab)
        tab.click("#frame-check summary")
        check_frame(tab)
        check_frame_project(tab)
        tab.close()
        assert not errors, errors
        print("PASS  Offline SPL7 encoding, SPL8, DXF, PDF selections and file replacement")


def check_print_guide(tab, route):
    tab.goto(route + "#a4")
    expect(tab.locator("#drawing[open] #drawing-file")).to_have_text("indicator.spl8")
    tab.select_option("#paper-size", "a4")
    expect(tab.locator("#print-sheet")).to_be_enabled()
    assert "95.24" in tab.inner_text("#print-scale").replace(",", ".")
    with pdf(tab) as doc:
        assert len(doc) == 1 and "Светодиод красный" in doc[0].get_text()
    for root in ("#drawing", ".print-tools"):
        assert tab.locator(root).evaluate("el => el.scrollWidth <= el.clientWidth + 1"), root
    tab.click("#close")
    assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth")
    pitch = tab.locator("#pitch")
    result = tab.locator("#actual-scale")
    expect(result).to_contain_text("100")
    for invalid in ("0", "", "1001", "1.001"):
        pitch.fill(invalid)
        expect(result).to_have_text(result.get_attribute("data-error"))
    pitch.fill("97.14")
    assert "95.24" in result.inner_text().replace(",", ".")
    tab.click("#variants")
    tab.wait_for_selector("#drawing[open]")
    tab.fill("#print-range", "3,1")
    with pdf(tab) as doc:
        assert len(doc) == 2 and "680" in doc[0].get_text() and "330" in doc[1].get_text()


def main():
    from text_roundtrip import check_languages

    root = Path(__file__).resolve().parents[1] / "build/pages"
    handler = functools.partial(Local, directory=root)
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}/"
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"), args=["--disable-webgl"])
        try:
            check_offline(browser, root)
            tab = browser.new_page()
            tab.set_default_timeout(10000)
            tab.goto(base)
            check_drop(tab)
            check_languages(tab, base)
            tab.close()
            print("PASS  Converter dialog shows failed drops and opens the next valid file")
            tab = browser.new_page(viewport={"width": 320, "height": 820}, has_touch=True)
            tab.goto(base + "ru/otkryt-spl8/#a4")
            tab.evaluate("document.documentElement.style.fontSize = '24px'")
            tab.locator("#paper-length").evaluate("e => e.style.letterSpacing = '1.3px'")
            check_a4(tab, touch=True)
            tab.close()
            print("PASS  320 px, large text, A4 ruler and PDF")
            for route, guide, width in [("ru/otkryt-spl8/", "ru/splan-v-pdf/", 1280),
                                        ("de/spl8-oeffnen/", "de/splan-als-pdf/", 375),
                                        ("spl8-viewer/", "splan-to-pdf/", 320)]:
                touch = width < 600
                tab = browser.new_page(viewport={"width": width, "height": 820}, has_touch=touch)
                tab.set_default_timeout(10000)
                errors = []
                tab.on("pageerror", lambda error: errors.append(str(error)))
                tab.on("request", lambda req: errors.append(req.method) if req.method != "GET" or
                       not req.url.startswith((base, "data:", "blob:")) else None)
                transfer = {"ru/otkryt-spl8/": "ru/splan-v-kompas/", "de/spl8-oeffnen/": "de/splan-in-kompas/",
                            "spl8-viewer/": "splan-to-kompas/"}
                check_kompas(tab, base + transfer[route])
                check_print_guide(tab, base + guide)
                tab.goto(base + route + "?local=private.spl8#frame")
                tab.wait_for_selector("#frame-check[open]")
                expect(tab.locator("#frame-result")).to_be_in_viewport(ratio=.95)
                tab.click("#share-example")
                expect(tab.locator("#share-url")).to_have_value(
                    "https://oopssec.github.io/splan2dxf/" + route + "#frame")
                tab.click("#share-close")
                check_frame(tab)
                check_frame_project(tab)
                if route == "de/spl8-oeffnen/":
                    tab.goto(base + route)
                    tab.get_by_role("button", name="Beispielschaltung öffnen", exact=True).click()
                    search = tab.get_by_role("searchbox", name="Text suchen", exact=True)
                    expect(search).to_have_attribute("placeholder", "Text suchen")
                    search.fill("330")
                    expect(tab.locator("#match")).to_have_text("1 / 1")
                    print("PASS  German quick start, public demo search for 330 returns 1 / 1")
                tab.goto(base + route + "?test=paper#a4")
                check_a4(tab, touch)
                tab.goto(base + route + "?test=demo#demo")
                check_demo(tab, touch)
                tab.click("#close")
                guide_link = tab.locator("#cad-help")
                expect(guide_link).to_be_visible()
                expect(guide_link).to_have_attribute("target", "_blank")
                with tab.expect_popup() as opened:
                    guide_link.click()
                other = opened.value
                expect(other.locator("#autocad")).to_be_visible()
                assert other.url.endswith("/#autocad") and "?" not in other.url
                other.close()
                expect(tab.locator("#status a[download]")).to_be_visible()
                tab.click("#view")
                tab.wait_for_selector("#drawing[open]")
                check_project(tab)
                check_search_fit(tab)
                tab.goto(base + route + "?test=variants#sheets")
                tab.wait_for_selector("#drawing[open]")
                tab.fill("#find-label", "680")
                expect(tab.locator("#sheet")).to_have_value("2")
                tab.fill("#find-label", "R1")
                expect(tab.locator("#match")).to_have_text("1 / 3")
                assert not errors, errors
                tab.close()
                print("PASS", route, width, "px, 102 mm and 34 mm, search, SVG and PDF")
        finally:
            browser.close()
            server.shutdown()


if __name__ == "__main__":
    main()
