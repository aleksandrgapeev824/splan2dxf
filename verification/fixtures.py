"""Small synthetic sPlan records. No input files or converter imports."""
import struct
import zlib


def integer(n):
    return struct.pack("<i", n)


def text(s):
    data = s.encode("utf-16-le")
    return integer(len(data) // 2) + data


def points(*pairs):
    return b"".join(struct.pack("<ff", *point) for point in pairs)


def project(*pages):
    return (b"\x07SPLAN80" + bytes(9) + text("QA") + text("") + integer(0)
            + integer(len(pages) - 1) + b"".join(pages))


def page(*items, width=297, height=210, footer=102):
    header = text("Тест") + struct.pack("<7i", height, width, 10, 0, 0, 0, len(items)-1)
    return header + b"".join(items) + b"\xff"*8 + bytes(footer-8)


def head(kind, *, width=2, color=0, style=0, fill=0xffffff, clear=1, mode=0):
    return struct.pack("<BBBiiiiiB", kind, mode, clear, width, color, style, fill, 0, 0)


def line(*pairs, kind=4, start=0, end=0, size=0, **kw):
    pairs = pairs or ((150, 240), (365, 250))
    return (head(kind, **kw) + integer(len(pairs)-1) + points(*pairs)
            + bytes(5) + bytes((start, end, size)) + bytes(13))


BOX = ((100, 100), (300, 100), (300, 150), (100, 150))
FONT = integer(5) + b"\x05Arial"


def label(s, box=BOX, *, kind=3, face=0, color=0, link="QA_LINK_FIELD"):
    return (head(kind) + points(*box) + text(s) + FONT + bytes([face]) + integer(color)
            + integer(50) + bytes(5) + text(link) + bytes(38))


def legacy7(name, caption):
    """One SPLAN70 sheet with an ANSI title and one visible label."""
    return legacy7_project((name, caption))


def legacy7_project(*sheets, encoding="cp1251", before_caption=()):
    """SPLAN70 sheets with (name, caption) pairs in one Windows code page."""
    def string7(value):
        data = value.encode(encoding)
        return integer(len(data)) + bytes([len(data)]) + data

    def sheet(name, caption):
        title = name.encode(encoding)
        assert len(title) <= 30
        header = (bytes([len(title)]) + title.ljust(30, b"\xec") + integer(210) + integer(297)
                  + b"\x05\x00" + integer(10) + bytes(12) + integer(len(before_caption)))
        item = (head(3) + points(*BOX) + string7(caption) + FONT + bytes(5) + integer(50)
                + bytes(5) + string7("") + string7(""))
        return header + b"".join(before_caption) + item + b"\xff" * 8 + bytes(24)

    header = b"\x07SPLAN70" + bytes(7) + b"\x00\x01" + integer(0) + integer(len(sheets)-1)
    return header + b"".join(sheet(*entry) for entry in sheets)


def part(visible=True):
    group = b"\x06" + integer(1) + line() + label("", kind=11) + text("A1")
    tag = label("<ID>")[1:] + text("K8")
    value = label("24 В")[1:]
    settings = bytes((1, 0, visible, visible)) + text("Реле") + text("K")
    return (b"\x07" + integer(0) + group + tag + value + settings
            + bytes(17) + text("образец") + bytes(22))


def oval(pairs, center, end=0, *, start=0, legacy=False, **kw):
    return (head(1, **kw) + integer(len(pairs)-1) + points(*pairs)
            + struct.pack("<4f", *center, start, end) + bytes(9 if legacy else 31))


ROWS = ("PIN_11", "", "5 мВ", "М1", "W()x", "GND")


def column(align):
    x = 100 + 240*align
    box = points((x, 300), (x+220, 300), (x+220, 520), (x, 520))
    return (head(10) + box + bytes([align]) + FONT + bytes(5) + integer(29)
            + integer(len(ROWS)) + b"".join(map(text, ROWS)) + bytes(7))


PIXEL = (struct.pack("<2sIHHI", b"BM", 58, 0, 0, 54)
         + struct.pack("<IiiHHIIiiII", 40, 1, 1, 1, 24, 0, 4, 0, 0, 0, 0)
         + b"\x11\x55\x99\x00")


def bitmap(data):
    return head(9) + points(*BOX) + data + bytes(4)


EDGE_TEXT = ("x < y > z", "Шина <1>", "P=I^2·R", "10^-3", "100%%", "%%D %%P",
             "Щ" * 1023 + "🔧" + "4" * 1024, "A"*124 + "е\u0308", "Ш"*125,
             "漢"*84, "A"*255, "Б"*256, "C"*257, "A"*124 + "^2")


def valid():
    def single(*items, **kw):
        return project(page(*items, **kw))

    yield "wire", single(line())
    yield "literal", single(*(label(s) for s in EDGE_TEXT), line())
    yield "collapsed", single(line((100, 100), (100, 100)),
                              line((150, 100), (150, 100), end=5), line())
    yield "mirror", single(label("ABC", ((100, 150), (300, 150), (300, 100), (100, 100))))
    yield "text", single(
        label("Секция № 2 — ΔU ± 5 мВ"),
        label("Поворот 90°", ((100, 400), (100, 200), (150, 200), (150, 400))),
        label("Обратно", ((500, 500), (200, 500), (200, 450), (500, 450))),
        label("Наклон", ((350, 325), (550, 425), (525, 475), (325, 375))),
        label("<PAGENO>") + text("12"), label(" 🔧 GND — Ω  "), label(""), label("   "),
        label("", kind=11) + text("A1"), label("B2", kind=11) + text("IGNORED"))
    yield "part", single(part())
    yield "styles", single(
        *(label("Плата А1", face=s, color=0x4a6b19) for s in range(4)),
        line(color=0x563412), line(color=255, style=1), line(style=255),
        line(style=5), line(style=6), line(width=6))
    yield "ends", single(
        line((100, 200), (300, 200), start=4, end=8, size=2),
        line((100, 300), (300, 300), start=9, end=10, size=2),
        line((100, 400), (300, 400), (300, 400), start=11, end=11, size=2),
        line((100, 700), (100, 700), (300, 700), (300, 700), start=6, end=7, size=2),
        line((400, 300), (400, 300), (400, 500), (400, 500), start=12, end=12, size=2),
        line((100, 500), (300, 500), (300, 600), width=3, style=2))
    yield "marks", single(
        line((0, 0), (100, 0), (100, 300), start=5, end=3),
        line((155, 208), (320, 200), start=1, end=2, width=5),
        line((50, 300), (45, 300), (45, 300), start=3, end=5),
        head(8, mode=1, color=3, style=12, fill=0) + points((400, 500)),
        head(8, mode=0, width=10, color=3, style=12, fill=255) + points((520, 550)))
    yield "shapes", single(
        head(2) + points(*BOX, BOX[0]) + bytes(31),
        head(2, clear=0) + points(*BOX, BOX[0]) + bytes(31),
        head(5, clear=0, width=0, fill=0) + integer(2)
        + points((200, 300), (220, 310), (220, 290)) + bytes(27),
        head(5, clear=0, width=3, fill=0xa52a2a) + integer(4)
        + points((100, 350), (200, 350), (230, 380), (110, 400), (100, 350)) + bytes(27),
        oval(((320, 400), (300, 380), (280, 400), (300, 420)), (300, 400)),
        oval(((520, 400), (500, 380), (480, 400), (500, 420)), (500, 400), fill=255, clear=0))
    yield "curves", single(
        line((0, 0), (100, 0), (100, 200), (200, 200), kind=12),
        line((400, 0), (420, 10), (420, 40), kind=12),
        oval(((320, 400), (300, 390), (280, 400), (300, 410)), (300, 400)),
        oval(((440, 400), (400, 360), (360, 400)), (400, 400), end=3.14159265))
    yield "columns", single(column(0), column(1), column(2))
    yield "two", project(page(line()), page(label("Б"), width=210, height=297, footer=104))
    yield "three", project(page(part(), footer=104), page(label("Два"), width=420, height=297),
                           page(line(), width=367, height=333, footer=104))
    yield "frame", single(line((50, 50), (5410, 50), (5410, 4020), (50, 4020), (50, 50), width=5),
                          label("Проба"), width=594, height=420)
    image = bitmap(zlib.compress(integer(len(PIXEL)) + PIXEL))
    yield "raster", single(image, line(), image)
    yield "hidden", single(part(False))
    yield "negative", single(line((-40, -100), (10, 50), (-55, 2020)),
                             line((35, 20), (35, 20), (35, 110), end=2))
    yield "Пример с пробелом", single(label("Файл с пробелами"), line())
    yield "empty", single()
    yield "nested", single(b"\x06" + integer(2) + line() + part() + part())


def malformed():
    ok = project(page(line()))
    yield "signature", b"!" + ok[1:]
    yield "truncated", ok[:-130]
    yield "footer", ok[:-1]
    yield "badfooter", ok[:-102] + bytes(102)
    yield "trailing", ok + bytes(7)
    yield "nan", project(page(line((0, 0), (float("nan"), 1))))
    yield "count", project(page(head(4) + integer(100000000)))
    yield "negative_count", project(page(head(4) + integer(-3)))
    yield "onepoint", project(page(line((1, 1))))
    yield "width", project(page(line(), width=0))
    yield "unrecognized", project(page(line(), b"\x7e", label("Финиш")))
    yield "bad_zlib", project(page(bitmap(b"bad stream")))
    bad = PIXEL[:18] + integer(0) + PIXEL[22:]
    yield "bitmap_width", project(page(bitmap(zlib.compress(integer(len(bad)) + bad))))
    for name, field, value in (("pixels", 18, 100000), ("offset", 10, 6000),
                               ("planes", 26, 0), ("palette", 28, 8), ("bits", 28, 12)):
        bmp = PIXEL[:field] + integer(value) + PIXEL[field+4:]
        yield "bad_" + name, project(page(line()), page(bitmap(zlib.compress(integer(len(bmp)) + bmp))))
    bmp = PIXEL[:2] + integer(57) + PIXEL[6:34] + integer(0) + PIXEL[38:-1]
    yield "short_row", project(page(line()), page(bitmap(zlib.compress(integer(len(bmp)) + bmp))))
    yield "flat_image", project(page(head(9) + points((1, 1), (2, 2), (3, 3), (4, 4))
                                     + zlib.compress(integer(len(PIXEL)) + PIXEL) + bytes(4)))
    yield "broken_second", project(page(line()), page(head(4) + integer(-8)))
    yield "text_break", project(page(label("A\nB")))
    yield "empty_junction", project(page(head(8, mode=1, style=0) + points((100, 100))))
    yield "depth", project(page((b"\x06" + integer(0))*70 + line()))
