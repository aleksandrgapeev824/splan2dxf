package converter

import (
	"bytes"
	"io"
	"math"
	"strings"
	"testing"
)

func string7(s string) []byte {
	return fixtureJoin(fixtureInt(len(s)), []byte{byte(len(s))}, []byte(s))
}

func project7(pages ...[]byte) []byte {
	return fixtureJoin([]byte("\x07SPLAN70"), make([]byte, 7), []byte{0, 1}, fixtureInt(0),
		fixtureInt(len(pages)-1), fixtureJoin(pages...))
}

func page7(name string, items ...[]byte) []byte {
	title := bytes.Repeat([]byte{0xec}, 31)
	title[0] = byte(len(name))
	copy(title[1:], name)
	return fixtureJoin(title, fixtureInt(210), fixtureInt(297), []byte{5, 0}, fixtureInt(10),
		make([]byte, 12), fixtureInt(len(items)-1), fixtureJoin(items...), bytes.Repeat([]byte{0xff}, 8), make([]byte, 24))
}

func label7(kind byte, label string) []byte {
	return fixtureJoin(fixtureHeader(kind), fixtureBox(), string7(label), fixtureFont(),
		make([]byte, 5), fixtureInt(50), make([]byte, 5), string7(""), string7("example.invalid"))
}

func part7() []byte {
	contact := fixtureJoin(label7(11, ""), string7("X1"))
	return fixtureJoin([]byte{7}, fixtureInt(0), contact,
		label7(3, "<ID>")[1:], string7("K2"), label7(3, "24 V")[1:],
		[]byte{0, 0, 0, 1}, string7("Relay"), string7("K"), make([]byte, 17), string7(""), make([]byte, 9))
}

func mustRead7(t *testing.T, raw []byte) []Sheet {
	t.Helper()
	s, err := english.parseLegacy7(raw, splMaxInput, splMaxSheets, splMaxDecoded)
	if err != nil {
		t.Fatal(err)
	}
	return s
}

func reject7(t *testing.T, raw []byte) {
	t.Helper()
	if s, err := english.parseLegacy7(raw, splMaxInput, splMaxSheets, splMaxDecoded); s != nil || err == nil || !strings.Contains(err.Error(), "0x") {
		t.Fatalf("wanted offset and no partial output, got %d sheets, %v", len(s), err)
	}
}

func TestLegacy7SheetAndEncoding(t *testing.T) {
	first := page7("DC", label7(3, "5 \xc2"))
	second := page7("\xcb\xe8\xf1\xf2", fixtureJoin(label7(3, "<U>"), string7("\xb9 2")))
	raw := project7(first, second)
	raw = fixtureJoin(raw[:11], fixtureInt(1), string7("U|2"), raw[15:])
	p := mustRead7(t, raw)
	if len(p) != 2 || p[0].W != 297 || p[0].H != 210 || p[0].Footer != 32 ||
		p[0].Name != "DC" || p[1].Name != "Лист" || p[0].LegacyEncoding != "1251" || p[1].LegacyEncoding != "1251" ||
		p[0].Items[0].Lines[0] != "5 В" || p[1].Items[0].Lines[0] != "№ 2" {
		t.Fatal("lost the name, size, code page or variable value")
	}
	west := project7(page7("Gr\xf6\xdfe", label7(3, "10 \x80")))
	page := mustRead7(t, west)[0]
	if page.Name != "Größe" || page.LegacyEncoding != "1252" || page.Items[0].Lines[0] != "10 €" {
		t.Fatal("wrong Western code page")
	}
	for encoding, want := range map[string]string{"1251": "Лист", "1252": "Ëèñò"} {
		p, err := russian.parseLegacy7WithEncoding(raw, splMaxInput, 2, splMaxDecoded, encoding)
		if err != nil || p[1].LegacyEncoding != encoding || p[1].Name != want {
			t.Fatalf("forced encoding %q failed: %v", encoding, err)
		}
	}
	if len(western7) != 32 || len(eastern7) != 64 {
		t.Fatal("incomplete character map")
	}
}

