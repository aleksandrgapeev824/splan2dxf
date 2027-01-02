"""Measure transfer limits on synthetic sPlan files and the public examples.

Run after site/build.py. Requires Node 24 and the existing verification dependencies.
Optional --qet loads a trusted local copy of QElectroTech's tools/splan_import.
See docs/TRANSFER.md for the revisions, field hypotheses and interpretation.
No drawing is uploaded or changed. Only control failures stop the measurements.
"""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

import ezdxf

from fixtures import head, integer, label, line, page, part, points, project, text
from metadata import cases, sheet


def dimension():
    # Independent synthetic 37 mm measurement with asymmetric tolerances.
    labels = b"".join(label(s, link="")[1:] for s in ("37,0", "+0,2", "-0,1"))
    geometry = points((100, 600), (470, 600), (470, 460), (0, 0))
    return (head(14) + labels + bytes(1) + geometry + struct.pack("<dBB", -140, 0, 1)
            + text("") + text(" мм") + text("") + struct.pack("<4iBi", 15, 20, 0, 0, 0, 10))


def samples():
    segment, after = line((100, 600), (470, 600)), label("AFTER")
    control = page(segment, after)
    yield "control", project(control)
    yield "dimension", project(page(segment, dimension(), after))
    yield "multisheet", project(control, page(dimension(), segment, after))

    relay = part()
    if relay.count(text("образец")) != 1 or relay.count(text("K8")) != 1:
        raise ValueError("Update the relay field locations for the current fixture")
    first = relay.replace(text("образец"), text("STORE-A"))
    for mode in (0, 1):
        second = first.replace(text("K8"), text("K9"))
        if mode:
            second = second.replace(text("STORE-A"), text("STORE-B"))
        yield f"extras{mode}", project(page(first, second))

        tag = label("УЧ.007", link="")
        yield f"direction{mode}", project(page(tag[:-1] + bytes([mode]), line()))

        box = points((200, 400), (200, 100), (700, 100), (700, 400), (250, 400))
        rectangle = head(2) + box + bytes(9) + integer(mode) + bytes(10) + integer(1) + integer(20)
        yield f"corner{mode}", project(page(rectangle))

        # In the 102-byte footer, empty guides use 8 bytes, then 8 reserved.
        scaled = bytearray(control)
        struct.pack_into("<di", scaled, len(scaled) - 102 + 16, (1, 2)[mode], (1, 1000)[mode])
        yield f"scale{mode}", project(scaled)


def styles():
    for shape, points in [
        ("line", [(0, 2), (125, 2)]),
        ("polyline", [(0, 2), (125, 2), (175, 10)]),
    ]:
        for name, dashed, gap, along, across in [
            ("solid", 0, 0, 0, 0),
            ("dash", 1, 0, 0, 0),
            ("longitudinal", 0, 0, 1, 0),
            ("transverse", 0, 0, 0, 1),
            ("both", 0, 0, 1, 1),
            ("gap", 1, 1, 0, 0),
        ]:
            # COLORREF values are constant in all six records including controls.
            # Only the flags vary between a decorated wire and its control.
            item = bytearray(line(*points, width=4, color=0xff0000, style=dashed,
                                  start=1, end=1, size=3))
            struct.pack_into("<IB", item, -21, 0x0000ff, gap)
            struct.pack_into("<BBII", item, -10, along, across, 0x00ffff, 0x00ff00)
            yield f"{shape}-{name}", project(page(item))


def metadata_cases():
    for name, sheets, variables in cases():
        raw = project(*sheets)
        yield name, raw[:11] + integer(len(variables)) + b"".join(map(text, variables)) + raw[15:]
    for n in range(247, 252):
        yield f"description-{n}", project(sheet("A", "X" * n), sheet("B"))


def crossings():
    # Positive delta runs past the rail. Source coordinates use 0.1 mm.
    for delta in (-4, -3, -2, 0, 2, 3, 4, 8, 15, 16, 100):
        wires = [line((500, 700), (1500, 700)), line((1000, 500), (1000, 700 + delta))]
        yield f"wire{delta:+d}", project(page(*wires))
        if delta == 100:
            dot = head(8, mode=1, style=15, fill=0) + points((1000, 700))
            yield "wire-dot", project(page(*wires, dot))


