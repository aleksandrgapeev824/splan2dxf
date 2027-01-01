"""Compare original UTF-16 labels with DXF TEXT, XDATA, FIT endpoints and SVG."""
import math
import subprocess
import unicodedata
import xml.etree.ElementTree as ET

import ezdxf

from dxf_regression import normalized
from fixtures import FONT, head, integer, label, page, points, project, text

# Keep visually similar characters distinct. No NFKC/case folding on round trip.
LABELS = (
    "Ёж ёмкость Щит №7 ПУСК СТОП Ввод 380 В 50 Гц 10 кОм 47 мкФ",
    "Ввідний ґвинт Ємність Ґ І Ї ї є і Заземлення 24 В",
    "Кіраванне Выключальнік Ў Выхад счытвальніка",
    "Қуат көзі Жерге қосу Ә Ғ Қ Ң Ө Ұ Ү Һ І",
    "R1 4k7 C2 100 nF VD1 XT1:12 PE N L1 L2 L3 GND +5 V",
    "Größe Überlast Schütz Rückleiter Auslöser 2,5 mm²",
    "Załącz wyłącznik źródło Światło Łącznik prąd łączyć",
    "Přívod síťového napětí čidlo spínač proud",
    "Entrée Sortie Régulateur d’intensité Cœur sèche-linge",
    "Señal de tensión Alimentación Protección eléctrica",
    "Tensão de alimentação Saída Proteção",
    "Güç kaynağı Çıkış GİRİŞ Şalter",
    "Điện trở Đầu nối Nguồn điện Cầu chì",
    "Τάση εξόδου Αντίσταση γείωσης ρεύμα",
    "Լարում Հոսանք Դիմադրություն",
    "ძაბვა დენი წინაღობა",
    "מתח זרם הארקה 24 וולט",
    "تأريض مصدر التغذية مقاومة ٢٤ فولت",
    "ولتاژ جریان اتصال زمین ۲۴ ولت",
    "वोल्टेज धारा प्रतिरोध",
    "แรงดันไฟฟ้า สายดิน",
    "电源 接地 电阻 电容 开关 直流 24 伏",
    "電源 接地 電阻 電容 開關 直流 24 伏",
    "電源 接地 抵抗 入力端子 スイッチ",
    "전원 접지 저항 스위치 단자대",
    "Ω Ω µ μ Δ ∆ Φ φ ϕ ° ℃ ℉ ⌀ Ø ∅ ± ∓ × ÷ · ⋅ − – ≈ ≠ ≤ ≥ ∞ √ ∠ ⊥ ∥ ⌖ ↔ ↑ ↓ → ← ⏚ ⎓ ⏻ ⚠ ⚡ ∿ ∼ ⊕ ⊗ ∫ ₂ ⁵ ⁻ ⁺ №",
    "R1 C1 L1 VD1 VT2 DA3 DD1.2 HL1 SA1 SB1 QF1 FU1 KM1 K1.1 XT1:2 X1 XP1 XS1",
    "R1 4,7 кОм ±5% C2 100 µF 16 V I₁ U₂ P=I²·R S=2,5 мм² −40…+85 °C",
    "L1 L2 L3 N PE PEN 3×400 В 50 Гц +24 V ⎓ 230 V ∿ ⏚",
    "RS-485 A+ B− DI1 DO2 AI3 AO4 4–20 мА 0–10 В TX → RX",
    "⌀6 H7 4×M5 45° Ø8 ∅ ∠90° 25 ±0,1 мм ⊥ ∥ ⌖",
    "Ё ё Й й ä é ü Č ź",
    "Ё ё Й й ä é ü Č ź",
    "10\u00a0кОм 47\u202fµF 1\u2009000 В",
    "АA ВB ЕE КK МM НH ОO РP СC ТT ХX 0O 1Il",
    "U^2 & I < 2 A   %%C %%D %%P",
)
FONTS = ("Arial", "Times New Roman", "GOST type A", "Noto Sans CJK JP")
PAIRS = ("Ёмкость", "Йод", "Пусковой", "Étage", "İleri", "Čidlo", "Überlast", "Đầu nối", "Τάση", "안전")
ROWS = [s for sample in PAIRS for s in (sample, unicodedata.normalize("NFD", sample))]


def block(align, rows=ROWS):
    x = 100 + align*900
    box = points((x, 100), (x+850, 100), (x+850, 1400), (x, 1400))
    return (head(10) + box + bytes([align]) + FONT + bytes(5) + integer(50)
            + integer(len(rows)) + b"".join(map(text, rows)) + bytes(7))


def records():
    for value in LABELS:
        for face, family in enumerate(FONTS):
            name = integer(len(family)) + bytes([len(family)]) + family.encode("ascii")
            yield label(value, face=face).replace(FONT, name, 1)


def read_labels(path):
    doc = ezdxf.readfile(path)
    audit = doc.audit()
    assert not audit.errors and not audit.fixes, (audit.errors, audit.fixes)
    entities = list(doc.modelspace().query("TEXT"))
    for e in entities:
        assert e.dxf.halign == 5 and e.dxf.insert.distance(e.dxf.align_point) > 0
    return entities


