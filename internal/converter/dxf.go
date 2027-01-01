// Экспорт объектов SPLAN80 в стандартный текстовый DXF AC1024, миллиметры.
// Встроенная заготовка содержит только таблицы, разделы и видовые экраны.
package converter

import (
	"crypto/rand"
	"crypto/sha256"
	_ "embed"
	"errors"
	"fmt"
	"io"
	"math"
	"regexp"
	"strconv"
	"strings"
	"time"
	"unicode"
	"unicode/utf8"
)

//go:embed drawing.in
var templateDXF string

func (p Point) add(q Point) Point     { return Point{p.X + q.X, p.Y + q.Y} }
func (p Point) sub(q Point) Point     { return Point{p.X - q.X, p.Y - q.Y} }
func (p Point) mul(k float64) Point   { return Point{p.X * k, p.Y * k} }
func (p Point) norm() float64         { return math.Hypot(p.X, p.Y) }
func (p Point) normal() Point         { return Point{-p.Y, p.X} }
func (p Point) dot(q Point) float64   { return p.X*q.X + p.Y*q.Y }
func (p Point) world(h float64) Point { return Point{p.X / 10, h - p.Y/10} }

type tags struct{ strings.Builder }

func num(n float64) string { return strconv.FormatFloat(n, 'f', -1, 64) }
func (t *tags) put(items ...any) {
	for i := 0; i < len(items); i += 2 {
		code := items[i].(int)
		if code < 100 {
			t.WriteByte(' ')
		}
		if code < 10 {
			t.WriteByte(' ')
		}
		t.WriteString(strconv.Itoa(code))
		t.WriteString("\r\n")
		switch v := items[i+1].(type) {
		case int:
			t.WriteString(strconv.Itoa(v))
		case string:
			t.WriteString(v)
		case float64:
			t.WriteString(num(v))
		default:
			panic("invalid DXF field type")
		}
		t.WriteString("\r\n")
	}
}
func (t *tags) xy(n int, p Point)  { t.put(n, p.X, n+10, p.Y) }
func (t *tags) xyz(n int, p Point) { t.xy(n, p); t.put(n+20, 0) }

type group struct {
	handle  string
	members []string
}
type raster struct {
	name, handle  string
	width, height int
	reactors      []string
}

// The LibreCAD DXF reader recognizes standard names but draws custom
// patterns as continuous lines. Keep numeric pattern definitions for CAD
// programs which do read the table, without rewriting user text or XDATA.
var libreLines = map[string]string{
	"SP_DASH": "DASHED2", "SP_DASH_2": "DASHED",
	"SP_DOT_5": "DOT2", "SP_DOT_6": "DOT",
}

const libreStyle = "lc_opengost-ar"

type drawing struct {
	libreCAD, omitFrame          bool
	lang                         language
	sheet                        Sheet
	ent, objects, groups, images tags
	next, count, ntext, ngroups  int
	nmasks, nimages              int
	nframe, nvisible             int
	active                       []*group
	bitmaps                      map[string][]byte
	defs                         []*raster
	defByName                    map[string]*raster
	warnings                     map[string]int
	previewLabels                *previewLabels
}

// Only leaf records have a title-block flag. Hidden component fields
// stay on SP_HIDDEN even if the source also marks them as frame content.
func (o *Item) onFrame() bool { return !o.Hidden && o.Raw[23] != 0 }

