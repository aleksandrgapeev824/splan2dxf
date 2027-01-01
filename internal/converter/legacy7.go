package converter

// SPLAN70 has the same units and most of the same drawing primitives as
// SPLAN80. Read those primitives directly, preserving offsets in the source.
// Never reinterpret a failed read as another version or scan past a record.

import (
	"encoding/binary"
	"fmt"
	"strings"
	"unicode"
)

const signature7 = "\x07SPLAN70"

type legacy7Reader struct {
	splReader
	legacy7Evidence
	hidden legacy7Evidence
}

type legacy7Evidence struct {
	cyrillic    bool
	westernWord bool
	unit        bool
	nonASCII    bool
	only1251    bool
	only1252    bool
}

func (l language) parseLegacy7(data []byte, maxInput, maxSheets, maxDecoded int) ([]Sheet, error) {
	return l.parseLegacy7WithEncoding(data, maxInput, maxSheets, maxDecoded, "auto")
}

func (l language) parseLegacy7WithEncoding(data []byte, maxInput, maxSheets, maxDecoded int, encoding string) ([]Sheet, error) {
	if len(data) > maxInput {
		return nil, fmt.Errorf(l.tr(msgFileSize), maxInput>>20)
	}
	r := legacy7Reader{splReader: splReader{lang: l, data: data, budget: maxDecoded, budgetLimit: maxDecoded}}
	if string(r.take(8)) != signature7 {
		return nil, fmt.Errorf("%s", l.tr(msgSignature))
	}
	r.take(3)
	variables := r.count(l.tr(msgTextLines), 0, splMaxObjects)
	for i := 0; i < variables && r.err == nil; i++ {
		r.shortBytes()
	}
	r.take(6) // numbering flags and index of the active sheet
	count := r.count(l.tr(msgSheets), 1, min(maxSheets, splMaxSheets))
	if count == 0 {
		r.fail(r.pos-4, l.tr(msgNoSheets))
	}
	if !r.reserve(count * 88) {
		return nil, r.err
	}
	pages := make([]Sheet, count)
	offsets := make([]int, count)
	for i := range pages {
		offsets[i] = r.pos
		pages[i] = r.page()
		if r.err != nil {
			return nil, fmt.Errorf(l.tr(msgReadError), i+1, r.err)
		}
	}
	if r.pos != len(data) {
		r.fail(r.pos, l.tr(msgFooterLength), len(data)-r.pos)
		return nil, r.err
	}
	switch encoding {
	case "auto":
		var titles legacy7Evidence
		for _, page := range pages {
			titles.consider(page.Name)
		}
		// Prefer the only code page that can decode the text. A conflict
		// (bytes undefined in both choices) will fail in decode().
		switch {
		case r.only1251 || titles.only1251 || r.hidden.only1251:
			r.cyrillic = true
		case r.only1252 || titles.only1252 || r.hidden.only1252:
			r.cyrillic = false
		case !r.nonASCII && !titles.nonASCII:
			r.cyrillic = r.hidden.cyrillic
		case !r.cyrillic && !r.westernWord:
			// A numeric unit is a weak hint. Accented Western words in
			// the drawing or a title take precedence over this hint.
			r.cyrillic = titles.cyrillic || (r.unit && !titles.westernWord)
		}
		encoding = "1252"
		if r.cyrillic {
			encoding = "1251"
		}
	case "1251", "1252":
		r.cyrillic = encoding == "1251"
	default:
		return nil, fmt.Errorf("0x0: %s", l.tr(msgBadEncoding))
	}
	for i := range pages {
		pages[i].LegacyEncoding = encoding
		pages[i].Name = r.decode(pages[i].Name, offsets[i])
		r.decodeItems(pages[i].Items)
		if r.err != nil {
			return nil, fmt.Errorf(l.tr(msgReadError), i+1, r.err)
		}
	}
	return pages, nil
}

