package converter

import (
	"bytes"
	"io"
	"math"
	"strconv"
	"strings"
	"testing"
)

// Exercise the serialized file. DXF readers may repair some missing symbols
// automatically, so check references and counts before loading the drawing.
func TestDXFReferencesAndClasses(t *testing.T) {
	header := fixtureHeader(2)
	header[2] = 0
	mask := fixtureJoin(header, fixtureBox(), fixtureFloats(100, 100), make([]byte, 31))
	bmp := fixturePixel()
	img := fixtureJoin(fixtureHeader(9), fixtureBox(),
		fixtureZlib(t, fixtureJoin(fixtureInt(len(bmp)), bmp)), make([]byte, 4))
	d := testDrawing(t, fixturePart(), mask, img, img)
	var output bytes.Buffer
	if err := d.emit(&output); err != nil {
		t.Fatal(err)
	}
	lines := strings.Split(strings.TrimSuffix(output.String(), "\r\n"), "\r\n")
	if len(lines)%2 != 0 {
		t.Fatal("incomplete DXF tag")
	}
	counts, classes := map[string]int{}, map[string]int{}
	layers, handles := map[string]bool{}, map[string]bool{}
	var refs, used []string
	var kind, class, section string
	var seed, largest int64
	for i := 0; i < len(lines); i += 2 {
		code, err := strconv.Atoi(strings.TrimSpace(lines[i]))
		if err != nil {
			t.Fatal(err)
		}
		v := lines[i+1]
		switch {
		case code == 0:
			kind = v
			counts[kind]++
		case kind == "SECTION" && code == 2 && lines[i-1] == "SECTION":
			section = v
		case section == "HEADER":
			if code == 5 && lines[i-1] == "$HANDSEED" {
				seed, err = strconv.ParseInt(v, 16, 64)
			}
		case kind == "CLASS" && code == 1:
			class = v
		case kind == "CLASS" && code == 91:
			classes[class], err = strconv.Atoi(v)
		case kind == "LAYER" && code == 2:
			layers[v] = true
		case code == 8 && (section == "ENTITIES" || section == "BLOCKS"):
			used = append(used, v)
		case (code == 5 && kind != "DIMSTYLE") || code == 105:
			h, e := strconv.ParseInt(v, 16, 64)
			if e != nil || h <= 0 || handles[v] {
				t.Fatalf("invalid or duplicate handle %q", v)
			}
			handles[v] = true
			largest = max(largest, h)
		case (code >= 330 && code <= 369) || (code >= 390 && code <= 399):
			if v != "0" {
				refs = append(refs, v)
			}
		}
		if err != nil {
			t.Fatal(err)
		}
	}
	if seed <= largest || counts["CLASS"] != len(classes) ||
		classes["IMAGE"] != 2 || classes["IMAGEDEF"] != 1 || classes["WIPEOUT"] != 1 {
		t.Fatalf("wrong HANDSEED %X or class counts %v", seed, classes)
	}
	for class, n := range classes {
		if counts[class] != n {
			t.Errorf("class %s declares %d instances, found %d", class, n, counts[class])
		}
	}
	for _, ref := range refs {
		if !handles[ref] {
			t.Errorf("missing handle %s", ref)
		}
	}
	for _, layer := range used {
		if !layers[layer] {
			t.Errorf("missing layer %s", layer)
		}
	}
}

func TestDXFRepeatedPoints(t *testing.T) {
	wire := func(kind, marker byte, coords ...float32) []byte {
		tail := make([]byte, 21)
		tail[6] = marker
		return fixtureJoin(fixtureHeader(kind), fixtureInt(len(coords)/2-1), fixtureFloats(coords...), tail)
	}
	d := testDrawing(t,
		wire(4, 0, 10, 10, 10, 10),
		wire(4, 5, 20, 20, 20, 20, 20, 20),
		wire(12, 3, 40, 40, 40, 40, 40, 40, 40, 40),
		wire(12, 0, 0, 0, 0, 0, 10, 10, 20, 0),
		wire(4, 0, 0, 0, 10, 10, 20, 0, 0, 0),
	)
	if err := d.emit(io.Discard); err != nil {
		t.Fatal(err)
	}
	s := d.ent.String()
	if d.count != 3 || d.warnings[d.lang.tr(msgZeroLine)] != 3 ||
		!strings.Contains(s, "\r\ndot_end\r\n") || !strings.Contains(s, "\r\nLWPOLYLINE\r\n") ||
		!strings.Contains(s, "AcDbSpline\r\n210\r\n0\r\n220\r\n0\r\n230\r\n1\r\n 70\r\n8\r\n") {
		t.Fatal("wrong marker, loop, planar spline or collapsed-path count")
	}
}

