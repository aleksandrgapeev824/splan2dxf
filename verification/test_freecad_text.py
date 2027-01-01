"""Run /usr/bin/python3 -I verification/test_freecad_text.py examples on Debian 13."""
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import freecad_text as beta


def start(path, job):
    run = subprocess.run([sys.executable, "-I", beta.__file__, "start", path, job],
                         capture_output=True, text=True, timeout=90)
    if run.returncode:
        raise RuntimeError(run.stderr + run.stdout)


def expect_refusal(job, reason):
    out = job/"bad.dxf"
    try:
        beta.apply(job, out)
    except ValueError as exc:
        assert reason in str(exc), str(exc)
        assert not out.exists()
        return
    raise AssertionError(reason)


def check_example(folder, home):
    src = folder/"indicator.dxf"
    data = src.read_bytes()
    job, edit = home/"job", home/"job/edit.FCStd"
    start(src, job)
    ref = (job/"reference.FCStd").read_bytes()
    control, changed = home/"control.dxf", home/"changed.dxf"
    app = beta.bridge.setup(str(home))
    doc = app.openDocument(str(edit))
    doc.recompute()
    doc.save()
    app.closeDocument(doc.Name)
    beta.apply(job, control)
    assert control.read_bytes() == data
    doc = app.openDocument(str(edit))
    doc.recompute()
    resistors = sorted((o.Placement.Base.y, o.Name) for o in doc.Objects
                       if "Text" in o.PropertiesList and o.Text == ["330"])
    assert len(resistors) == 3 and 245 < resistors[-1][0] < 246
    top = resistors[-1][1]
    doc.getObject(top).Text = ["470"]
    doc.recompute()
    doc.save()
    app.closeDocument(doc.Name)
    doc = app.openDocument(str(edit))
    doc.recompute()
    assert doc.getObject(top).Text == ["470"]
    app.closeDocument(doc.Name)
    beta.apply(job, changed)
    # Independent byte oracle for this public fixture, including all non-model data.
    marker = b"\r\n  1\r\n330\r\n"
    assert data.count(marker) == 3
    assert changed.read_bytes() == data.replace(marker, marker.replace(b"330", b"470"), 1)
    try:
        beta.apply(job, control)
    except ValueError as exc:
        assert "NEW" in str(exc)
    else:
        raise AssertionError("overwritten control")
    assert control.read_bytes() == data

    def reject(edit_op, reason):
        edit.write_bytes(ref)
        doc = app.openDocument(str(edit))
        try:
            obj = doc.getObject(top)
            obj.Text = ["470"]
            edit_op(doc, obj)
            doc.recompute()
            doc.save()
        finally:
            app.closeDocument(doc.Name)
        expect_refusal(job, reason)

    reject(lambda d, t: setattr(t, "Text", ["4k7"]), "same-length")
    reject(lambda d, t: setattr(t, "Text", ["1200"]), "same-length")
    reject(lambda d, t: setattr(t, "Text", ["470", "Ω"]), "multiline")
    reject(lambda d, t: setattr(d.getObject(resistors[0][1]), "Text", ["220"]), "more than one")
    reject(lambda d, t: setattr(t.ViewObject, "FontSize", 8.0), "unsupported")
    reject(lambda d, t: setattr(t.Placement.Base, "x", 75.0), "unsupported")
    reject(lambda d, t: d.removeObject(resistors[0][1]), "unsupported")
    reject(lambda d, t: setattr(d.SPlanMarkers, "Shape", d.SP_WIRE.Shape), "unsupported")

    _, labels = beta.snapshot(ref)
    for old, new, reason in [
        (b"206.38461730957033", b"245.3846173095703", "ambiguous TEXT position"),
        (b"1071\r\n13612", b"1071\r\n12316", "split TEXT"),
        (b" 20\r\n245.3846173095703", b" 20\r\n1\r\n 20\r\n245.3846173095703", "duplicate"),
        (b"330\r\n17\r\n", b"330\r\nAF\r\n330\r\n17\r\n", "owner"),
    ]:
        assert old in data
        try:
            beta.patch(data.replace(old, new), labels[top], ("470", *labels[top][1:]))
        except ValueError as exc:
            assert reason in str(exc), str(exc)
        else:
            raise AssertionError(reason)
    start(src, home/"other")
    edit.write_bytes((home/"other/edit.FCStd").read_bytes())
    expect_refusal(job, "foreign")
    (job/"source.dxf").write_bytes(changed.read_bytes())
    expect_refusal(job, "source DXF")
    (job/"source.dxf").write_bytes(data)
    (job/"reference.FCStd").write_bytes(edit.read_bytes())
    expect_refusal(job, "reference FCStd")
    assert src.read_bytes() == data
    print("Verified unchanged control, R1 edit, untouched neighbours and unsupported edits")

    # Independent drawing with a unit suffix, LF line endings and coloured fills.
    demo = home/"demo.dxf"
    source = (folder/"demo.dxf").read_bytes().replace(b"\r\n", b"\n")
    demo.write_bytes(source)
    job = home/"second"
    start(demo, job)
    doc = app.openDocument(str(job/"edit.FCStd"))
    text, = (o for o in doc.Objects if "Text" in o.PropertiesList and o.Text == ["330 Ω"])
    text.Text = ["820 Ω"]
    doc.recompute()
    doc.save()
    app.closeDocument(doc.Name)
    beta.apply(job, home/"second.dxf")
    assert (home/"second.dxf").read_bytes() == source.replace("330 Ω".encode(), "820 Ω".encode())
    print("Verified second drawing with unchanged suffix")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check_example(Path(sys.argv[1]).resolve(), Path(tmp))
