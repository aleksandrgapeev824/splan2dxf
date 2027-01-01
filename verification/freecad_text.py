"""Return one numeric text edit from a trusted, paired FreeCAD drawing (beta).

On Debian 13 with FreeCAD 1.0.0, use a new folder and a new output file:
  /usr/bin/python3 -I verification/freecad_text.py start examples/indicator.dxf job
  # Open job/edit.FCStd, change one number (same digit count), save and close.
  # Keep any suffix unchanged, e.g. 330 Ω -> 470 Ω.
  /usr/bin/python3 -I verification/freecad_text.py apply job result.dxf

Keep source.dxf, reference.FCStd and checksums unchanged. Checksums detect
accidental mismatches only. This is a DXF copy, never a change to sPlan or a BOM.
"""
import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import re
import sys
import tempfile
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import splan_freecad as bridge
from splan_freecad import require


def read(path, limit):
    require(path.is_file(), f"expected a regular file: {path}")
    with path.open("rb") as f:
        data = f.read(limit + 1)
    require(len(data) <= limit, f"file too large: {path}")
    return data


def checksums(source, reference):
    return (sha256(source).hexdigest() + "\n" + sha256(reference).hexdigest() + "\n").encode()


def snapshot(data):
    """Compare persisted state, without executing anything in the edited file."""
    with ZipFile(BytesIO(data)) as z:
        names = set(z.namelist())
        require(len(names) == len(z.infolist()) <= 1024
                and sum(i.file_size for i in z.infolist()) <= 64 << 20, "invalid or large FCStd")
        parts = {name: z.read(name) for name in names}
    parts.pop("thumbnails/Thumbnail.png", None)
    labels = {}
    xml = []
    for entry in ("Document.xml", "GuiDocument.xml"):
        raw = parts.pop(entry)
        require(b"<!DOCTYPE" not in raw and b"\0" not in raw, "unexpected XML")
        root = ET.fromstring(raw.decode("utf-8"))
        if entry == "Document.xml":
            for name in ("LastModifiedDate", "Label"):
                root.find(f"Properties/Property[@name='{name}']/String").set("value", "")
            # Merely reading Draft.Placement can mark the object touched.
            for header in root.findall("Objects/Object"):
                header.attrib.pop("Touched", None)
            for obj in root.findall("ObjectData/Object"):
                values = obj.findall("Properties/Property[@name='Text']/StringList/String")
                if not values:
                    continue
                require(len(values) == 1, "multiline text is unsupported")
                placement = obj.find("Properties/Property[@name='Placement']")
                if placement.get("status") == "2097153":
                    placement.set("status", "2097152")
                p = placement.find("PropertyPlacement")
                key = bridge.label_key(values[0].attrib["value"], p.attrib["Px"], p.attrib["Py"])
                name = obj.attrib["name"]
                require(name not in labels, "duplicate text object")
                labels[name] = key
                values[0].set("value", "")
        else:
            for camera in root.findall("Camera"):
                root.remove(camera)
            # FreeCAD may permute view providers and renumber their side files.
            views = root.find("ViewProviderData")
            views[:] = sorted(views, key=lambda obj: obj.attrib["name"])
            for view in views:
                view.tail = None
                view.attrib.pop("expanded", None)
        for node in root.iter():
            if "file" in node.attrib:
                node.set("file", sha256(parts.pop(node.attrib["file"])).hexdigest())
        xml.append(ET.tostring(root))
    require(not parts, "unexpected FCStd attachment")
    return xml, labels


def start(source, folder):
    require(source.suffix.lower() == ".dxf", "expected a splan2dxf source.dxf")
    require(not os.path.lexists(folder), "job folder already exists")
    data = read(source, 8 << 20)
    with tempfile.TemporaryDirectory(dir=folder.absolute().parent) as temp:
        home = Path(temp)
        original, model = home/"source.dxf", home/"model.dxf"
        first, ref = home/"first.FCStd", home/"reference.FCStd"
        original.write_bytes(data)
        items = bridge.prepare(original, model)
        app = bridge.setup(temp)
        bridge.build(app, model, first, *items)
        # First reload normalizes BREP serialization and FreeCAD property flags.
        doc = app.openDocument(str(first))
        try:
            doc.recompute()
            doc.saveAs(str(ref))
        finally:
            app.closeDocument(doc.Name)
        reference = read(ref, 16 << 20)
        _, labels = snapshot(reference)
        require(labels and sorted(labels.values()) == sorted(items[0]), "reference text mismatch")
        (home/"edit.FCStd").write_bytes(reference)
        (home/"checksums").write_bytes(checksums(data, reference))
        folder.mkdir()
        for item in (original, ref, home/"edit.FCStd", home/"checksums"):
            os.link(item, folder/item.name)
    print(f"Edit {folder/'edit.FCStd'} only. Save the FCStd, not a FreeCAD DXF export.")