def check_rows(entities):
    assert [e.dxf.text for e in entities] == ROWS * 3
    for a, b in zip(entities[::2], entities[1::2]):
        for attr in ("insert", "align_point"):
            p, q = getattr(a.dxf, attr), getattr(b.dxf, attr)
            assert p.x == q.x and math.isclose(p.y - q.y, 4.99), (a.dxf.text, p, q)


def verify_text(exe, root):
    # A pathological cluster can exceed both DXF string limits. Check
    # consecutive, positive FIT segments even for a marks-only fragment.
    oversized = "A" + "\u0308" * 300 + "R1"
    source = root / "type.spl8"
    source.write_bytes(project(page(*records(), *map(block, range(3)), label(oversized), label("XT2"))))
    count = len(LABELS) * 4
    for profile in ([], ["--librecad"]):
        previous = None
        for lang in ("en", "ru"):
            target = root / ("type-" + lang + "".join(profile))
            subprocess.run([exe, "--quiet", "--lang", lang, *profile, "-o", target, source],
                           cwd=root, capture_output=True, check=True, timeout=30)
            path = target / "type.dxf"
            data = normalized(path.read_bytes())
            assert previous is None or previous == data, "CLI language changed DXF output"
            previous = data
            entities = read_labels(path)
            for i, e in enumerate(entities[:count]):
                assert e.dxf.text.replace("^ ", "^").replace("%%%%%%", "%%") == LABELS[i//4]
                assert e.get_xdata("SPLAN8")[-1].value == FONTS[i % 4]
                assert e.dxf.style == ("lc_opengost-ar" if profile else f"SP_ARIAL_{i % 4}")
            end = count + len(ROWS)*3
            check_rows(entities[count:end])
            spans = entities[end:-1]
            assert entities[-1].dxf.text == "XT2"
            assert "".join(e.dxf.text for e in spans) == oversized
            assert all(e.dxf.insert.x < e.dxf.align_point.x for e in spans)
            assert all(a.dxf.align_point == b.dxf.insert for a, b in zip(spans, spans[1:]))
            assert spans[-1].dxf.align_point == entities[-1].dxf.align_point
    print(f"PASS  {count} labels + {len(ROWS)*3} aligned rows, XDATA, both profiles and CLI languages")


def check_languages(tab, base):
    from playwright.sync_api import expect

    tab.goto(base + "ru/otkryt-spl8/")
    samples = ["Пуск Е\u0308ж", "Überstrom", "접지", "電源", "تأريض", "ΔU ±5%", "XT1:2", "⏚"]
    data = project(page(*map(label, samples), *map(block, range(3))))
    tab.set_input_files("#file", {"name": "type.spl8", "mimeType": "application/octet-stream", "buffer": data})
    expect(tab.locator("#drawing[open] #drawing-file")).to_have_text("type.spl8")
    for query in ["ПУСК ЁЖ", *samples[1:]]:
        tab.fill("#find-label", query)
        expect(tab.locator("#match")).to_have_text("1 / 1")
    tab.fill("#find-label", "")
    with tab.expect_download() as cad:
        tab.click("#save-cad")
    entities = read_labels(cad.value.path())
    assert [e.dxf.text for e in entities[:len(samples)]] == samples
    check_rows(entities[len(samples):])
    with tab.expect_download() as svg:
        tab.click("#save-svg")
    nodes = list(ET.parse(svg.value.path()).iter("{http://www.w3.org/2000/svg}text"))
    assert [n.text for n in nodes] == samples + ROWS * 3
    for node, e in zip(nodes, entities):
        assert math.isclose(float(node.get("textLength")), e.dxf.insert.distance(e.dxf.align_point), abs_tol=1e-6)
    tab.click("#close")
    print("PASS  Multilingual search, original text and matching widths in downloaded DXF and SVG")


def verify_decompositions(exe, root):
    # Skip repeated algorithmic Hangul cases except for boundary syllables.
    # Use a prefix so a marks-only fallback cannot hide an extra advance.
    rows = []
    for i in range(0x110000):
        if 0xac1c < i < 0xd7a3:
            continue
        c = chr(i)
        nfd = unicodedata.normalize("NFD", c)
        if c != nfd:
            rows.extend(("R" + c, "R" + nfd))
    src = root / "decompositions.spl8"
    src.write_bytes(project(page(block(0, rows))))
    subprocess.run([exe, "--quiet", src], cwd=root, capture_output=True, check=True, timeout=30)
    entities = read_labels(src.with_suffix(".dxf"))
    assert [e.dxf.text for e in entities] == rows
    for a, b in zip(entities[::2], entities[1::2]):
        assert a.dxf.align_point.x == b.dxf.align_point.x, (a.dxf.text, b.dxf.text)
    print(f"PASS  {len(rows)//2} canonical pairs with Unicode {unicodedata.unidata_version}")