func (d *drawing) id() string    { d.next++; return fmt.Sprintf("%X", d.next) }
func (d *drawing) warn(s string) { d.warnings[s]++ }
func (d *drawing) start(kind, layer string, o *Item, fill bool) string {
	h := d.id()
	d.count++
	t := &d.ent
	t.put(0, kind, 5, h)
	if len(d.active) > 0 {
		t.put(102, "{ACAD_REACTORS")
		for i := len(d.active) - 1; i >= 0; i-- {
			g := d.active[i]
			g.members = append(g.members, h)
			t.put(330, g.handle)
		}
		t.put(102, "}")
	}
	// The title-block flag covers the whole object, including masks,
	// fills and line ends. Keep the original layer for styling below.
	target := layer
	if o.onFrame() {
		target = "SP_FRAME"
		d.nframe++
	}
	if target != "SP_HIDDEN" {
		d.nvisible++
	}
	t.put(330, "17", 100, "AcDbEntity", 8, target)
	switch kind {
	case "WIPEOUT":
		d.nmasks++
		return h
	case "IMAGE":
		d.nimages++
		return h
	}
	style := i32(o.Raw, 11)
	rgb := i32(o.Raw, 7)
	if fill || o.Kind == 8 {
		rgb = i32(o.Raw, 15)
	} else {
		if len(o.Attr) > 0 && i32(o.Attr, 1) != 0 {
			rgb = i32(o.Attr, 1)
			// A WindowText font color follows the CAD background (ACI 7).
			// Match the full 32 bits to preserve literal BGR 0x00000008.
			if kind == "TEXT" && (uint32(rgb) == 0x80000008 || uint32(rgb) == 0xff000008) {
				rgb = 0
			}
		} else if rgb == 0 && style > 31 {
			rgb = style
		}
	}
	stroke := !fill && (o.Kind == 1 || o.Kind == 2 || o.Kind == 4 || o.Kind == 5 || o.Kind == 12)
	if stroke && layer != "SP_MARK" {
		name := ""
		switch style {
		case 1:
			name = "SP_DASH"
		case 2:
			name = "SP_DASH_2"
		case 5, 6:
			name = "SP_DOT_" + strconv.Itoa(style)
		}
		if name != "" {
			if d.libreCAD {
				name = libreLines[name]
			}
			t.put(6, name)
		}
	}
	switch rgb {
	case 0, 0xffffff:
		t.put(62, 7)
	case 255:
		t.put(62, 1)
	default:
		if kind == "HATCH" {
			t.put(62, 7)
		}
		t.put(420, (rgb&255)<<16|rgb&65280|(rgb>>16)&255)
	}
	if stroke {
		w := max(0, i32(o.Raw, 3)*10)
		closest := 0
		for _, x := range []int{5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70, 80, 90, 100, 106, 120, 140, 158, 200, 211} {
			if math.Abs(float64(w-x)) < math.Abs(float64(w-closest)) {
				closest = x
			}
		}
		t.put(370, closest)
	}
	return h
}
func (d *drawing) end(o *Item, role string, index int) {
	t := &d.ent
	t.put(1001, "SPLAN8", 1071, o.Pos, 1070, o.Kind, 1000, role)
	if index > 32767 {
		t.put(1071, index)
	} else {
		t.put(1070, index)
	}
	if role == "text" {
		t.put(1000, clip(o.Font, 240))
	}
}
func clip(s string, limit int) string {
	s = strings.Map(func(c rune) rune {
		if c < 32 {
			return ' '
		}
		return c
	}, s)
	if len(s) <= limit {
		return s
	}
	for limit > 0 && (s[limit]&192) == 128 {
		limit--
	}
	return s[:limit]
}

var unsafeName = regexp.MustCompile("[^A-Za-z0-9_-]+")

func (d *drawing) collection(o *Item, part bool) error {
	g := &group{handle: d.id()}
	d.active = append(d.active, g)
	for _, item := range o.Kids {
		if err := d.draw(item, part || o.Kind == 7); err != nil {
			return err
		}
	}
	d.active = d.active[:len(d.active)-1]
	if len(g.members) == 0 {
		return nil
	}
	d.ngroups++
	prefix := "GROUP"
	if o.Kind == 7 {
		prefix = "PART"
	}
	name := fmt.Sprintf("%s_%06X", prefix, o.Pos)
	if label := strings.Trim(unsafeName.ReplaceAllString(o.Title, "_"), "_"); label != "" {
		name += "_" + clip(label, 40)
	}
	d.groups.put(3, name, 350, g.handle)
	t := &d.objects
	t.put(0, "GROUP", 5, g.handle, 102, "{ACAD_REACTORS", 330, "C", 102, "}", 330, "C", 100, "AcDbGroup", 300, clip(o.Title, 240), 70, 0, 71, 1)
	for _, h := range g.members {
		t.put(340, h)
	}
	return nil
}

func measure(ch rune) float64 {
	switch {
	case strings.ContainsRune("1iIl .,:;!|'", ch):
		return .281
	case strings.ContainsRune("MWЖШЩЮФ", ch):
		return .60
	case strings.ContainsRune("()-/", ch):
		return .31
	case unicode.IsLower(ch):
		return .37
	}
	return .425
}

