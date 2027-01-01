"""Audit generated test projects with an independent DXF reader and XML checks for XLSX."""
import argparse
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
import zlib

import ezdxf

sys.dont_write_bytecode = True
from eskd import check_dxf
from fixtures import (EDGE_TEXT, PIXEL, ROWS, bitmap, integer, legacy7_project, line,
                      malformed, oval, page, part, points, project, text, valid)


def check(ok, why):
    if not ok:
        raise AssertionError(why)


def near(values, expected):
    got = list(values)
    check(len(got) == len(expected) and
          all(math.isclose(a, b, abs_tol=1e-7, rel_tol=0) for a, b in zip(got, expected)),
          f"Got {got}, expected {expected}")


def read_dxf(path, source):
    lines = path.read_bytes().splitlines()
    check(len(lines) % 2 == 0 and lines[-1] == b"EOF", "Incomplete DXF")
    check(b"QA_LINK_FIELD" not in lines, "Source hyperlink copied")
    handles = [int(lines[i+1], 16) for i in range(0, len(lines), 2)
               if lines[i].strip() in (b"5", b"105") and lines[i-1] != b"$HANDSEED"]
    check(len(handles) == len(set(handles)), "Duplicate DXF handle")
    doc = ezdxf.readfile(path)
    check(int(doc.header["$HANDSEED"], 16) > max(handles), "Invalid next handle")
    audit = doc.audit()
    check(not audit.errors and not audit.fixes, f"DXF audit: {audit.errors}, {audit.fixes}")
    check(doc.dxfversion == "AC1024" and doc.units == 4, "Expected DXF 2010 in mm")
    check(doc.layers.get("SP_HIDDEN").is_off(), "Hidden layer is enabled")
    check("SPLAN8" in doc.appids, "Missing XDATA registration")
    w, h = {"ovals": (1189, 841), "frame": (594, 420), "two_002": (210, 297), "three_002": (420, 297),
            "three_003": (367, 333)}.get(path.stem, (297, 210))
    near(doc.header["$EXTMIN"], (0, 0, 0))
    near(doc.header["$EXTMAX"], (w, h, 0))
    near(doc.header["$LIMMIN"], (0, 0))
    near(doc.header["$LIMMAX"], (w, h))
    model = doc.modelspace()
    layout = doc.layout()
    for space, area in ((model, 2), (layout, 5)):
        near((space.dxf.paper_width, space.dxf.paper_height), (w, h))
        check(space.dxf.plot_type == area, f"Wrong plot area for {space.name}")
    viewport, = layout.query('VIEWPORT[layer=="SP_VIEW"]')
    near((viewport.dxf.width, viewport.dxf.height, viewport.dxf.view_height), (w, h, h))
    entities = list(model)
    for e in entities:
        check(e.dxf.layer in doc.layers, f"Unknown layer {e.dxf.layer}")
        address, kind, role, index, *_ = [tag.value for tag in e.get_xdata("SPLAN8")]
        check(0 <= address < len(source) and (kind in (-1, -2) or source[address] == kind),
              "Source offset or record type changed")
        check(role and index >= 0, "Invalid role or sub-index")
    for name, group in doc.groups:
        check(len(group) and all(group.dxf.handle in e.get_reactors() for e in group),
              f"Missing reciprocal group link in {name}")
    return doc, entities