func TestDXFDegenerateFills(t *testing.T) {
	polygon := func(color int, coords ...float32) []byte {
		head := fixtureHeader(5)
		head[2] = 0
		copy(head[15:], fixtureInt(color))
		return fixtureJoin(head, fixtureInt(len(coords)/2-1), fixtureFloats(coords...), make([]byte, 27))
	}
	d := testDrawing(t,
		polygon(255, 10, 10, 15, 15, 20, 20),
		polygon(0xffffff, 10, 10, 15, 15, 20, 20),
		polygon(255, 10, 10, 10, 10, 20, 20, 20, 20, 10, 10),
		polygon(255, 10, 10, 15, 15, 15, 15, 20, 5, 10, 10, 10, 10),
		polygon(0xffffff, 10, 10, 15, 15, 15, 15, 20, 5, 10, 10, 10, 10),
	)
	if err := d.emit(io.Discard); err != nil {
		t.Fatal(err)
	}
	s := d.ent.String()
	if d.count != 7 || d.warnings[d.lang.tr(msgDegenerateFill)] != 3 ||
		!strings.Contains(s, " 93\r\n3\r\n") || !strings.Contains(s, " 91\r\n4\r\n") {
		t.Fatal("expected five outlines, a three-point hatch and a closed four-point mask")
	}
}

func TestDXFCollapsedCircleAndShortArc(t *testing.T) {
	oval := func(end float32, coords ...float32) []byte {
		head := fixtureHeader(1)
		head[2] = 0
		copy(head[15:], fixtureInt(255))
		return fixtureJoin(head, fixtureInt(len(coords)/2-1), fixtureFloats(coords...),
			fixtureFloats(100, 100, 0, end), make([]byte, 31))
	}
	d := testDrawing(t, oval(0, 120, 100, 120, 100, 120, 100),
		oval(3.14, 120, 100, 80, 100), oval(0, 120, 100, 100, 120, 80, 100, 100, 80))
	if err := d.emit(io.Discard); err != nil {
		t.Fatal(err)
	}
	s := d.ent.String()
	if d.count != 3 || strings.Count(s, "\r\nCIRCLE\r\n") != 1 ||
		strings.Count(s, "\r\nHATCH\r\n") != 1 || !strings.Contains(s, "\r\nLWPOLYLINE\r\n") {
		t.Fatal("collapsed points became a phantom circle, or the short arc acquired a fill")
	}
}

func TestFullTurnAtFloat32Precision(t *testing.T) {
	pi, turn := float32(math.Pi), float32(2*math.Pi)
	for _, tc := range []struct {
		start, end float32
		full       bool
	}{
		{pi, pi, true},
		{0, turn, true},
		{pi, -pi, true},
		{pi, 3 * math.Pi, true},
		{pi, math.Nextafter32(pi, 4), false},
		{0, math.Nextafter32(turn, 0), false},
		{math.Nextafter32(turn, 7), 0, false},
	} {
		if fullTurn(float64(tc.start), float64(tc.end)) != tc.full {
			t.Errorf("angles %g to %g: want full turn %t", tc.start, tc.end, tc.full)
		}
	}
}