// AcDbText::setTextString documents a 256-byte maximum. Keep both the
// UTF-8 group 1 value and its UTF-16 representation below that threshold,
// including control escapes. Spans remain editable on one FIT baseline.
const textTagBytes = 250

var escapeLabel = strings.NewReplacer("^", "^ ", "%%", "%%%%%%")

func textSpans(s string) []string {
	var spans []string
	start, bytes8, bytes16 := 0, 0, 0
	cluster, prefix8, prefix16 := 0, 0, 0
	var prev rune
	for i, ch := range s {
		n8, n16 := utf8.RuneLen(ch), 2
		switch {
		case ch > 0xffff:
			n16 = 4
		case ch == '^':
			n8, n16 = 2, 4
		case ch == '%' && ((i > 0 && s[i-1] == '%') || (i+1 < len(s) && s[i+1] == '%')):
			// A literal percent pair is represented by six percent signs.
			n8, n16 = 3, 6
		}
		// Keep a base character and its combining marks together when
		// possible, including common emoji sequences and formula escapes.
		joined := unicode.IsMark(ch) || ch == 0x200d || prev == 0x200d || prev == '^' || (ch >= 0x1f3fb && ch <= 0x1f3ff)
		if !joined {
			cluster, prefix8, prefix16 = i, bytes8, bytes16
		}
		if bytes8+n8 > textTagBytes || bytes16+n16 > textTagBytes {
			if cluster <= start || bytes8-prefix8+n8 > textTagBytes || bytes16-prefix16+n16 > textTagBytes {
				cluster, prefix8, prefix16 = i, bytes8, bytes16
			}
			spans = append(spans, s[start:cluster])
			start, bytes8, bytes16 = cluster, bytes8-prefix8, bytes16-prefix16
			prefix8, prefix16 = 0, 0
		}
		bytes8 += n8
		bytes16 += n16
		prev = ch
	}
	return append(spans, s[start:])
}

func textWidth(s string) (units float64) {
	for _, ch := range s {
		units += measure(ch)
	}
	return units
}

func (d *drawing) text(o *Item) error {
	layer := "SP_TEXT"
	switch o.Kind {
	case -1:
		layer = "SP_ID"
	case -2:
		layer = "SP_VALUE"
	case 10, 11:
		layer = "SP_PIN"
	}
	if o.Hidden {
		layer = "SP_HIDDEN"
	}
	style := "SP_ARIAL_" + strconv.Itoa(int(o.Attr[0]&3))
	if d.libreCAD {
		style = libreStyle
	}
	a, b, l := o.Points[0].mul(.1), o.Points[1].mul(.1), o.Points[3].mul(.1)
	width, ht := b.sub(a).norm(), l.sub(a).norm()
	u := Point{1, 0}
	if width > 1e-8 {
		u = b.sub(a).mul(1 / width)
	}
	v := u.normal()
	mirrored := l.sub(a).dot(v) < 0
	if mirrored {
		v = v.mul(-1)
	}
	for row, s := range o.Lines {
		if strings.TrimSpace(s) == "" {
			continue
		}
		if strings.ContainsAny(s, "\x00\n\r") {
			return fmt.Errorf(d.lang.tr(msgNewline), o.Pos)
		}
		x, length, cell, offset := 0., width, ht, 0.
		if o.Kind == 10 {
			cell = float64(i32(o.Attr, 5)) / 10
			if cell <= 0 || cell >= 1000 {
				return fmt.Errorf(d.lang.tr(msgFontSize), o.Pos)
			}
			offset = float64(row) * cell * .998
			length = math.Min(width, textWidth(s)*cell)
			switch o.Align {
			case 1:
				x = width - length
			case 2:
				x = (width - length) / 2
			}
		}
		if length <= 1e-6 || cell <= 1e-6 {
			return fmt.Errorf(d.lang.tr(msgTextBox), o.Pos)
		}
		base := a.add(v.mul(offset + cell*.70)).add(u.mul(x))
		pad := .06 * math.Min(cell, length)
		p, q := base.add(u.mul(pad)), base.add(u.mul(length-pad))
		p.Y = float64(d.sheet.H) - p.Y
		q.Y = float64(d.sheet.H) - q.Y
		angle := math.Atan2(q.Y-p.Y, q.X-p.X) * 180 / math.Pi
		if angle < 0 {
			angle += 360
		}
		spans := textSpans(s)
		if d.previewLabels != nil && !o.Hidden {
			d.previewLabels.add(o, len(spans))
		}
		start, units, used := p, 0., 0.
		if len(spans) > 1 {
			d.warn(d.lang.tr(msgSplitLabel))
			units = textWidth(s)
		}
		for i, span := range spans {
			end := q
			if i < len(spans)-1 {
				used += textWidth(span)
				end = p.add(q.sub(p).mul(used / units))
			}
			d.start("TEXT", layer, o, false)
			d.ntext++
			t := &d.ent
			t.put(100, "AcDbText")
			t.xyz(10, start)
			t.put(40, cell*.52, 1, escapeLabel.Replace(span))
			if angle != 0 {
				t.put(50, angle)
			}
			t.put(7, style)
			if mirrored {
				t.put(71, 4)
			}
			t.put(72, 5)
			t.xyz(11, end)
			t.put(100, "AcDbText")
			d.end(o, "text", row)
			if d.tooLarge() {
				return fmt.Errorf("%s", d.lang.tr(msgLargeSheet))
			}
			start = end
		}
	}
	return nil
}