func (r *legacy7Reader) page() Sheet {
	var page Sheet
	// Only the first length bytes are active. Bytes remaining in the
	// fixed-size buffer may still contain parts of a previous name.
	name := r.take(31)
	if name == nil {
		return page
	}
	if name[0] > 30 {
		r.fail(r.pos-31, r.lang.tr(msgCount), r.lang.tr(msgLegacyBytes), name[0], 30)
		return page
	}
	page.Name = r.encoded(name[1 : 1+int(name[0])])
	start := r.pos
	page.H, page.W = r.number(), r.number()
	r.take(2)
	grid := r.number()
	if page.W < 1 || page.H < 1 || page.W > 100000 || page.H > 100000 || grid < 0 || grid > 100000 {
		r.fail(start, r.lang.tr(msgSheetSize), page.W, page.H, grid)
		return page
	}
	r.take(12)
	n := r.count(r.lang.tr(msgSheetObjects), 1, splMaxObjects)
	page.Items = r.readItems(n, 0)
	if r.err != nil {
		return page
	}
	start = r.pos
	sizes, ok := guideSizes(r.data[start:])
	if !ok {
		r.fail(start, r.lang.tr(msgFooter))
		return page
	}
	for _, size := range sizes {
		r.take(4)
		b := r.take(size)
		for j := 0; j < len(b); j += 4 {
			r.scalar(b, j)
			if r.err != nil {
				return page
			}
		}
	}
	r.take(20) // scale and editor settings
	// Unlike labels, this field only has a 32-bit byte count.
	r.take(r.count(r.lang.tr(msgLegacyBytes), 0, splMaxUnits))
	page.Footer = r.pos - start
	return page
}

func (r *legacy7Reader) readItems(n, depth int) []*Item {
	if r.err != nil {
		return nil
	}
	if n > splMaxObjects-r.objects || n > (len(r.data)-r.pos)/5 {
		r.fail(r.pos, r.lang.tr(msgObjects), n)
		return nil
	}
	if !r.reserve(n * 8) {
		return nil
	}
	items := make([]*Item, n)
	for i := range items {
		items[i] = r.readItem(depth, 0)
		if r.err != nil {
			return nil
		}
	}
	return items
}

func (r *legacy7Reader) readItem(depth, implicit int) *Item {
	if depth > splMaxDepth || r.objects >= splMaxObjects {
		r.fail(r.pos, r.lang.tr(msgDepth))
		return nil
	}
	if !r.reserve(320) {
		return nil
	}
	r.objects++
	o := &Item{Pos: r.pos, Kind: implicit}
	if implicit == 0 {
		k := r.take(1)
		if k == nil {
			return nil
		}
		o.Kind = int(k[0])
		if o.Kind < 1 || o.Kind > 12 {
			r.fail(o.Pos, r.lang.tr(msgUnsupported), o.Kind)
			return nil
		}
	}
	if o.Kind == 6 || o.Kind == 7 {
		n := r.count(r.lang.tr(msgGroupItems), 1, splMaxObjects)
		o.Kids = r.readItems(n, depth+1)
		if o.Kind == 7 && r.err == nil {
			r.readPart(o, depth)
		}
		return o
	}
	header := r.take(23)
	if header == nil {
		return nil
	}
	if implicit == 0 {
		o.Raw = r.data[o.Pos:r.pos:r.pos]
	} else {
		o.Raw = append([]byte{0}, header...)
	}
	switch o.Kind {
	case 1, 4, 5, 12:
		n := r.count(r.lang.tr(msgVertices), 1, splMaxObjects)
		if n < 2 {
			r.fail(o.Pos, r.lang.tr(msgTooFewVertices))
			return nil
		}
		o.Points = r.points(n)
		switch o.Kind {
		case 1:
			o.Tail = r.take(25)
			for j := 0; j < 16 && r.err == nil; j += 4 {
				r.scalar(o.Tail, j)
			}
		case 5:
			o.Tail = r.take(9)
		default:
			// SPLAN70 lacks the ten stripe bytes. Supply clear flags
			// without taking any bytes from the next record.
			o.Tail = make([]byte, 21)
			copy(o.Tail, r.take(11))
		}
	case 2:
		o.Points = r.points(5)
		o.Tail = r.take(9)
	case 8:
		o.Points = r.points(1)
		// In v7 the disk is 1.2 mm across; a visible outline adds
		// one pen width. Normalize to an explicit v8 diameter on a
		// private header, leaving the source untouched.
		width := i32(o.Raw, 3)
		if o.Raw[1] > 1 || (o.Raw[1] == 0 && (width < 0 || width > 10000-12)) {
			if r.err == nil {
				r.err = fmt.Errorf(r.lang.tr(msgJunction), o.Pos)
			}
			return nil
		}
		diameter := 12
		if o.Raw[1] == 0 {
			diameter += width
		}
		o.Raw = append([]byte(nil), o.Raw...)
		o.Raw[1] = 1
		binary.LittleEndian.PutUint32(o.Raw[11:], uint32(diameter))
	case 9:
		o.Points = r.points(4)
		o.Bitmap = r.bitmap()
		o.Tail = r.take(4)
	case 3, 11, -1, -2:
		o.Points = r.points(4)
		s := r.shortString()
		o.Font = r.font()
		o.Attr = r.take(14)
		r.shortBytes()
		r.shortBytes() // never follow an embedded link
		if o.Kind == -1 || splVariable.MatchString(s) {
			s = r.shortString()
		}
		if o.Kind == 11 {
			if contact := r.shortString(); s == "" {
				s = contact
			}
		}
		o.Lines = []string{s}
		if o.Kind > 0 {
			r.consider(s)
		}
	case 10:
		o.Points = r.points(4)
		b := r.take(1)
		if b == nil {
			return nil
		}
		o.Align = int(b[0])
		o.Font = r.font()
		o.Attr = r.take(9)
		n := r.count(r.lang.tr(msgTextLines), 0, splMaxObjects)
		if n > (len(r.data)-r.pos)/5 {
			r.fail(r.pos, r.lang.tr(msgLinesShort), n)
			return nil
		}
		if !r.reserve(16 * n) {
			return nil
		}
		o.Lines = make([]string, n)
		for i := 0; i < n && r.err == nil; i++ {
			o.Lines[i] = r.shortString()
			r.consider(o.Lines[i])
		}
	}
	return o
}