def verify(path, source):
    doc, items = read_dxf(path, source)
    name = path.stem
    texts = [e for e in items if e.dxftype() == "TEXT"]
    labels = [e.dxf.text for e in texts]
    check(all(e.dxf.halign == 5 and e.dxf.style in doc.styles for e in texts),
          "Missing text style or FIT alignment")
    kinds = [e.dxftype() for e in items]
    if name in ("wire", "two_001", "three_003"):
        wire, = items
        height = 333 if name == "three_003" else 210
        near(wire.dxf.start, (15, height-24, 0))
        near(wire.dxf.end, (36.5, height-25, 0))
        check(wire.dxf.layer == "SP_WIRE" and wire.dxf.lineweight == 20, "Stroke")
    elif name == "text":
        check(labels == ["Секция № 2 — ΔU ± 5 мВ", "Поворот 90°", "Обратно", "Наклон",
                         "12", " 🔧 GND — Ω  ", "A1", "B2"], "Unicode or dynamic text")
        near([e.dxf.rotation for e in texts[:4]], (0, 90, 180, 333.434948822922))
        near(texts[0].dxf.insert, (10.3, 196.5, 0))
        near(texts[0].dxf.align_point, (29.7, 196.5, 0))
    elif name in ("part", "hidden", "nested", "three_001"):
        nested = name == "nested"
        check(labels == ["A1", "K8", "24 В"] * (2 if nested else 1), "Component text")
        index = {e.dxf.handle: i for i, e in enumerate(items)}
        groups = sorted(sorted(index[e.dxf.handle] for e in g) for _, g in doc.groups)
        expected = ([list(range(9)), [1, 2], [1, 2, 3, 4], [5, 6], [5, 6, 7, 8]]
                    if nested else [[0, 1], [0, 1, 2, 3]])
        check(groups == sorted(expected), "Nested group membership")
        fields = ["SP_HIDDEN"]*2 if name == "hidden" else ["SP_ID", "SP_VALUE"]
        check([e.dxf.layer for e in texts[:3]] == ["SP_PIN"]+fields, "Component visibility")
    elif name == "styles":
        check([e.dxf.style for e in texts] == [f"SP_ARIAL_{i}" for i in range(4)], "Styles")
        check(all(e.dxf.true_color == 0x196b4a for e in texts), "Text color")
        a, b, c, d, e, f = items[4:]
        check(a.dxf.true_color == 0x123456 and b.dxf.color == c.dxf.color == 1, "Stroke colors")
        check([v.dxf.linetype for v in (b, d, e)] == ["SP_DASH", "SP_DOT_5", "SP_DOT_6"],
              "Linetypes")
        check(f.dxf.lineweight == 60, "Line weight")
    elif name == "ends":
        by_role = {}
        for e in items:
            by_role.setdefault(e.get_xdata("SPLAN8")[2].value, []).append(e)
        check(len(by_role["marker_mask"]) == 5, "Missing hollow marker masks")
        check(all(e.dxf.layer == "SP_MARK" for role, group in by_role.items()
                  if role != "path" for e in group), "Marker layer")
        circle, = by_role["open_circle"]
        near(circle.dxf.center, (10.6, 190, 0))
        near([circle.dxf.radius], [.6])
        square, = by_role["open_square"]
        check(square.closed and len(square) == 4, "Square outline")
        filled, = by_role["filled_square"]
        near(filled.dxf.vtx0, (10, 179.4, 0))
        near(filled.dxf.vtx3, (11.2, 180.6, 0))
        bar, = by_role["bar"]
        near(bar.dxf.start, (30, 179.4, 0))
        near(bar.dxf.end, (30, 180.6, 0))
        a, b = by_role["reverse_arrow"]
        near(a.dxf.vtx0, (12.04, 170, 0))
        near(b.dxf.vtx0, (27.96, 170, 0))
        diamond, = by_role["open_diamond"]
        solid, = by_role["filled_diamond"]
        check(solid.dxftype() == "SOLID" and len(solid.vertices()) == 4, "Filled diamond")
        # ezdxf returns the actual perimeter, accounting for DXF SOLID vertex order.
        for point, target in zip(solid.vertices(), [(30, 140), (29.4, 140.6),
                                                     (28.8, 140), (29.4, 139.4)]):
            near(point, (*target, 0))
        first, last = by_role["open_reverse_arrow"]
        for outline, vertices in [
            (diamond, [(10, 140), (10.6, 139.4), (11.2, 140), (10.6, 140.6)]),
            (first, [(40, 177.96), (40.54, 180), (39.46, 180)]),
            (last, [(40, 162.04), (39.46, 160), (40.54, 160)]),
        ]:
            check(outline.closed and len(outline) == len(vertices), "Open marker outline")
            mask = items[items.index(outline)-1]
            check(mask.dxftype() == "WIPEOUT", "Missing mask before marker")
            boundary = mask.boundary_path_wcs()
            check(len(boundary) == len(vertices)+1, "Marker mask closure")
            for point, masked, target in zip(outline.vertices(), boundary, vertices):
                near(point, target)
                near(masked, (*target, 0))
            near(boundary[-1], boundary[0])
        wire = items[-1]
        check(wire.dxf.linetype == "SP_DASH_2" and wire.dxf.flags & 128,
              "Dashed line continuity")
        near(doc.linetypes.get("SP_DASH_2").simplified_line_pattern(), (2.7, 1.2))
    elif name == "marks":
        check(kinds.count("SOLID") == 1 and kinds.count("HATCH") == 4
              and kinds.count("WIPEOUT") == 1, "Marker count")
        arrow, = [e for e in items if e.get_xdata("SPLAN8")[2].value == "open_arrow"]
        check(arrow.closed and len(arrow) == 3, "Hollow arrow outline")
        wings = [e for e in items if e.dxftype() == "LWPOLYLINE" and e.dxf.layer == "SP_MARK" and not e.closed]
        check(len(wings) == 2 and all(len(e) == 3 for e in wings), "Missing open arrow arms")
        near(wings[0].get_points("xy")[1], (10, 180))
        for e, center, radius in zip(items[-2:], ((40, 160), (52, 155)), (.6, 1.5)):
            check(e.dxf.layer == "SP_DOT", "Junction layer")
            first, second = e.paths[0].edges
            for arc in (first, second):
                near(arc.center, center)
                near([arc.radius], [radius])
            near([first.start_angle, first.end_angle, second.start_angle, second.end_angle],
                 [0, 180, 180, 360])
    elif name == "shapes":
        check(kinds == "LWPOLYLINE WIPEOUT LWPOLYLINE HATCH HATCH LWPOLYLINE CIRCLE HATCH CIRCLE".split(),
              "Shape draw order")
        check(items[0].closed and len(items[0]) == 4, "Rectangle")
        near(items[1].boundary_path_wcs()[0], (10, 200, 0))
        check(items[3].paths[0].is_closed and len(items[3].paths[0].vertices) == 3, "Triangle")
        near(items[6].dxf.center, (30, 170, 0))
        near([items[6].dxf.radius, items[8].dxf.radius], (2, 2))
    elif name == "curves":
        spline, fallback, oval, arc = items
        check(spline.dxf.degree == 3 and len(spline.control_points) == 4, "Cubic spline")
        near(spline.knots, (0, 0, 0, 0, 1, 1, 1, 1))
        check(not fallback.closed and oval.closed and not arc.closed, "Curve closure")
    elif name == "columns":
        check(labels == [s for s in ROWS if s]*3, "Multiline content")
        near([texts[i].dxf.insert.y-texts[i+1].dxf.insert.y for i in (0, 5, 10)], [5.7884]*3)
        near([(texts[i].dxf.insert.x+texts[i].dxf.align_point.x)/2 for i in range(10, 15)], [69]*5)
    elif name == "raster":
        check(kinds == ["IMAGE", "LINE", "IMAGE"], "Bitmap ordering")
        bmp, = path.parent.glob("*.bmp")
        check(bmp.read_bytes() == PIXEL, "Extracted bitmap bytes")
        for image in (items[0], items[-1]):
            check(image.image_def.dxf.filename == bmp.name, "Image file reference")
            reactor = doc.entitydb[image.dxf.image_def_reactor_handle]
            check(reactor.dxf.image_handle == image.dxf.handle and
                  reactor.dxf.handle in image.image_def.get_reactors(), "Image link")
            near(image.dxf.insert, (10, 195, 0))
            near(image.dxf.u_pixel, (20, 0, 0))
            near(image.dxf.v_pixel, (0, 5, 0))
    elif name == "negative":
        near(items[0].get_points("xy")[0], (-4, 220))
        near(items[0].get_points("xy")[-1], (-5.5, 8))
    elif name == "literal":
        spans = {}
        for e in texts:
            check(max(len(e.dxf.text.encode(k)) for k in ("utf-8", "utf-16-le")) <= 250,
                  "Oversized TEXT")
            parts = spans.setdefault(e.get_xdata("SPLAN8")[0].value, [])
            if parts:
                near(parts[-1].dxf.align_point, e.dxf.insert)
            parts.append(e)
        recovered = tuple("".join(e.plain_text() for e in parts) for parts in spans.values())
        check(recovered == EDGE_TEXT and kinds[-1] == "LINE", "Literal or split label changed")
    elif name == "collapsed":
        check(kinds == ["HATCH", "LINE"] and items[0].dxf.layer == "SP_MARK",
              "Zero-length paths or missing round marker")
    elif name == "mirror":
        check(labels == ["ABC"] and texts[0].dxf.text_generation_flag == 4, "Reflected label")
    elif name == "empty":
        check(not items, "Unexpected items on empty sheet")
    else:
        check(labels == [{"two_002": "Б", "three_002": "Два", "frame": "Проба",
                          "Пример с пробелом": "Файл с пробелами"}[name]], "Sheet label")