def edits(pages):
    # Each edit starts with a fresh copy. Compare to a no-edit ezdxf round trip.
    for name in ("resave", "unit", "value", "letter", "terminal", "wire", "bend", "tip", "reversed",
                 "closure", "junction", "radius", "arcs", "polygon"):
        doc = ezdxf.readfile(pages / "indicator.dxf")
        model = doc.modelspace()
        if name == "unit":
            doc.units = 1
        if name == "value":
            next(e for e in model.query("TEXT") if e.dxf.text == "330").dxf.text = "470"
        if name == "letter":
            # Replace the two Latin letters with their Cyrillic lookalikes.
            next(e for e in model.query("TEXT") if e.dxf.text == "XT1").dxf.text = "ХТ1"
        if name == "terminal":
            upper, lower = sorted(model.query("CIRCLE"), key=lambda e: -e.dxf.center.y)
            if abs(upper.dxf.center.distance(lower.dxf.center) - 102) > 1e-6:
                raise ValueError("Update the terminal control for this A4 revision")
            lower.translate(0, 1, 0)
        if name == "wire":
            wire = next(e for e in model.query("LINE") if e.dxf.layer == "SP_WIRE"
                        and e.dxf.end.isclose((105, 255, 0)))
            wire.dxf.end = wire.dxf.end + (-0.3, 0, 0)
        if name in ("junction", "radius", "arcs", "polygon"):
            dot = next(e for e in model.query("HATCH") if e.dxf.layer == "SP_DOT")
            edges = dot.paths[0].edges
            if len(edges) != 2 or any(not e.center.isclose((55, 255)) or e.radius != 0.75 for e in edges):
                raise ValueError("Update the junction control for this A4 revision")
            if name == "junction":
                for edge in edges:
                    edge.center += (1, 0)
            elif name == "radius":
                for edge in edges:
                    edge.radius = 0.5
            elif name == "arcs":
                dot.discard_xdata("SPLAN8")
                edges.reverse()
            else:
                # Same layer and entity count, but not a circular boundary.
                dot.paths.clear()
                dot.paths.add_polyline_path([(54, 254), (56, 254), (55, 256)], is_closed=True)
        if name in ("bend", "tip", "reversed", "closure"):
            for entity in model:
                entity.discard_xdata("SPLAN8")
            path = next(e for e in model.query("LWPOLYLINE") if e.dxf.layer == "SP_WIRE")
            if name == "bend":
                corner = path[1].copy()
                corner[0] += 0.4
                path[1] = corner
            elif name == "tip":
                arrow = model.query("SOLID")[0]
                arrow.dxf.vtx0 = arrow.dxf.vtx0 + (0.5, 0, 0)
            elif name == "closure":
                if path.closed:
                    raise ValueError("The control wire must start open")
                path.closed = True
            else:
                for shape in model.query("LWPOLYLINE"):
                    points = list(reversed(shape.get_points()))
                    shape.set_points(points[1:] + points[:1] if shape.closed else points)
        stream = io.StringIO()
        doc.write(stream)
        yield name, stream.getvalue().encode("utf-8")


def qet_observations(modules, inputs):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(modules.resolve()))
    import splan8
    import splan_analysis

    results = {}
    for name, data in inputs.items():
        try:
            sheets = splan8.read(data).sheets
        except splan8.FormatError:
            results[name] = "FormatError"
            continue
        if name.startswith("wire"):
            analysis = splan_analysis.analyse(sheets[0], 1)
            results[name] = {"nets": len(analysis.nets), "questions": len(analysis.questions)}
        elif name in ("demo", "indicator", "variants"):
            analyses = [splan_analysis.analyse(s, i) for i, s in enumerate(sheets, 1)]
            results[name] = {"parts": sum(len(a.parts) for a in analyses),
                             "questions": sum(len(a.questions) for a in analyses)}
        else:
            results[name] = len(sheets)
    return results