func (r *legacy7Reader) readPart(o *Item, depth int) {
	id := r.readItem(depth+1, -1)
	value := r.readItem(depth+1, -2)
	flags := r.take(4)
	if flags == nil || !r.reserve((len(o.Kids)+2)*16) {
		return
	}
	id.Hidden, value.Hidden = flags[3] == 0, flags[2] == 0
	for _, field := range []*Item{id, value} {
		if field.Hidden {
			r.hidden.consider(field.Lines[0])
		} else {
			r.consider(field.Lines[0])
		}
	}
	o.Kids = append(o.Kids, id, value)
	name, prefix := r.shortBytes(), r.shortBytes()
	if id.Lines[0] == "" {
		o.Title, _, _ = strings.Cut(r.encoded(name), "\r")
		if o.Title == "" {
			o.Title = r.encoded(prefix)
		}
	}
	r.take(17)
	r.shortBytes() // one extra component field
	r.take(9)
}

func (r *legacy7Reader) shortString() string {
	return r.encoded(r.shortBytes())
}

func (r *legacy7Reader) shortBytes() []byte {
	n := r.count(r.lang.tr(msgLegacyBytes), 0, 255)
	b := r.take(n + 1)
	if b == nil {
		return nil
	}
	if int(b[0]) != n {
		r.fail(r.pos-n-1, r.lang.tr(msgLegacyLength))
		return nil
	}
	return b[1:]
}

func (r *legacy7Reader) encoded(b []byte) string {
	if !r.reserve(4 * len(b)) { // original bytes and at most three UTF-8 bytes per character
		return ""
	}
	return string(b)
}

// A short unit in a visible measurement can be the only non-ASCII
// word in a project. Check the end of the measurement, with an AC/DC
// suffix. A standalone identifier or an isolated accent is insufficient.
func legacy7Unit(s string) bool {
	s = strings.TrimRight(s, " \t~")
	if strings.HasSuffix(s, " AC") || strings.HasSuffix(s, " DC") {
		s = strings.TrimRight(s[:len(s)-3], " \t")
	}
	i := len(s)
	for i > 0 && s[i-1] >= 0xc0 {
		i--
	}
	n := len(s) - i
	if n == 0 || n > 2 {
		return false
	}
	var unit [2]rune
	for j := 0; j < n; j++ {
		unit[j] = 'А' + rune(s[i+j]-0xc0)
	}
	for i > 0 && (s[i-1] == ' ' || s[i-1] == '\t' || s[i-1] == 0xa0) {
		i--
	}
	if i == 0 || s[i-1] < '0' || s[i-1] > '9' {
		return false
	}
	// Exclude А: its byte also spells À in Western text.
	switch string(unit[:n]) {
	case "В", "мВ", "кВ", "мА", "кА", "Вт", "Ом", "Гц", "Гн", "нФ", "пФ", "мФ":
		return true
	}
	return false
}