def verify_ovals(exe, root):
    """Even if the two stored angles coincide, a tiny arc must keep its endpoints."""
    center = (5000, 4000)

    def samples(cx, cy, rx, ry, start=0, end=math.tau, steps=64):
        angles = (start + (end - start) * i / steps for i in range(steps + 1))
        # Compare against the actual float32 coordinates saved in the SPL8.
        data = points(*((cx + rx * math.cos(a), cy + ry * math.sin(a)) for a in angles))
        return list(struct.iter_unpack("<ff", data))

    end = math.tau - 5e-6
    short_end = math.pi + 8e-6
    short = samples(1000, 1000, 1000, 1000, math.pi, short_end, 3)
    rounded_end = math.pi + 1.6e-7
    check(struct.pack("<f", math.pi) == struct.pack("<f", rounded_end), "Expected equal stored angles")
    rounded = samples(1000, 1000, 1000, 1000, math.pi, rounded_end, 6)
    gap = samples(*center, 3500, 3500, end=end)
    ellipse = samples(*center, 3500, 3499.5)
    circle = samples(*center, 3500, 3500)
    source = project(page(
        oval(short, (1000, 1000), start=math.pi, end=short_end),
        oval(rounded, (1000, 1000), start=math.pi, end=rounded_end),
        oval(gap, center, end=end),
        oval(ellipse, center, end=math.tau, clear=0, fill=255),
        oval(circle, center, end=math.tau, clear=0, fill=255),
        width=1189, height=841))
    asset = root / "ovals.spl8"
    asset.write_bytes(source)
    subprocess.run([exe, "--quiet", asset], cwd=root, check=True, capture_output=True, timeout=30)
    check(asset.read_bytes() == source, "SPL8 input changed")
    _, items = read_dxf(asset.with_suffix(".dxf"), source)
    kinds = [item.dxftype() for item in items]
    check(kinds == ["LWPOLYLINE"] * 3 + "HATCH LWPOLYLINE HATCH CIRCLE".split(),
          f"Unexpected arc, ellipse or circle geometry: {kinds}")
    tiny, same_angles, almost, fill, outline, disk, ring = items
    check(not any(arc.closed for arc in (tiny, same_angles, almost)) and outline.closed,
          "Incorrect arc or ellipse closure")
    path, = fill.paths
    check(path.is_closed and fill.dxf.solid_fill, "Ellipse fill must be a closed solid hatch")
    for vertices, saved in ((tiny.vertices(), short), (same_angles.vertices(), rounded),
                            (almost.vertices(), gap), (outline.vertices(), ellipse[:-1]),
                            (path.vertices, ellipse[:-1])):
        for point, (x, y) in zip(vertices, saved, strict=True):
            near(point[:2], (x / 10, 841 - y / 10))
    near(ring.dxf.center, (500, 441, 0))
    check(math.isclose(ring.dxf.radius, 350, abs_tol=5e-5), "Circle radius changed")
    first, second = disk.paths[0].edges
    for arc in (first, second):
        near(arc.center, (500, 441))
        near([arc.radius], [ring.dxf.radius])
    near((first.start_angle, first.end_angle, second.start_angle, second.end_angle), (0, 180, 180, 360))
    print("PASS  Three open arcs, 700 x 699.9 mm ellipse and 700 mm circle with matching fills")


    # SPL7 stores a shorter tail. The following label catches record misalignment.
    center7 = (900, 900)
    tiny7 = samples(*center7, 900, 900, math.pi, rounded_end, 6)
    gap7 = samples(*center7, 900, 900, end=end, steps=48)
    oval7 = samples(*center7, 900, 899.9, steps=48)[:-1]
    ring7 = samples(*center7, 900, 900, steps=48)[:-1]
    source = legacy7_project(("Лист", "Ключ"), before_caption=(
        oval(tiny7, center7, start=math.pi, end=rounded_end, legacy=True),
        oval(gap7, center7, end=end, legacy=True),
        oval(oval7, center7, legacy=True),
        oval(ring7, center7, legacy=True)))
    asset = root / "legacy-ovals.spl7"
    asset.write_bytes(source)
    subprocess.run([exe, "--quiet", "--encoding", "1251", asset], cwd=root,
                   check=True, capture_output=True, timeout=30)
    _, items = read_dxf(asset.with_suffix(".dxf"), source)
    check([e.dxftype() for e in items] == ["LWPOLYLINE"] * 3 + ["CIRCLE", "TEXT"], "SPL7 contours")
    check([e.closed for e in items[:3]] == [False, False, True], "SPL7 closure")
    for poly, saved in zip(items[:3], (tiny7, gap7, oval7), strict=True):
        for point, (x, y) in zip(poly.vertices(), saved, strict=True):
            near(point[:2], (x / 10, 210 - y / 10))
    near(items[3].dxf.center, (90, 120, 0))
    check(math.isclose(items[3].dxf.radius, 90, abs_tol=1e-5), "SPL7 radius")
    check(items[4].dxf.text == "Ключ" and asset.read_bytes() == source, "SPL7 label or source changed")
    print("PASS  SPL7 open arcs, ellipse, circle and following CP1251 label")