func TestLegacy7CodePageEvidence(t *testing.T) {
	// A Russian field left over from a component library must not change
	// the code page of the visible labels. Include an undefined CP1252
	// byte in metadata that is not part of the drawing.
	word := "\xcb\xe8\xf1\xf2"
	label := bytes.Replace(label7(3, "\xe4"), string7("example.invalid"), string7(word+"\x81"), 1)
	part := bytes.Replace(part7(), string7("Relay"), string7(word), 1)
	part = bytes.Replace(part, string7("24 V"), string7(word), 1)
	raw := project7(page7("A", label, part))
	raw = fixtureJoin(raw[:11], fixtureInt(1), string7(word), raw[15:])
	page := mustRead7(t, raw)[0]
	if page.LegacyEncoding != "1252" || page.Items[0].Lines[0] != "ä" {
		t.Fatal("library data determined the code page")
	}
	hiddenOnly := mustRead7(t, project7(page7("A", part)))[0]
	if hiddenOnly.LegacyEncoding != "1251" || hiddenOnly.Items[0].Kids[2].Lines[0] != "Лист" {
		t.Fatal("lost the only non-ASCII label on the hidden layer")
	}
	// A Western label takes precedence over a title from another locale.
	p := mustRead7(t, project7(page7(word, label7(3, "Gr\xf6\xdfe"))))[0]
	if p.LegacyEncoding != "1252" || p.Items[0].Lines[0] != "Größe" {
		t.Fatal("sheet title took precedence over a Western label")
	}
	for code, s := range map[string]string{"1251": "\x98", "1252": "\x81", "unknown": "A"} {
		raw := project7(page7("valid"), page7("bad", label7(3, s)))
		pages, err := english.parseLegacy7WithEncoding(raw, splMaxInput, 2, splMaxDecoded, code)
		if pages != nil || err == nil || !strings.Contains(err.Error(), "0x") {
			t.Fatalf("silent substitution or invalid code page %q: %v", code, err)
		}
	}
}

func TestLegacy7ShortMeasurements(t *testing.T) {
	for _, tc := range []struct{ title, label, encoding, want string }{
		{"1", "5 \xc2", "1251", "5 В"},
		{"1", "+12\xc2", "1251", "+12В"},
		{"1", "0,5\xa0\xec\xc0", "1251", "0,5\u00a0мА"},
		{"1", "R1 = 100 \xce\xec", "1251", "R1 = 100 Ом"},
		{"1", "24 \xc2 DC", "1251", "24 В DC"},
		{"1", "50 \xc2 \xb15%", "1251", "50 В ±5%"},
		{"1", "15 \xc2 / 3 \xc0", "1251", "15 В / 3 А"},
		{"1", "230 \xc2 50 \xc3\xf6", "1251", "230 В 50 Гц"},
		{"1", "5 \xc2ge/1", "1252", "5 Âge/1"},
		{"1", "\xc2\xf5\xb3\xe4", "1251", "Вхід"},
		{"1", "\xc4\xb3\xff", "1251", "Дія"},
		{"1", "5 \xd8", "1252", "5 Ø"},
		{"1", "2 \xc0", "1252", "2 À"},
		{"1", "\xc2", "1252", "Â"},
		{"1", "\xd8\xb2\xd7", "1252", "Ø²×"},
		{"1", "5 \xc2ge", "1252", "5 Âge"},
		{"Gr\xf6\xdfe", "5 \xc2", "1252", "5 Â"},
	} {
		p := mustRead7(t, project7(page7(tc.title, label7(3, tc.label))))[0]
		if p.LegacyEncoding != tc.encoding || p.Items[0].Lines[0] != tc.want {
			t.Errorf("label %x: got CP%s %q, want CP%s %q", tc.label, p.LegacyEncoding,
				p.Items[0].Lines[0], tc.encoding, tc.want)
		}
	}
}