func TestCircularSamplesAfterRounding(t *testing.T) {
	// A rotated ellipse far from the origin and a small circle near it.
	// Round the center and the samples independently, just as in a file.
	rounded := func(x, y float64) Point { return Point{float64(float32(x)), float64(float32(y))} }
	for _, c := range []Point{{-0.1, 0.3}, {9400.7, 6512.9}} {
		for _, ry := range []float64{8, 7.995} {
			var pts []Point
			for i := range 32 {
				a := float64(i) * math.Pi / 16
				x, y := 8*math.Cos(a), ry*math.Sin(a)
				pts = append(pts, rounded(c.X+0.8*x-0.6*y, c.Y+0.6*x+0.8*y))
			}
			if circularSamples(pts, rounded(c.X, c.Y)) != (ry == 8) {
				t.Errorf("wrong classification for center %v and radii 8, %g", c, ry)
			}
		}
	}
}

// Both plot contexts use the original sheet in millimetres. AutoCAD reserves
// plot type 5 for layout tabs. Model uses the corresponding drawing limits.
func TestDXFPlotSettingsMatchSource(t *testing.T) {
	for _, size := range [][2]int{{210, 297}, {297, 210}, {420, 297}, {841, 594}, {160, 80}, {367, 333}} {
		w, h := size[0], size[1]
		d := testDrawing(t, fixtureLine())
		d.sheet.W, d.sheet.H = w, h
		var out bytes.Buffer
		if err := d.emit(&out); err != nil {
			t.Fatal(err)
		}
		data := strings.Split(out.String(), "100\r\nAcDbPlotSettings\r\n")
		if len(data) != 3 {
			t.Fatalf("expected Model and Layout1 plot settings, got %d records", len(data)-1)
		}
		for i, ctx := range []struct{ name, area string }{{"Model", "2"}, {"Layout1", "5"}} {
			body, rest, found := strings.Cut(data[i+1], "100\r\nAcDbLayout\r\n")
			if !found || !strings.HasPrefix(rest, "  1\r\n"+ctx.name+"\r\n") {
				t.Fatalf("missing %s layout", ctx.name)
			}
			lines := strings.Split(strings.TrimSuffix(body, "\r\n"), "\r\n")
			fields := map[string]string{}
			for j := 0; j+1 < len(lines); j += 2 {
				fields[strings.TrimSpace(lines[j])] = lines[j+1]
			}
			for code, value := range map[string]string{
				"4": paper(w, h), "40": "0.0", "41": "0.0", "42": "0.0", "43": "0.0",
				"44": strconv.Itoa(w), "45": strconv.Itoa(h), "72": "1", "74": ctx.area,
				"142": "1.0", "143": "1.0",
			} {
				if fields[code] != value {
					t.Errorf("%dx%d %s plot code %s: got %q, want %q", w, h, ctx.name, code, fields[code], value)
				}
			}
			flags, err := strconv.Atoi(fields["70"])
			if err != nil || (flags&1024 != 0) != (ctx.name == "Model") || flags&128 == 0 {
				t.Errorf("%s missing model/lineweight plot flags: %d", ctx.name, flags)
			}
		}
	}
}

func TestDXFBezierChain(t *testing.T) {
	// The repeated control point at the join is intentional.
	pts := fixtureFloats(0, 0, 100, 0, 100, 200, 200, 200, 200, 200, 300, 100, 400, 200)
	d := testDrawing(t, fixtureJoin(fixtureHeader(12), fixtureInt(6), pts, make([]byte, 21)))
	if err := d.emit(io.Discard); err != nil {
		t.Fatal(err)
	}
	if d.count != 1 || len(d.warnings) > 0 || !strings.Contains(d.ent.String(), "\r\nSPLINE\r\n") {
		t.Fatalf("expected one spline, got %d entities, warnings %v", d.count, d.warnings)
	}
	const counts = " 71\r\n3\r\n 72\r\n11\r\n 73\r\n7\r\n 74\r\n0\r\n"
	knots := strings.Repeat(" 40\r\n0\r\n", 4) + strings.Repeat(" 40\r\n1\r\n", 3) + strings.Repeat(" 40\r\n2\r\n", 4)
	if !strings.Contains(d.ent.String(), counts+knots) {
		t.Fatal("wrong cubic spline degree, control point count or knot vector")
	}
	if svg := d.previewSVG(maxPreviewBytes); !strings.Contains(svg, `d="M0 0 C10 0 10 20 20 20 C20 20 30 10 40 20"`) {
		t.Fatalf("expected two connected cubic paths in preview, got %s", svg)
	}
}