def verify_workbook(exe, root):
    """Check the actual executable, including the packaged Windows build in CI."""
    def component(ref, value, visible=True):
        return part(visible).replace(text("K8"), text(ref)).replace(text("24 В"), text(value))

    literal = component("0012", "=1+1")
    first = page(part(), component("R1", "0010"), component("PRIVATE1", "PRIVATE2", False),
                 component("", "10"), component("X?", "10"), component("Z1", ""),
                 component("D1", "02/03"), component("d1", "02/03"), component("R5", "DNP"))
    third = page(literal, literal, component("R2", "0010"), component("C1", "0010"),
                 component("R1", "0010"), component("R3", "02/03"), component("R4", "10"))
    asset = root / "схема.spl8"
    asset.write_bytes(project(first, page(component("OMITTED1", "OMITTED2")), third))
    subprocess.run([exe, "--quiet", "--lang", "ru", "--xlsx", "--sheets", "3,1", asset],
                   cwd=root, capture_output=True, check=True, timeout=30)
    with zipfile.ZipFile(root / "схема_parts.xlsx") as book:
        check(book.testzip() is None, "Workbook CRC")
        for path in book.namelist():
            data = book.read(path)
            check(b"PRIVATE" not in data and b"OMITTED" not in data, f"Hidden or unselected field in {path}")
        names = ET.fromstring(book.read("xl/workbook.xml")).findall("{*}sheets/{*}sheet")
        check([s.get("name") for s in names] == ["Компоненты", "Количество"], "Workbook tabs")
        detail, counts = (ET.fromstring(book.read(f"xl/worksheets/sheet{i}.xml")) for i in (1, 2))

    for sheet in (detail, counts):
        check(sheet.find(".//{*}f") is None, "Formula in component text")
    cells = {c.get("r"): "".join(c.itertext()) for c in detail.findall(".//{*}c")}
    check([cells[f"A{i}"] for i in range(2, 18)] == ["3"] * 7 + ["1"] * 9, "Workbook sheet order")
    check(cells["C2"] == "0012" and cells["D2"] == "=1+1", "Literal component fields changed")
    check(cells["G2"] == cells["G3"] == "Повтор обозначения" and not cells["G4"], "Review flags")

    # Quantities must be numbers. References and date-like values must remain strings.
    rows = []
    for row in counts.findall("{*}sheetData/{*}row")[1:]:
        values = {}
        for cell in row.findall("{*}c"):
            col = cell.get("r")[0]
            value = "".join(cell.itertext())
            if value:
                kind = "n" if col in "AD" else "inlineStr"
                check(cell.get("t", "n") == kind, f"Wrong data type at {cell.get('r')}")
            values[col] = value
        rows.append(tuple(values.get(c, "") for c in "ABCDEF"))
    check([row[:5] for row in rows if not row[5]] == [
        ("3", "R", "0010", "2", "R2, R1"),
        ("3", "C", "0010", "1", "C1"),
        ("3", "R", "02/03", "1", "R3"),
        ("3", "R", "10", "1", "R4"),
        ("1", "K", "24 В", "1", "K8"),
        ("1", "R", "0010", "1", "R1"),
    ], "Unexpected grouping, value or sheet order")
    flagged = [row for row in rows if row[5]]
    check([row[4] for row in flagged] == ["0012", "0012", "", "", "X?", "Z1", "D1", "d1", "R5"]
          and all(not row[3] for row in flagged), "Ambiguous components must be listed separately without quantity")
    check(rows[0][2] == rows[1][2] == "=1+1" and not flagged[2][2], "Changed text or hidden value")