func TestLegacy7UnitIsWeakProjectEvidence(t *testing.T) {
	unit := page7("A", label7(3, "5 \xc2"))
	west := page7("B", label7(3, "Gr\xf6\xdfe"))
	for _, raw := range [][]byte{project7(unit, west), project7(west, unit)} {
		for _, p := range mustRead7(t, raw) {
			if p.LegacyEncoding != "1252" {
				t.Fatal("a short unit overrode a Western word")
			}
		}
	}
	raw := project7(unit)
	pages, err := english.parseLegacy7WithEncoding(raw, splMaxInput, 1, splMaxDecoded, "1252")
	if err != nil || pages[0].Items[0].Lines[0] != "5 Â" {
		t.Fatalf("manual selection must override numeric evidence: %v", err)
	}
	hidden := bytes.Replace(part7(), string7("24 V"), string7("5 \xc2"), 1)
	if mustRead7(t, project7(page7("A", hidden)))[0].LegacyEncoding != "1252" {
		t.Fatal("a hidden short unit changed the visible drawing")
	}
}

func TestLegacy7Junctions(t *testing.T) {
	dot := func(flag byte, width, style int) []byte {
		return fixtureJoin([]byte{8, flag, 0}, fixtureInt(width), fixtureInt(0), fixtureInt(style), make([]byte, 9), fixtureFloats(100, 200))
	}
	for _, w := range []int{1, 2, 3, 5, 10} {
		raw := project7(page7("A", dot(1, w, w), dot(0, w, 0)))
		before := bytes.Clone(raw)
		items := mustRead7(t, raw)[0].Items
		if !bytes.Equal(before, raw) || items[0].Raw[1] != 1 || items[1].Raw[1] != 1 ||
			i32(items[0].Raw, 11) != 12 || i32(items[1].Raw, 11) != 12+w {
			t.Fatalf("wrong junction diameter at width %d", w)
		}
	}
	reject7(t, project7(page7("A", dot(2, 2, 0))))
	reject7(t, project7(page7("A", dot(0, -1, 0))))
	reject7(t, project7(page7("A", dot(0, math.MaxInt32, 0))))
}

func TestLegacy7Geometry(t *testing.T) {
	line := fixtureLine()[:len(fixtureLine())-10]
	circle := fixtureJoin(fixtureHeader(1), fixtureInt(3), fixtureFloats(20, 0, 0, 20, -20, 0, 0, -20), make([]byte, 25))
	rect := fixtureJoin(fixtureHeader(2), fixtureBox(), fixtureFloats(100, 100), make([]byte, 9))
	shape := fixtureJoin(fixtureHeader(5), fixtureInt(2), fixtureFloats(100, 100, 300, 100, 300, 150), make([]byte, 9))
	bez := fixtureJoin(fixtureHeader(12), fixtureInt(3), fixtureBox(), make([]byte, 11))
	dot := fixtureJoin([]byte{8, 1, 0}, fixtureInt(2), make([]byte, 17), fixtureFloats(460, 250))
	bmp := fixturePixel()
	image := fixtureJoin(fixtureHeader(9), fixtureBox(), fixtureZlib(t, fixtureJoin(fixtureInt(len(bmp)), bmp)), make([]byte, 4))
	block := fixtureJoin(fixtureHeader(10), fixtureBox(), []byte{1}, fixtureFont(), make([]byte, 5),
		fixtureInt(32), fixtureInt(3), string7("one"), string7(""), string7("two"))
	p := page7("diagram", line, circle, rect, shape, bez, dot, part7(), image, block, compatGroup(label7(3, "OK")))
	// Add one guide for each axis and a description with a single byte count.
	p = fixtureJoin(p[:len(p)-32], fixtureInt(0), fixtureFloats(12), fixtureInt(0), fixtureFloats(-2),
		make([]byte, 20), fixtureInt(3), []byte("ABC"))
	raw := project7(p, page7("B"))
	before := bytes.Clone(raw)
	pages := mustRead7(t, raw)
	s := pages[0]
	if !bytes.Equal(before, raw) || len(s.Items) != 10 || s.Footer != 43 || pages[1].Name != "B" {
		t.Fatal("changed input or misread boundaries")
	}
	o := s.Items
	if o[0].Points[0] != (Point{-4.5, 25}) || o[0].Tail[5] != 5 || o[0].Tail[11] != 0 ||
		o[1].Pos != o[0].Pos+len(line) || len(o[4].Points) != 4 || !bytes.Equal(o[7].Bitmap, bmp) ||
		o[8].Lines[2] != "two" || o[9].Kids[0].Lines[0] != "OK" {
		t.Fatal("incorrect geometry, bitmap or multiline text")
	}
	if o[6].Title != "K2" || len(o[6].Kids) != 3 || o[6].Kids[0].Lines[0] != "X1" ||
		o[6].Kids[1].Hidden || !o[6].Kids[2].Hidden {
		t.Fatal("incorrect component, contact or visibility")
	}
	d := drawing{sheet: s, lang: english, next: 255, bitmaps: map[string][]byte{}, warnings: map[string]int{}}
	if err := d.emit(io.Discard); err != nil || d.nimages != 1 || d.ntext != 6 {
		t.Fatalf("DXF failed: %v, got %d images and %d labels", err, d.nimages, d.ntext)
	}
}