func (d *drawing) hatch(o *Item, layer string, fill bool) {
	d.start("HATCH", layer, o, fill)
	d.ent.put(100, "AcDbHatch", 10, 0, 20, 0, 30, 0, 210, 0, 220, 0, 230, 1, 2, "SOLID", 70, 1, 71, 0, 91, 1)
}
func (d *drawing) closeHatch(o *Item, role string, sub int) {
	d.ent.put(97, 0, 75, 0, 76, 1, 98, 0)
	d.end(o, role, sub)
}
func (d *drawing) disk(o *Item, center Point, r float64, layer, role string, sub int) {
	d.hatch(o, layer, role == "fill")
	t := &d.ent
	t.put(92, 1, 93, 2)
	for _, angle := range []int{0, 180} {
		t.put(72, 2)
		t.xy(10, center)
		t.put(40, r, 50, angle, 51, angle+180, 73, 1)
	}
	d.closeHatch(o, role, sub)
}
func pointBounds(pts []Point) (Point, Point) {
	lo, hi := pts[0], pts[0]
	for _, p := range pts {
		lo.X = min(lo.X, p.X)
		lo.Y = min(lo.Y, p.Y)
		hi.X = max(hi.X, p.X)
		hi.Y = max(hi.Y, p.Y)
	}
	return lo, hi
}

func (d *drawing) mask(o *Item, pts []Point) error {
	return d.maskFor(o, pts, "SP_FILL", "mask", 0)
}
func (d *drawing) maskFor(o *Item, pts []Point, layer, role string, side int) error {
	lo, hi := pointBounds(pts)
	size := hi.sub(lo)
	if size.X <= 0 || size.Y <= 0 {
		return fmt.Errorf(d.lang.tr(msgMask), o.Pos)
	}
	d.start("WIPEOUT", layer, o, true)
	t := &d.ent
	t.put(100, "AcDbWipeout", 90, 0)
	t.xyz(10, lo)
	t.xyz(11, Point{size.X, 0})
	t.xyz(12, Point{0, size.Y})
	t.put(13, 1, 23, 1, 340, "0", 70, 7, 280, 1, 281, 50, 282, 50, 283, 0, 360, "0", 71, 2, 91, len(pts)+1)
	for j := 0; j <= len(pts); j++ {
		p := pts[j%len(pts)].sub(lo)
		t.put(14, p.X/size.X-.5, 24, .5-p.Y/size.Y)
	}
	t.put(290, 0)
	d.end(o, role, side)
	return nil
}

func allCoincident(pts []Point) bool {
	for _, p := range pts[1:] {
		if p != pts[0] {
			return false
		}
	}
	return true
}

// A stored sPlan coordinate or angle is a float32. Bound the rounding error
// by half the larger of the two adjacent steps, including at powers of two.
func halfStep(x float64) float64 {
	v := float32(math.Abs(x))
	return float64(math.Nextafter32(v, math.MaxFloat32)-v) / 2
}