func TestDXFBezierKnotCountLimit(t *testing.T) {
	// The first chain over the signed 16-bit knot limit must split at
	// a shared endpoint. The extra entity must not introduce new markers.
	const n = 32764
	xy := make([]float32, 2*n)
	for i := range n {
		xy[i*2] = float32(i)
	}
	tail := make([]byte, 21)
	tail[5], tail[6] = 5, 5
	d := testDrawing(t, fixtureJoin(fixtureHeader(12), fixtureInt(n-1), fixtureFloats(xy...), tail))
	if err := d.emit(io.Discard); err != nil {
		t.Fatal(err)
	}
	s := d.ent.String()
	if strings.Count(s, "\r\nSPLINE\r\n") != 2 || strings.Count(s, "\r\ndot_end\r\n") != 2 ||
		!strings.Contains(s, " 72\r\n32765\r\n 73\r\n32761\r\n") ||
		!strings.Contains(s, " 72\r\n8\r\n 73\r\n4\r\n") ||
		!strings.Contains(s, " 10\r\n3276\r\n 20\r\n210\r\n 30\r\n0\r\n1001\r\nSPLAN8\r\n") ||
		!strings.Contains(s, " 40\r\n1\r\n 10\r\n3276\r\n 20\r\n210\r\n") {
		t.Fatal("curve split changed the endpoint, markers or knot count")
	}
}

func TestDXFNoOutlinePreservesFill(t *testing.T) {
	// Explicitly disabled borders can still carry a non-zero saved pen.
	// The blue contour, red fill and white mask must remain independent.
	for _, hide := range []byte{0, 1} {
		header := func(kind byte, color int) []byte {
			h := fixtureHeader(kind)
			h[1], h[2] = hide, 0
			copy(h[7:], fixtureInt(0xff0000))
			copy(h[15:], fixtureInt(color))
			return h
		}
		rect := fixtureJoin(header(2, 0xffffff), fixtureBox(), fixtureFloats(100, 100), make([]byte, 31))
		tri := fixtureJoin(header(5, 255), fixtureInt(2), fixtureFloats(0, 0, 0, 40, 40, 0), make([]byte, 27))
		circle := fixtureJoin(header(1, 255), fixtureInt(3), fixtureFloats(120, 100, 100, 120, 80, 100, 100, 80),
			fixtureFloats(100, 100, 0, 0), make([]byte, 31))
		d := testDrawing(t, rect, tri, circle)
		if err := d.emit(io.Discard); err != nil {
			t.Fatal(err)
		}
		s, svg := d.ent.String(), d.previewSVG(maxPreviewBytes)
		borders := 3 * (1 - int(hide))
		if d.count != 3+borders || strings.Count(s, "\r\noutline\r\n") != borders ||
			strings.Count(s, "\r\nHATCH\r\n") != 2 || strings.Count(s, "\r\nWIPEOUT\r\n") != 1 ||
			strings.Count(svg, `stroke="#0000ff"`) != borders || strings.Count(svg, `fill="#ff0000"`) != 2 {
			t.Fatalf("noOutline=%d: fill or border changed, got %d objects: %s", hide, d.count, svg)
		}
	}
}