func TestLegacy7RejectInvalid(t *testing.T) {
	raw := project7(page7("", part7()), page7("2", label7(3, "Text")))
	for i := 0; i < len(raw); i++ {
		reject7(t, raw[:i])
	}
	reject7(t, append(bytes.Clone(raw), 0))
	reject7(t, project7())
	reject7(t, project7(page7("1"), page7("2", []byte{14})))
	reject7(t, project7(page7(strings.Repeat("a", 31))))
	for _, n := range []int{-2, splMaxObjects + 1, math.MaxInt32} {
		reject7(t, project7(page7("A", fixtureJoin([]byte{6}, fixtureInt(n)))))
		reject7(t, project7(page7("A", fixtureJoin(fixtureHeader(4), fixtureInt(n)))))
	}
	for _, pos := range []int{0, 11, 21, 25, 25 + 34, 25 + 57, 25 + 61 + 56, 25 + 61 + 60} {
		b := project7(page7("A", label7(3, "AB")))
		b[pos] = 0xff
		reject7(t, b)
	}
	nested := part7()
	for i := 0; i < splMaxDepth; i++ {
		nested = compatGroup(nested)
	}
	reject7(t, project7(page7("A", nested)))
	reject7(t, project7(page7("A", fixtureJoin(fixtureHeader(8), fixtureFloats(float32(math.NaN()), 0)))))
	reject7(t, project7(page7("A", fixtureJoin(fixtureHeader(9), fixtureBox(), fixtureZlib(t, fixtureInt(100)), make([]byte, 4)))))
	for _, limit := range [][3]int{{len(raw) - 1, 2, splMaxDecoded}, {len(raw), 1, splMaxDecoded}, {len(raw), 2, 64}} {
		if s, err := english.parseLegacy7(raw, limit[0], limit[1], limit[2]); err == nil || s != nil {
			t.Fatalf("accepted data beyond limits %v", limit)
		}
	}
}

func FuzzSPL7Reader(f *testing.F) {
	f.Add(project7(page7("DC", part7()), page7("Second", label7(3, "Gr\xf6\xdfe"))))
	f.Add(project7(page7("", fixtureLine()[:len(fixtureLine())-10])))
	f.Fuzz(func(t *testing.T, b []byte) {
		pages, err := english.parseLegacy7(b, 1<<20, 32, 2<<20)
		if err != nil && pages != nil || err == nil && len(pages) == 0 {
			t.Fatal("partial or missing result")
		}
		for _, s := range pages {
			d := drawing{sheet: s, next: 255, lang: english, bitmaps: map[string][]byte{}, warnings: map[string]int{}}
			_ = d.emit(io.Discard)
		}
	})
}

func TestLegacy7AutoUndefinedByte(t *testing.T) {
	// A single Cyrillic character may not start a recognizable word.
	// Conversely, a run of Western accents can resemble a Cyrillic word.
	for _, tc := range []struct{ raw, encoding, text string }{
		{"\x81", "1251", "Ѓ"},
		{"\xe0\xe7\xe9\x98", "1252", "àçé˜"},
	} {
		page := mustRead7(t, project7(page7("A", label7(3, tc.raw))))[0]
		if page.LegacyEncoding != tc.encoding || page.Items[0].Lines[0] != tc.text {
			t.Fatalf("wrong encoding for %x: %s", tc.raw, page.LegacyEncoding)
		}
	}
	reject7(t, project7(page7("A", label7(3, "\x81")), page7("B", label7(3, "\x98"))))
}