func fullTurn(start, end float64) bool {
	// Equal angles also encode a complete outline. A small nonzero sweep
	// must stay open, even when the sampled vertices are nearly coincident.
	return start == end || math.Abs(math.Abs(end-start)-2*math.Pi) <= halfStep(start)+halfStep(end)
}

// Test the original samples before scaling and flipping Y. Each point and
// the center can both have rounded. All samples must admit a common radius.
func circularSamples(pts []Point, center Point) bool {
	lo, hi := 0., math.Inf(1)
	cx, cy := halfStep(center.X), halfStep(center.Y)
	for _, p := range pts {
		x, y := math.Abs(p.X-center.X), math.Abs(p.Y-center.Y)
		dx, dy := cx+halfStep(p.X), cy+halfStep(p.Y)
		lo = max(lo, math.Hypot(max(0, x-dx), max(0, y-dy)))
		hi = min(hi, math.Hypot(x+dx, y+dy))
		if lo > hi {
			return false
		}
	}
	return true
}

// The closing edge is implicit in closed polylines and hatch loops. A
// WIPEOUT adds exactly one closing vertex when writing its clipping path.
// Only compact the converted contour, never the original or a spline.
func contour(pts []Point, closed bool) []Point {
	out := pts[:0]
	for _, p := range pts {
		if len(out) == 0 || out[len(out)-1] != p {
			out = append(out, p)
		}
	}
	if closed && len(out) > 1 && out[0] == out[len(out)-1] {
		out = out[:len(out)-1]
	}
	return out
}

// A diagonal line has nonzero bounding-box dimensions but no area.
// Allow roundoff in the cross product after the millimetre conversion.
func hasArea(pts []Point) bool {
	if len(pts) < 3 {
		return false
	}
	u := pts[1].sub(pts[0])
	for _, p := range pts[2:] {
		v := p.sub(pts[0])
		a, b := u.X*v.Y, u.Y*v.X
		if math.Abs(a-b) > 1e-12*(math.Abs(a)+math.Abs(b)) {
			return true
		}
	}
	return false
}

func (d *drawing) fill(o *Item, pts []Point, center Point, r float64) error {
	if o.Raw[2] != 0 {
		return nil
	}
	if !hasArea(pts) {
		d.warn(d.lang.tr(msgDegenerateFill))
		return nil
	}
	if i32(o.Raw, 15) == 0xffffff {
		return d.mask(o, pts)
	}
	if r > 0 {
		d.disk(o, center, r, "SP_FILL", "fill", 0)
		return nil
	}
	d.hatch(o, "SP_FILL", true)
	d.ent.put(92, 3, 72, 0, 73, 1, 93, len(pts))
	for _, p := range pts {
		d.ent.xy(10, p)
	}
	d.closeHatch(o, "fill", 0)
	return nil
}
func (d *drawing) poly(o *Item, layer string, pts []Point, closed bool, role string) {
	d.start("LWPOLYLINE", layer, o, false)
	flag := 0
	if closed {
		flag = 1
	}
	if i32(o.Raw, 11) == 2 {
		flag |= 128
	} // Continuous dash phase around corners.
	d.ent.put(100, "AcDbPolyline", 90, len(pts), 70, flag)
	for _, p := range pts {
		d.ent.xy(10, p)
	}
	d.end(o, role, 0)
}

func cubicChain(n int) bool { return n >= 4 && (n-1)%3 == 0 }

// sPlan stores successive cubic Béziers as one start point followed by
// two controls and an endpoint per segment. Triple interior knots preserve
// each segment, including corners. Clamp both ends with four equal knots.
func (d *drawing) bezier(o *Item, layer string, pts []Point) {
	// Codes 72 and 73 are signed 16-bit counts. A cubic spline needs
	// four more knots than control points. Split only at segment joins.
	const maxSegments = (math.MaxInt16 - 5) / 3
	for part := 0; len(pts) > 1; part++ {
		segments := min((len(pts)-1)/3, maxSegments)
		n := 3*segments + 1
		d.start("SPLINE", layer, o, false)
		t := &d.ent
		t.put(100, "AcDbSpline", 210, 0, 220, 0, 230, 1, 70, 8, 71, 3, 72, n+4, 73, n, 74, 0)
		t.put(40, 0)
		for knot := 0; knot <= segments; knot++ {
			t.put(40, knot, 40, knot, 40, knot)
		}
		t.put(40, segments)
		for _, pt := range pts[:n] {
			t.xyz(10, pt)
		}
		d.end(o, "path", part)
		pts = pts[n-1:]
	}
}