// Turning off SP_FRAME must hide both the outlines and the auxiliary
// geometry. A leftover mask can obscure a wire in the circuit below.
func TestDXFFrameIncludesAuxiliaryEntities(t *testing.T) {
	line := fixtureLine()
	line[11] = 1
	line[len(line)-21+5] = 1 // hollow arrow with mask
	mask := fixtureJoin(fixtureHeader(2), fixtureBox(), fixtureFloats(100, 100), make([]byte, 31))
	mask[2] = 0
	fill := bytes.Clone(mask)
	copy(fill[15:], fixtureInt(255))
	dot := fixtureJoin(fixtureHeader(8), fixtureFloats(100, 100))
	dot[1], dot[11] = 1, 12
	column := fixtureJoin(fixtureHeader(10), fixtureBox(), []byte{0}, fixtureFont(),
		make([]byte, 5), fixtureInt(29), fixtureInt(2), fixtureText("A"), fixtureText("B"), make([]byte, 7))
	records := [][]byte{line, mask, fill, dot, column, previewRaster(t, fixtureBox(), fixturePixel())}
	for _, record := range records {
		record[23] = 1
	}
	records = append(records, fixtureLabel(3, "R1"))
	d := testDrawing(t, records...)
	if err := d.emit(io.Discard); err != nil {
		t.Fatal(err)
	}
	s := d.ent.String()
	if n := strings.Count(s, "  8\r\nSP_FRAME\r\n"); n != 12 || d.count != 13 || d.nframe != n || d.nvisible != 13 ||
		strings.Count(s, "  8\r\nSP_TEXT\r\n") != 1 {
		t.Fatalf("got %d frame entities of %d, want 12 of 13", n, d.count)
	}
	if d.nmasks != 2 || d.nimages != 1 || strings.Count(s, "  6\r\nSP_DASH\r\n") != 1 {
		t.Fatal("mask, bitmap or line style changed")
	}
	clean := testDrawing(t, records...)
	clean.omitFrame = true
	if err := clean.emit(io.Discard); err != nil {
		t.Fatal(err)
	}
	if clean.count != 1 || clean.nvisible != d.nvisible-d.nframe || clean.nframe != 0 ||
		!strings.Contains(clean.ent.String(), "  1\r\nR1\r\n") || clean.nmasks != 0 ||
		clean.nimages != 0 || len(clean.defs) != 0 || len(clean.bitmaps) != 0 || clean.images.Len() != 0 {
		t.Fatal("filtered DXF must contain only R1 and no bitmap assets")
	}
}

func TestDXFHiddenFrameText(t *testing.T) {
	d := testDrawing(t, fixturePart())
	for _, item := range d.sheet.Items[0].Kids[1:] {
		item.Raw[23] = 1
	}
	if err := d.emit(io.Discard); err != nil {
		t.Fatal(err)
	}
	s := d.ent.String()
	if !strings.Contains(s, "  8\r\nSP_FRAME\r\n") || !strings.Contains(s, "  8\r\nSP_HIDDEN\r\n") {
		t.Fatal("expected visible reference on the frame and value on the hidden layer")
	}
	if strings.Contains(d.previewSVG(maxPreviewBytes), "24 В") {
		t.Fatal("a hidden frame value became visible")
	}
	if d.nframe != 1 || d.nvisible != d.count-1 {
		t.Fatal("hidden value counted in the frame or visible geometry")
	}
}

func TestDXFOmitFrameNestedGroups(t *testing.T) {
	d := testDrawing(t, fixturePart())
	part := d.sheet.Items[0]
	part.Kids[0].Kids[0].Raw[23] = 1 // line with two ends, inside a nested group
	part.Kids[1].Raw[23] = 1         // reference
	part.Kids[2].Raw[23] = 1         // hidden value
	d.omitFrame = true
	if err := d.emit(io.Discard); err != nil {
		t.Fatal(err)
	}
	s := d.ent.String()
	// The inner group contains A1, the outer group contains A1 and the value.
	if d.count != 2 || d.nvisible != 1 || d.nframe != 0 || d.ngroups != 2 ||
		strings.Count(d.objects.String(), "340\r\n") != 3 ||
		!strings.Contains(s, "  8\r\nSP_HIDDEN\r\n") || !strings.Contains(s, "  1\r\n24 В\r\n") ||
		!strings.Contains(s, "  1\r\nA1\r\n") || strings.Contains(s, "  8\r\nSP_FRAME\r\n") {
		t.Fatal("filtered group lost a member or kept frame geometry")
	}
}

func TestDXFOmitFrameRejectsEmptySheet(t *testing.T) {
	line := fixtureLine()
	line[23] = 1
	hidden := testDrawing(t, fixturePart())
	hidden.sheet.Items = hidden.sheet.Items[0].Kids[2:]
	for _, d := range []*drawing{testDrawing(t), testDrawing(t, line), hidden} {
		d.omitFrame = true
		var out bytes.Buffer
		if err := d.emit(&out); err == nil || out.Len() != 0 {
			t.Fatal("unframed copy must fail before writing a sheet without visible geometry")
		}
	}
}