def exercise(path, pages, copies):
    """Package the exact copies that passed transfer_probes.mjs, with a separate key."""
    cases = (
        ("wire", "LINE −0.3 mm", "Провод укорочен на 0,3 мм"),
        ("resave", "Unchanged after saving", "Пересохранение без правок"),
        ("letter", "Latin XT1 → Cyrillic ХТ1", "Латиница XT1 заменена кириллицей ХТ1"),
        ("bend", "LWPOLYLINE vertex +0.4 mm", "Угол провода смещён на 0,4 мм"),
        ("terminal", "XT2 +1 mm on Y, spacing 101 mm", "Клемма XT2 поднята на 1 мм, расстояние 101 мм"),
        ("reversed", "Same geometry, reverse traversal", "Обратный обход без изменения геометрии"),
        ("value", "TEXT 330 → 470", "Номинал 330 заменён на 470"),
        ("closure", "Open wire closed", "Разомкнутая полилиния замкнута"),
        ("tip", "SOLID vertex +0.5 mm", "Вершина наконечника смещена на 0,5 мм"),
        ("junction", "HATCH centre X 55 → 56 mm", "Центр точки соединения смещён вправо на 1 мм"),
        ("radius", "HATCH radius 0.75 → 0.5 mm", "Радиус точки соединения изменён с 0,75 до 0,5 мм"),
    )
    if {k for k, _, _ in cases} != set(copies) - {"unit", "arcs", "polygon"}:
        raise ValueError("Update the exercise key for the current controls")
    files = {name: (pages / name).read_bytes() for name in
             ("DXFCheck.html", "indicator.dxf", "indicator.pdf", "LICENSE", "NOTICES.txt")}
    files["START.txt"] = (
        "Extract the entire folder. Open DXFCheck.html in a desktop browser.\n"
        "Choose indicator.dxf as the original. Compare A.dxf through K.dxf one at a time.\n"
        "For each copy record the counts, changed object and evidence, or explain why it matches.\n"
        "Use the PDF to locate XT1 and XT2. Verify the spacing in CAD. Were any objects skipped?\n\n"
        "Распакуйте папку целиком. Откройте DXFCheck.html в браузере на компьютере.\n"
        "Выберите исходный indicator.dxf. По очереди сравните с ним копии от A.dxf до K.dxf.\n"
        "Запишите счётчики. Для каждой копии обоснуйте совпадение или назовите объект и правку.\n"
        "Найдите XT1 и XT2 в PDF и проверьте расстояние в САПР. Есть ли пропущенные объекты?\n"
    ).encode("utf-8-sig")
    key = ["indicator.dxf · XT1 – XT2 = 102 mm · 162 entities · 162 paired · 0 skipped", ""]
    for letter, (name, en, ru) in zip("ABCDEFGHIJK", cases, strict=True):
        files[letter + ".dxf"] = copies[name]
        key.append(f"{letter}   {en}  /  {ru}")
    # Never overwrite a teacher's existing archive or include arbitrary workspace files.
    with ZipFile(path, "x", compression=ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr("student/" + name, data)
        archive.writestr("teacher/answers.txt", ("\n".join(key) + "\n").encode("utf-8-sig"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", type=Path, default=Path("build/pages"))
    parser.add_argument("--exercise", type=Path, metavar="NEW.zip",
                        help="Save the eleven checked A4 copies, offline checker and answer key")
    parser.add_argument("--qet", type=Path, help="Trusted local tools/splan_import directory")
    args = parser.parse_args()
    if args.exercise and (args.exercise.suffix.lower() != ".zip" or args.exercise.exists()):
        parser.error("--exercise requires a new .zip file")
    for module in ("splan8.py", "splan_analysis.py"):
        if args.qet and not (args.qet / module).is_file():
            parser.error(f"Missing {args.qet / module}")
    groups = {
        "pairs": dict(samples()), "styles": dict(styles()), "metadata": dict(metadata_cases()),
        "wires": dict(crossings()), "edits": dict(edits(args.pages)),
        "examples": {name: (args.pages / (name + ".spl8")).read_bytes()
                     for name in ("demo", "indicator", "variants")},
    }
    encoded = {k: {name: base64.b64encode(data).decode("ascii") for name, data in items.items()}
               for k, items in groups.items()}
    proc = subprocess.run(["node", str(Path(__file__).resolve().with_suffix(".mjs"))],
                          cwd=args.pages, input=json.dumps(encoded), stdout=subprocess.PIPE,
                          text=True, encoding="utf-8", timeout=90, check=True)
    report = json.loads(proc.stdout)
    report["wasm_sha256"] = hashlib.sha256((args.pages / "converter.wasm").read_bytes()).hexdigest()
    if args.qet:
        report["qet"] = qet_observations(args.qet, groups["metadata"] | groups["wires"] | groups["examples"])
    if args.exercise:
        exercise(args.exercise, args.pages, groups["edits"])
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