// An inner letter such as і in Вхід may be stored below 0xC0. Its
// Western interpretation (³) alone is not evidence. Require letters on
// both sides and exclude the Western multiplication and division signs.
func legacy7InnerLetter(s string, i int) bool {
	v := s[i]
	letter := func(b byte) bool { return b >= 0xc0 && b != 0xd7 && b != 0xf7 }
	return v >= 0x80 && v < 0xc0 && i > 0 && i+1 < len(s) &&
		letter(s[i-1]) && letter(s[i+1]) && unicode.Is(unicode.Cyrillic, eastern7[v-0x80])
}

// SPLAN70 has no code page marker. Collect evidence separately for labels,
// sheet names and hidden text. Ignore hyperlinks, old contents of fixed
// buffers and library metadata. Choose a single code page for all sheets.
func (r *legacy7Evidence) consider(s string) {
	latin := func(v byte) bool { return 'a' <= v && v <= 'z' || 'A' <= v && v <= 'Z' }
	run := 0
	for i := 0; i < len(s); i++ {
		v := s[i]
		if v >= 0x80 {
			r.nonASCII = true
			if v < 0xa0 {
				r.only1251 = r.only1251 || western7[v-0x80] == '�'
				r.only1252 = r.only1252 || eastern7[v-0x80] == '�'
			}
		}
		if v >= 0xc0 || v == 0xa8 || v == 0xb8 || legacy7InnerLetter(s, i) {
			if (i > 0 && latin(s[i-1])) || (i+1 < len(s) && latin(s[i+1])) {
				r.westernWord = true
			}
			run++
			if run >= 3 {
				r.cyrillic = true
			}
		} else {
			run = 0
		}
	}
	if !r.cyrillic && !r.westernWord && !r.unit && r.nonASCII {
		// A rating may precede a tolerance (± is 0xb1) or another
		// measurement, as in 50 В ±5% or 15 В / 3 А.
		for i := 0; i < len(s); i++ {
			if (s[i] == 0xb1 || s[i] == '/') && legacy7Unit(s[:i]) {
				r.unit = true
				return
			}
		}
		r.unit = legacy7Unit(s)
	}
}

func (r *legacy7Reader) decodeItems(items []*Item) {
	for _, o := range items {
		if r.err != nil {
			return
		}
		for i, s := range o.Lines {
			o.Lines[i] = r.decode(s, o.Pos)
		}
		r.decodeItems(o.Kids)
		if o.Kind == 7 {
			o.Title = r.decode(o.Title, o.Pos)
			if o.Title == "" {
				// Identifier and value are the last two children of a part.
				o.Title = o.Kids[len(o.Kids)-2].Lines[0]
			}
		}
	}
}

// Windows-1252 and Windows-1251 differ in the upper half of the byte range.
// Bytes from 0xC0 on map contiguously to the Russian alphabet in CP1251.
var western7 = []rune("€�‚ƒ„…†‡ˆ‰Š‹Œ�Ž��‘’“”•–—˜™š›œ�žŸ")
var eastern7 = []rune("ЂЃ‚ѓ„…†‡€‰Љ‹ЊЌЋЏђ‘’“”•–—�™љ›њќћџ\u00a0ЎўЈ¤Ґ¦§Ё©Є«¬\u00ad®Ї°±Ііґµ¶·ё№є»јЅѕї")

func (r *legacy7Reader) decode(s string, pos int) string {
	i := 0
	for i < len(s) && s[i] < 0x80 {
		i++
	}
	if i == len(s) {
		return s
	}
	var b strings.Builder
	b.Grow(len(s) * 3)
	b.WriteString(s[:i])
	for ; i < len(s); i++ {
		v := s[i]
		var ch rune
		switch {
		case v < 0x80:
			ch = rune(v)
		case r.cyrillic && v >= 0xc0:
			ch = 'А' + rune(v-0xc0)
		case r.cyrillic:
			ch = eastern7[v-0x80]
		case v < 0xa0:
			ch = western7[v-0x80]
		default:
			ch = rune(v)
		}
		if ch == '�' {
			r.fail(pos, "0x%02X. %s", v, r.lang.tr(msgBadEncoding))
			return ""
		}
		b.WriteRune(ch)
	}
	return b.String()
}