def verify_cad_samples(exe, root):
    """Replay the geometry from the two Core Console reports in an independent DXF reader."""
    examples = Path(__file__).resolve().parents[1] / "examples"
    out = root / "cad"
    subprocess.run([exe, "--quiet", "-o", out, examples / "demo.spl8", examples / "indicator.spl8"],
                   cwd=root, check=True, timeout=30, stdout=subprocess.DEVNULL)
    demo = ezdxf.readfile(out / "demo.dxf")
    model = demo.modelspace()
    check(demo.units == 4 and len(model) == 26 and len(model.query("TEXT")) == 8
          and len(demo.groups) == 3, "Unexpected demo inventory")
    near((demo.entitydb["104"].dxf.center.distance(demo.entitydb["105"].dxf.center),), (34,))

    # Save and reopen a working copy. A GROUP moves the symbol, not its wires.
    resistor = demo.groups.get("GROUP_0008E5")
    check({e.dxf.handle for e in resistor} == {"10F", "110", "111", "112"}, "R1 group changed")
    value = demo.entitydb["112"]
    check(value.dxf.text == "330 Ω", "Unexpected R1 value")
    before = value.dxf.insert
    value.dxf.text = "220 Ω"
    for entity in resistor:
        entity.translate(5, 0, 0)
    moved = out / "moved.dxf"
    demo.saveas(moved)
    demo = ezdxf.readfile(moved)
    value = demo.entitydb["112"]
    check(value.dxf.text == "220 Ω", "R1 edit lost after reopening")
    near(value.dxf.insert, before + (5, 0, 0))
    wire_end = demo.entitydb["101"].dxf.end
    left = min(x for x, _ in demo.entitydb["110"].vertices())
    near(wire_end, (74, 54, 0))
    near((left, left - wire_end.x), (79, 5))

    a4 = ezdxf.readfile(out / "indicator.dxf")
    model = a4.modelspace()
    check(a4.units == 4 and len(model) == 162 and len(a4.groups) == 11, "Unexpected A4 inventory")
    check_dxf(a4)
    terminals = {c.dxf.handle: c.dxf.center for c in model.query("CIRCLE")}
    near(terminals["164"], (36, 255, 0))
    near(terminals["168"], (36, 153, 0))
    near((terminals["164"].distance(terminals["168"]),), (102,))
    labels = [e.dxf.text for e in model.query("TEXT")]
    svg = ET.parse(examples / "indicator.svg")
    check(len(labels) == 66 and labels == [n.text for n in svg.findall(".//{*}text")],
          "A4 labels differ from the reference SVG")
    print("PASS  DXF terminals 34 and 102 mm, R1 gap 5 mm, A4 groups and 66 SVG labels")