def text_record(record):
    """A TEXT has one model-space owner. A group may also reference it."""
    codes = [k for k, _ in record]
    require(all(codes.count(k) == 1 for k in (1, 5, 8, 10, 20, 11, 21, 40, 72, 1001)),
            "missing or duplicate TEXT field")
    links = [(k, v) for k, v in record if k in (102, 330)]
    require(links[-1:] == [(330, b"17")], "missing model-space owner")
    reactors = links[:-1]
    if reactors:
        require(len(reactors) >= 3 and reactors[0] == (102, b"{ACAD_REACTORS")
                and reactors[-1] == (102, b"}")
                and all(k == 330 and re.fullmatch(b"[A-Fa-f0-9]+", v)
                        for k, v in reactors[1:-1]), "ambiguous TEXT owner")
    # A long sPlan label can span multiple TEXTs with the same source identity.
    meta = codes.index(1001)
    return dict(record), tuple(record[meta:meta+5])


def patch(data, old, new):
    """Locate exactly one TEXT insertion point, preserving even mixed line endings."""
    number = re.compile(r"[0-9]{1,16}( [^\W\d_]{1,8})?")
    a, b = number.fullmatch(old[0]), number.fullmatch(new[0])
    require(a and b and len(old[0]) == len(new[0]) and a[1] == b[1],
            "expected same-length numbers of 1-16 digits with any unit unchanged")
    lines = data.split(b"\n")
    rows = iter(s.removesuffix(b"\r") for s in (lines[:-1] if not lines[-1] else lines))
    tags = [(int(code), value) for code, value in zip(rows, rows, strict=True)]
    start = tags.index((2, b"ENTITIES")) + 1
    stop = tags.index((0, b"ENDSEC"), start)
    positions = [i for i in range(start, stop) if tags[i][0] == 0] + [stop]
    matches, identities = [], Counter()
    for i, j in zip(positions, positions[1:]):
        if tags[i] != (0, b"TEXT"):
            continue
        obj, identity = text_record(tags[i:j])
        identities[identity] += 1
        if bridge.label_key("", obj[10], obj[20])[1:] == old[1:]:
            matches.append((i, j, obj, identity))
    require(len(matches) == 1, "missing or ambiguous TEXT position")
    i, j, obj, identity = matches[0]
    require(identities[identity] == 1, "ambiguous source label or split TEXT")
    require(obj[8] in (b"SP_TEXT", b"SP_VALUE") and obj[1] == old[0].encode(), "unsupported source TEXT")
    row = tags.index((1, obj[1]), i, j) * 2 + 1
    lines[row] = new[0].encode() + lines[row][len(obj[1]):]
    return b"\n".join(lines)


def apply(folder, target):
    require(target.suffix.lower() == ".dxf" and not os.path.lexists(target), "need a NEW .dxf file")
    data = read(folder/"source.dxf", 8 << 20)
    reference = read(folder/"reference.FCStd", 16 << 20)
    require(read(folder/"checksums", 256) == checksums(data, reference),
            "source DXF or reference FCStd changed")
    before, labels = snapshot(reference)
    after, edited = snapshot(read(folder/"edit.FCStd", 16 << 20))
    require(before == after and labels.keys() == edited.keys(),
            "foreign document or unsupported geometry, placement, style or object changes")
    changed = [name for name in labels if labels[name] != edited[name]]
    require(len(changed) <= 1, "more than one label changed")
    if changed:
        name = changed[0]
        data = patch(data, labels[name], edited[name])
    with tempfile.TemporaryDirectory(dir=target.absolute().parent) as temp:
        result = Path(temp)/"result.dxf"
        result.write_bytes(data)
        actual, *_ = bridge.prepare(result, Path(temp)/"check.dxf")
        require(sorted(actual) == sorted(edited.values()), "output label check failed")
        os.link(result, target)
    if changed:
        old, x, y = labels[name]
        print(f"TEXT at ({x}, {y}) mm: {old} -> {edited[name][0]}")
        print("Check FIT spacing and update the parts list and sPlan source separately.")
    else:
        print("No text changes. Wrote a byte-for-byte DXF copy.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("start", "apply"))
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        (start if args.action == "start" else apply)(args.source, args.destination)
    except (ValueError, KeyError, IndexError, AttributeError, RuntimeError,
            ImportError, OSError, BadZipFile, ET.ParseError, zlib.error) as exc:
        parser.exit(1, f"Cannot {args.action}: {exc}\n")