func (d *drawing) ends(o *Item, pts []Point) error {
	for side, code := range o.Tail[5:7] {
		if code == 0 {
			continue
		}
		j, step := 0, 1
		if side == 1 {
			j = len(pts) - 1
			step = -1
		}
		tip := pts[j]
		j += step
		for j >= 0 && j < len(pts) && pts[j].sub(tip).norm() < 1e-10 {
			j += step
		}
		if j < 0 || j >= len(pts) {
			d.warn(d.lang.tr(msgZeroLine))
			continue
		}
		u := pts[j].sub(tip)
		dist := u.norm()
		u = u.mul(1 / dist)
		switch code {
		case 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12:
			if err := d.marker(o, code, side, tip, u); err != nil {
				return err
			}
		default:
			d.warn(fmt.Sprintf(d.lang.tr(msgLineEnd), code))
		}
	}
	return nil
}
func (d *drawing) image(o *Item, pts []Point) error {
	w, h := i32(o.Bitmap, 18), i32(o.Bitmap, 22)
	if h < 0 {
		h = -h
	}
	if w <= 0 || h <= 0 || w > 100000 || h > 100000 {
		return fmt.Errorf(d.lang.tr(msgBMPDimensions), o.Pos)
	}
	sum := sha256.Sum256(o.Bitmap)
	name := fmt.Sprintf("SP_%x.bmp", sum[:10])
	d.bitmaps[name] = o.Bitmap
	if d.defByName == nil {
		d.defByName = make(map[string]*raster)
	}
	def := d.defByName[name]
	if def == nil {
		def = &raster{name: name, handle: d.id(), width: w, height: h}
		d.defs = append(d.defs, def)
		d.defByName[name] = def
		d.images.put(3, name, 350, def.handle)
	}
	origin := pts[3]
	u, v := pts[2].sub(origin), pts[0].sub(origin)
	if u.norm() < 1e-8 || v.norm() < 1e-8 || math.Abs(u.X*v.Y-u.Y*v.X) <= 1e-10*u.norm()*v.norm() {
		return fmt.Errorf(d.lang.tr(msgImageBox), o.Pos)
	}
	hnd := d.start("IMAGE", "SP_SHAPE", o, false)
	reactor := d.id()
	def.reactors = append(def.reactors, reactor)
	t := &d.ent
	t.put(100, "AcDbRasterImage", 90, 0)
	t.xyz(10, origin)
	t.xyz(11, u.mul(1/float64(w)))
	t.xyz(12, v.mul(1/float64(h)))
	t.put(13, w, 23, h, 340, def.handle, 70, 3, 280, 0, 281, 50, 282, 50, 283, 0, 360, reactor, 71, 1, 91, 2, 14, -.5, 24, -.5, 14, float64(w)-.5, 24, float64(h)-.5, 290, 0)
	d.end(o, "bitmap", 0)
	d.objects.put(0, "IMAGEDEF_REACTOR", 5, reactor, 330, hnd, 100, "AcDbRasterImageDefReactor", 90, 2, 330, hnd)
	return nil
}

// Guard the generated per-sheet sections, excluding the fixed scaffold.
func (d *drawing) tooLarge() bool {
	return d.ent.Len()+d.objects.Len()+d.groups.Len()+d.images.Len() > 300<<20
}