def verify_powershell(exe, root):
    """Run the German quick start in the extracted folder, suppressing the GUI dialog."""
    check(exe.name == "SPlan8ToDXF.exe", "Expected the packaged Windows executable")
    drawing = root / "Plan mit Leerzeichen.spl7"
    caption = "Größe 10 µF"
    source = legacy7_project(("Prüfung", caption), encoding="cp1252")
    drawing.write_bytes(source)
    command = (r'.\SPlan8ToDXF.exe --quiet --encoding 1252 "$env:TEST_DRAWING" | Out-Null'
               r'; exit $LASTEXITCODE')
    subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-Command", command],
                   cwd=exe.parent, env={**os.environ, "TEST_DRAWING": str(drawing)},
                   check=True, timeout=30)
    check(drawing.read_bytes() == source, "Changed SPL7 input")
    doc = ezdxf.readfile(drawing.with_suffix(".dxf"))
    labels = [item.dxf.text for item in doc.modelspace().query("TEXT")]
    check(labels == [caption], f"Wrong CP1252 text in DXF: {labels!r}")
    print("PASS  PowerShell quick start, quoted SPL7 path with spaces and Windows-1252 DXF text")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("converter", type=Path)
    parser.add_argument("--powershell", action="store_true", help="Also check the Windows ZIP quick start in pwsh")
    options = parser.parse_args()
    exe = options.converter.resolve()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        if options.powershell:
            verify_powershell(exe, root)
        good = dict(valid())
        bad = dict(malformed())
        src = root / "inputs"
        out = root / "outputs"
        src.mkdir()
        for name, data in good.items():
            (src / f"{name}.spl8").write_bytes(data)
        subprocess.run([exe, "--quiet", "-o", out, src], check=True, cwd=root, timeout=60,
                       stdout=subprocess.DEVNULL)
        expected = {}
        for name, data in good.items():
            check((src / f"{name}.spl8").read_bytes() == data, f"Changed input {name}")
            n = {"two": 2, "three": 3}.get(name, 1)
            for i in range(1, n+1):
                expected[name if n == 1 else f"{name}_{i:03d}"] = data
        check({p.stem for p in out.glob("*.dxf")} == set(expected), "Wrong output file set")
        for name, data in expected.items():
            try:
                verify(out / f"{name}.dxf", data)
            except Exception as exc:
                raise RuntimeError(f"{name}: {exc}") from exc
        # Exercise the actual packaged binary in both LibreCAD modes.
        for zipped in (False, True):
            target = root / ("lc-zip" if zipped else "lc")
            args = [exe, "--quiet", "--librecad", "-o", target]
            subprocess.run(args + (["--zip"] if zipped else []) + [src / "styles.spl8"],
                           check=True, cwd=root, capture_output=True, timeout=30)
            path = target / "styles.dxf"
            if zipped:
                with zipfile.ZipFile(target / "styles.zip") as z:
                    path.write_bytes(z.read("Sheet_001.dxf"))
            doc, items = read_dxf(path, good["styles"])
            check("lc_opengost-ar" in doc.styles and "SP_ARIAL_0" not in doc.styles,
                  "LibreCAD font table")
            check([e.dxf.style for e in items if e.dxftype() == "TEXT"] == ["lc_opengost-ar"] * 4,
                  "LibreCAD font override")
            check([items[i].dxf.linetype for i in (5, 7, 8)] == ["DASHED2", "DOT2", "DOT"],
                  "LibreCAD line patterns")
            check(all(n in doc.linetypes for n in ("DASHED", "DASHED2", "DOT2", "DOT")),
                  "Missing LibreCAD linetype")
        print("PASS  LibreCAD text style in DXF and ZIP")
        # Validate the archive produced by the actual executable with a
        # second ZIP implementation. All images must resolve after a move.
        bundle = root / "bundles"
        archive_src = src / "перенос.spl8"
        raster = bitmap(zlib.compress(integer(len(PIXEL)) + PIXEL))
        payload = project(page(line(), raster), page(raster, footer=104))
        archive_src.write_bytes(payload)
        args = [exe, "--quiet", "--zip", "-o", bundle, archive_src]
        for _ in range(2):
            subprocess.run(args, cwd=root, capture_output=True, check=True, timeout=30)
        check({p.name for p in bundle.iterdir()} == {"перенос.zip", "перенос (2).zip"},
              "Unexpected output files or missing repeated ZIP")
        for index, file in enumerate(bundle.iterdir()):
            moved = root / f"moved-{index}"
            moved.mkdir()
            with zipfile.ZipFile(file) as z:
                check(z.testzip() is None and len(z.namelist()) == 3, "Archive contents or CRC")
                for name in z.namelist():
                    check(name and name == Path(name).name and name.endswith((".dxf", ".bmp")),
                          "Unexpected ZIP entry")
                    (moved / name).write_bytes(z.read(name))
            image, = moved.glob("*.bmp")
            check(image.read_bytes() == PIXEL, "Image content changed in ZIP")
            for n in (1, 2):
                _, entities = read_dxf(moved / f"Sheet_{n:03}.dxf", payload)
                picture, = [e for e in entities if e.dxftype() == "IMAGE"]
                check(picture.image_def.dxf.filename == image.name, "Broken archive reference")
        check(archive_src.read_bytes() == payload, "Changed ZIP input")
        verify_ovals(exe, root)
        verify_workbook(exe, root)
        verify_cad_samples(exe, root)
        for name, data in bad.items():
            folder = root / name
            folder.mkdir()
            target = folder / "broken.spl8"
            target.write_bytes(data)
            for flags in ([], ["--zip"], ["--xlsx"]):
                result = subprocess.run([exe, "--quiet", *flags, target], capture_output=True,
                                        cwd=folder, timeout=15)
                check(result.returncode == 1, f"{name}: unexpected status {result.returncode}")
                check(list(folder.iterdir()) == [target] and target.read_bytes() == data,
                      f"{name}: changed input or left partial output")
        print(f"PASS: {len(good)} projects, {len(expected)} audited DXFs, 2 ZIPs with 4 audited DXFs, 1 XLSX, {len(bad)} rejected inputs in all three modes")


if __name__ == "__main__":
    main()