func (d *drawing) draw(o *Item, part bool) error {
	if d.tooLarge() {
		return fmt.Errorf("%s", d.lang.tr(msgLargeSheet))
	}
	k := o.Kind
	if k == 6 || k == 7 {
		return d.collection(o, part)
	}
	// Skip the whole primitive before creating masks, markers, image
	// references or group members. Other children of the same group stay.
	if d.omitFrame && o.onFrame() {
		return nil
	}
	if k == -1 || k == -2 || k == 3 || k == 10 || k == 11 {
		return d.text(o)
	}
	pts := make([]Point, len(o.Points))
	for j, p := range o.Points {
		pts[j] = p.world(float64(d.sheet.H))
	}
	layer := "SP_SHAPE"
	if part {
		layer = "SP_PART"
	} else if k == 4 || k == 12 {
		layer = "SP_WIRE"
	}
	// Filled shapes retain the saved pen width when the outline is off.
	// In junction records the same byte controls automatic sizing.
	fillOnly := (k == 1 || k == 2 || k == 5) && o.Raw[1] == 1 && o.Raw[2] == 0
	if k != 8 && !fillOnly {
		style := i32(o.Raw, 11)
		if style > 0 && style <= 31 && style != 1 && style != 2 && style != 5 && style != 6 {
			d.warn(d.lang.tr(msgLineStyle))
		}
	}
	switch k {
	case 9:
		return d.image(o, pts)
	case 8:
		diameter := i32(o.Raw, 11)
		if o.Raw[1] == 0 {
			diameter = i32(o.Raw, 3) * i32(o.Raw, 7)
		}
		if diameter <= 0 || diameter > 10000 {
			return fmt.Errorf(d.lang.tr(msgJunction), o.Pos)
		}
		d.disk(o, pts[0], float64(diameter)/20, "SP_DOT", "junction", 0)
	case 4, 12:
		if o.Tail[4] != 0 || o.Tail[11] != 0 || o.Tail[12] != 0 {
			d.warn(d.lang.tr(msgLineDecoration))
		}
		// A loop may have coincident endpoints and still be a real path.
		if allCoincident(pts) {
			d.warn(d.lang.tr(msgZeroLine))
			// A round end needs no direction. Two identical markers
			// represent the same disk. An arrow would need a tangent.
			for side, code := range o.Tail[5:7] {
				if code == 5 {
					width, unit := markerSize(o)
					d.disk(o, pts[0], 2*unit+width/2, "SP_MARK", "dot_end", side)
					break
				}
			}
			return nil
		}
		t := &d.ent
		if k == 12 && cubicChain(len(pts)) {
			d.bezier(o, layer, pts)
		} else if len(pts) == 2 {
			d.start("LINE", layer, o, false)
			t.put(100, "AcDbLine")
			t.xyz(10, pts[0])
			t.xyz(11, pts[1])
			d.end(o, "path", 0)
		} else {
			d.poly(o, layer, pts, false, "path")
			if k == 12 {
				d.warn(d.lang.tr(msgVertexCurve))
			}
		}
		return d.ends(o, pts)
	case 2, 5:
		if len(pts) < 3 || (len(pts) == 3 && pts[0] == pts[2]) {
			return fmt.Errorf(d.lang.tr(msgPolygon), o.Pos)
		}
		pts = contour(pts, true)
		if len(pts) == 1 {
			d.warn(d.lang.tr(msgZeroLine))
			return nil
		}
		if err := d.fill(o, pts, Point{}, 0); err != nil || fillOnly {
			return err
		}
		if i32(o.Raw, 3) > 0 || o.Raw[2] != 0 {
			d.poly(o, layer, pts, len(pts) > 2, "outline")
		}
	case 1:
		if allCoincident(pts) {
			d.warn(d.lang.tr(msgZeroLine))
			return nil
		}
		f := func(off int) float64 { return float64(math.Float32frombits(uint32(i32(o.Tail, off)))) }
		source := Point{f(0), f(4)}
		center := source.world(float64(d.sheet.H))
		// A very short sweep can round to two identical angles. Even
		// when a full ellipse omits its closing vertex, its samples must
		// still reach both sides of the center along each axis.
		lo, hi := pointBounds(o.Points)
		full := fullTurn(f(8), f(12)) && lo.X < source.X && source.X < hi.X &&
			lo.Y < source.Y && source.Y < hi.Y
		radius := 0.
		if full && circularSamples(o.Points, source) {
			for _, p := range pts {
				radius += p.sub(center).norm()
			}
			radius /= float64(len(pts))
		}
		pts = contour(pts, full)
		if radius <= 1e-7 || !hasArea(pts) {
			radius = 0
		}
		if err := d.fill(o, pts, center, radius); err != nil || fillOnly {
			return err
		}
		if radius > 0 {
			d.start("CIRCLE", layer, o, false)
			d.ent.put(100, "AcDbCircle")
			d.ent.xyz(10, center)
			d.ent.put(40, radius)
			d.end(o, "outline", 0)
		} else {
			d.poly(o, layer, pts, full, "outline")
			d.warn(d.lang.tr(msgVertexArc))
		}
	default:
		return fmt.Errorf(d.lang.tr(msgDXFType), o.Pos, k)
	}
	return nil
}
func guid() string {
	var id [16]byte
	rand.Read(id[:])
	id[6] = (id[6] & 15) | 64
	id[8] = (id[8] & 63) | 128
	return fmt.Sprintf("{%X-%X-%X-%X-%X}", id[:4], id[4:6], id[6:8], id[8:10], id[10:])
}
func paper(w, h int) string {
	label := map[[2]int]string{{1189, 841}: "A0", {841, 594}: "A1", {594, 420}: "A2", {420, 297}: "A3", {297, 210}: "A4"}[[2]int{max(w, h), min(w, h)}]
	if label != "" {
		label = "ISO_full_bleed_" + label
	} else {
		label = fmt.Sprintf("sPlan_%dx%d", w, h)
	}
	return fmt.Sprintf("%s_(%d.00_x_%d.00_MM)", label, w, h)
}
func (d *drawing) emit(out io.Writer) error {
	if d.sheet.LegacyEncoding != "" {
		d.warn(fmt.Sprintf(d.lang.tr(msgCheckEncoding), d.sheet.LegacyEncoding))
	}
	for _, item := range d.sheet.Items {
		if err := d.draw(item, false); err != nil {
			return err
		}
	}
	if d.omitFrame && d.nvisible == 0 {
		if d.lang == russian {
			return errors.New("без слоя SP_FRAME на листе нет видимых объектов")
		}
		return errors.New("no visible objects remain without SP_FRAME")
	}
	for _, def := range d.defs {
		t := &d.objects
		t.put(0, "IMAGEDEF", 5, def.handle, 102, "{ACAD_REACTORS", 330, "4A")
		for _, id := range def.reactors {
			t.put(330, id)
		}
		t.put(102, "}", 330, "4A", 100, "AcDbRasterImageDef", 90, 0, 1, def.name, 10, def.width, 20, def.height, 11, .01, 21, .01, 280, 1, 281, 0)
	}
	if d.tooLarge() {
		return fmt.Errorf("%s", d.lang.tr(msgLargeSheet))
	}
	w, h := float64(d.sheet.W), float64(d.sheet.H)
	current := float64(time.Now().Unix())/86400 + 2440587.5
	// Replace markers once in the static scaffold. Text from the drawing is
	// never interpreted as an additional template, expression or hyperlink.
	repl := strings.NewReplacer(
		"@W@", num(w), "@H@", num(h), "@CX@", num(w/2), "@CY@", num(h/2),
		"@PW@", num(w*1.1), "@PH@", num(h*1.1), "@VH@", num(max(h*1.07, w*.8)),
		"@PAPER@", paper(d.sheet.W, d.sheet.H), "@NEXT@", d.id(),
		"@NMASK@", strconv.Itoa(d.nmasks), "@NIMAGE@", strconv.Itoa(d.nimages), "@NDEF@", strconv.Itoa(len(d.defs)),
		"@FINGERPRINTGUID@", guid(), "@VERSIONGUID@", guid(), "@TIME@", num(current),
		"@GROUPDICT@", d.groups.String(), "@IMAGEDICT@", d.images.String(),
		"@ENTITIES@", d.ent.String(), "@OBJECTS@", d.objects.String())
	scaffold := strings.ReplaceAll(strings.ReplaceAll(templateDXF, "\r\n", "\n"), "\n", "\r\n")
	// LibreCAD 2.2 selects its bundled stroke font by style name.
	// Rename only the matching STYLE table record, before inserting entities.
	if d.libreCAD {
		for from, to := range libreLines {
			scaffold = strings.Replace(scaffold, "  2\r\n"+from+"\r\n", "  2\r\n"+to+"\r\n", 1)
		}
		scaffold = strings.Replace(scaffold, "  2\r\nSP_ARIAL_0\r\n", "  2\r\n"+libreStyle+"\r\n", 1)
	}
	_, err := repl.WriteString(out, scaffold)
	return err
}
