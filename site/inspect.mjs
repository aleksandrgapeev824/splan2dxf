// Stream record counts and optionally keep a bounded 2D snapshot. Never follow image or XREF paths.
const limit = 32 * 1024 * 1024;
// Track standard entity types whose substitution can be invisible in the
// summary. Only fixed DXF names may enter the clipboard, never custom names.
const detail = new Set([
  "3DFACE", "3DSOLID", "ARC", "ATTDEF", "BODY", "CIRCLE", "DIMENSION", "ELLIPSE",
  "LEADER", "LINE", "LWPOLYLINE", "MESH", "MLINE", "MTEXT", "MULTILEADER",
  "POINT", "POLYLINE", "RAY", "REGION", "SHAPE", "SPLINE", "TEXT", "TRACE", "XLINE"
]);
// STYLE describes the requested font. CAD may select a different font at
// display time. Do not open the referenced files or guess a system fallback.
function styleString(s, utf8) {
  if (s.length > 512 || (!utf8 && /[^\x00-\x7f]/.test(s))) return null;
  s = s.replace(/\\U\+([0-9a-fA-F]{4})/g, (_, h) => String.fromCharCode(parseInt(h, 16)));
  return /[\u0000-\u001f\u007f-\u009f\ud800-\udfff\ufffd]/u.test(s) ? null : s;
}

function styleTable() {
  const fonts = new Map();
  let active = false, row, bytes = 0, overflow = false;
  function finish() {
    if (!row) return;
    const name = row[2]?.toLowerCase();
    if (!name) return;
    if (fonts.size >= 4096 || bytes > 1024 * 1024) {
      // A later duplicate could invalidate even an earlier definition.
      overflow = true;
      fonts.clear();
      return;
    }
    let font = null;
    const face = row[1000], flags = row[1071], file = row[3] || "";
    const extended = face !== undefined || flags !== undefined;
    if (!row.bad && !fonts.has(name) && !(row[70] & 1) && (file || face) &&
        (!extended || (face && Number.isInteger(flags)))) {
      font = {file, big:row[4] || "", face:face || "",
        bold:!!(flags & 0x02000000), italic:!!(flags & 0x01000000)};
    }
    fonts.set(name, font);
  }
  return {fonts, read(record, code, value, utf8) {
    if (overflow) return;
    if (code === 0) {
      finish();
      if (value === "TABLE" || value === "ENDTAB" || value === "ENDSEC") active = false;
      row = active && value === "STYLE" ? {} : null;
      return;
    }
    if (record === "TABLE" && code === 2) active = value === "STYLE";
    if (!row) return;
    if (code === 1001) {
      row.acad = value.toUpperCase() === "ACAD";
      if (row.acad && row.seen) row.bad = true;
      if (row.acad) row.seen = true;
      return;
    }
    if (![2,3,4,70].includes(code) && !(row.acad && (code === 1000 || code === 1071))) return;
    bytes += value.length;
    if (code in row) row.bad = true;
    if (code === 70 || code === 1071) {
      if (!/^[+-]?\d{1,10}$/.test(value) || Number(value) < -2147483648 || Number(value) > 2147483647) row.bad = true;
      row[code] = Number(value);
    } else {
      const field = styleString(value, utf8);
      if (field === null) row.bad = true;
      if (!(code in row)) row[code] = field;
    }
  }};
}

// Never pick a legacy code page from the shape of the letters. D0 A8 is
// both UTF-8 for Ш and Windows-1251 for РЁ. Keep such requests out of XY
// matching, even if the header names one of the two Windows encodings.
const legacyVersions = new Set([1009,1012,1014,1015,1018]);
function labelReader(bytes) {
  const data = ArrayBuffer.isView(bytes) ?
    new Uint8Array(bytes.buffer,bytes.byteOffset,bytes.byteLength) : new Uint8Array(bytes);
  let page, decoder, previous = 0, offset = 0;
  // The main scanner uses UTF-8 character offsets. Revisit original bytes
  // only for a declared legacy page, advancing monotonically, including CRLF.
  function raw(line) {
    while (previous + 1 < line) {
      offset = data.indexOf(10,offset) + 1;
      previous++;
    }
    previous = line;
    let end = data.indexOf(10,offset);
    if (end < 0) end = data.length;
    const field = data.subarray(offset,end - Number(data[end-1] === 13));
    offset = end + 1;
    return field;
  }
  return {
    declare(value) {
      page = page === undefined && /^ANSI_125[12]$/i.test(value) ? value.slice(-4) : null;
    },
    read(row, value, line, version) {
      if (row.reading && row.reading !== "declared") return value;
      if (!/[^\x00-\x7f]/.test(value)) return value;
      const replaced = value.includes("\ufffd");
      if (version >= 1021) {
        if (replaced) row.reading = "invalid";
        return value;
      }
      if (page && legacyVersions.has(version) && replaced && value.length <= 2048) {
        const field = raw(line);
        // Reject undefined bytes even in runtimes mapping them to C1 controls.
        const undefinedByte = page === "1251" ? field.includes(0x98) :
          field.some(b => [0x81,0x8d,0x8f,0x90,0x9d].includes(b));
        // A literal UTF-8 replacement character also decodes to U+FFFD.
        // Do not reinterpret these three bytes as a Windows label.
        const damaged = field.some((b,i) => b === 0xef && field[i+1] === 0xbf && field[i+2] === 0xbd);
        if (!undefinedByte && !damaged) {
          if (!decoder) decoder = new TextDecoder("windows-" + page);
          row.reading = "declared";
          return decoder.decode(field);
        }
      }
      row.reading = replaced ? "unknown" : "ambiguous";
      return value;
    },
    record(snapshot,row) {
      if (!row.reading) return;
      const report = snapshot.reading || (snapshot.reading = {
        page:page || "", declared:0, ambiguous:0, unknown:0, invalid:0
      });
      report[row.reading]++;
      // Offer one short local preview per encoding. Never include it in the
      // clipboard report, or show arbitrary formatting or hidden text.
      const key = row.reading === "ambiguous" ? "sample" : "declaredSample";
      if (["ambiguous","declared"].includes(row.reading) && !report[key] && !row[60] &&
          row[8]?.toUpperCase() !== "SP_HIDDEN" && !row.bad && !row.chunked) {
        const text = row.directive ? inlineRun(row)?.body : row[1];
        if (text && text.length <= 64 && /[^\x00-\x7f]/.test(text) &&
            !/[\\{}^\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ufffd]/u.test(text)) report[key] = text;
      }
      if (row.reading !== "declared") row.reason = "encoding";
    }
  };
}

export function inspect(bytes, types, snapshot) {
  const table = snapshot && styleTable();
  let row, version, size = 0, vertices = 0;
  // Include skipped MTEXT at a shared insertion point. Omitting a formatted
  // neighbour must never turn the remaining label into a unique candidate.
  const anchors = new Map(), unreadable = new Set();
  let crowded = false;
  const omitted = {encoding:0, markup:0, layout:0};
  if (snapshot) Object.assign(snapshot, {rows:[], limited:false});
  const fail = reason => { throw new Error(reason); };
  if (bytes.byteLength > limit) fail("large");
  const src = new TextDecoder().decode(bytes);
  if (/^AutoCAD Binary DXF/i.test(src) || src.includes("\0")) fail("binary");
  const reader = snapshot && labelReader(bytes);
  let offset = 0, lineNumber = 0;
  function line(raw = false) {
    lineNumber++;
    if (offset >= src.length) fail("invalid");
    const nl = src.indexOf("\n", offset);
    const end = nl < 0 ? src.length : nl;
    if (end - offset > 65536) fail("invalid");
    const value = src.slice(offset, end).replace(/\r$/, "");
    offset = end + 1;
    return raw ? value : value.trim();
  }
  let measurement;
  const stats = {model:0, text:0, hatches:0, masks:0, solids:0, groups:0, images:0, inserts:0, units:null};
  let section = "", variable = "", record = "", paper = false;
  let entities = false, done = false;
  function finish() {
    if (section === "OBJECTS" && record === "GROUP") stats.groups++;
    if (section !== "ENTITIES" || paper || !record ||
        ["VERTEX", "SEQEND", "ATTRIB"].includes(record)) return;
    stats.model++;
    if (row) {
      reader.record(snapshot,row);
      if (record === "TEXT" && row.reason === "encoding") {
        // A skipped neighbour must not make an overlapping TEXT unique.
        const pos = (row[72] || row[73]) && ![3,5].includes(row[72]) ? 11 : 10;
        if (unreadable.size < 20000) unreadable.add([rounded(row[pos]),rounded(row[pos+10])].join());
        else crowded = true;
      }
      if (row.directive) collectInline(snapshot, row);
      const item = project(record, row);
      if (row.mtext) {
        if (!item) omitted[row.reason || "layout"]++;
        if (Number.isFinite(row[10]) && Number.isFinite(row[20])) {
          const key = rounded(row[10]) + "," + rounded(row[20]);
          if (anchors.has(key)) {
            const previous = anchors.get(key);
            if (previous) previous.overlap = true;
            if (item) item.overlap = true;
          } else if (anchors.size < 20000) anchors.set(key, item);
          // Beyond the index budget only exact matches are safe. A long
          // list of skipped labels must not disable comparison of other types.
          else if (item) item.overlap = true;
        }
      }
      if (item && !snapshot.limited) {
        if (record === "TEXT" || record === "MTEXT") {
          if (row.inline) item.inline = row.inline;
          item.style = row.style === undefined ? "STANDARD" : row.style;
          size += (item.style?.length || 0) + (item.inline?.length || 0);
        }
        size += row[1]?.length || 0;
        vertices += item.points.length;
        if (snapshot.rows.length >= 20000 || size > 1024 * 1024 || vertices > 100000) {
          snapshot.limited = true;
          snapshot.rows.length = 0;
        } else snapshot.rows.push(item);
      }
    }
    if (types && detail.has(record)) types[record] = (types[record] || 0) + 1;
    if (record === "TEXT" || record === "MTEXT") stats.text++;
    if (record === "HATCH") stats.hatches++;
    if (record === "SOLID") stats.solids++;
    if (record === "WIPEOUT") stats.masks++;
    if (record === "IMAGE") stats.images++;
    if (record === "INSERT") stats.inserts++;
  }
  while (offset < src.length) {
    const key = line();
    if (!key && !src.slice(offset).trim()) break;
    if (!/^\d{1,4}$/.test(key)) fail("invalid");
    const code = Number(key), value = line(code === 1 && (record === "TEXT" || record === "MTEXT"));
    if (code === 999) continue;
    if (section === "TABLES" && table) table.read(record, code, value, version >= 1021);
    if (done || (variable === "$INSUNITS" && code !== 70)) fail("invalid");
    if (section === "?") {
      if (code !== 2 || !/^[A-Z0-9_]+$/.test(value)) fail("invalid");
      section = value;
      if (section === "ENTITIES") {
        if (entities) fail("invalid");
        entities = true;
      }
    } else if (code === 0) {
      finish();
      variable = record = "";
      paper = false;
      if (value === "SECTION" && !section) section = "?";
      else if (value === "ENDSEC" && section) section = "";
      else if (value === "EOF" && !section) done = true;
      else if (!section || !value || ["EOF", "SECTION", "ENDSEC"].includes(value)) fail("invalid");
      else record = value;
      row = snapshot && !snapshot.limited && section === "ENTITIES" && supported.has(record) ? {} : null;
      if (row && record === "LWPOLYLINE") row.path = [];
      if (row && record === "HATCH") row.hatch = [];
      if (row && record === "TEXT") row.legacy = legacyVersions.has(version);
      if (row && record === "MTEXT") {
        row.mtext = true;
        row.utf8 = version >= 1021;
      }
    } else if (section === "HEADER") {
      if (code === 9) variable = value;
      else if (variable === "$ACADVER") {
        version = version === undefined && code === 1 && /^AC[0-9]{4}$/.test(value) ? Number(value.slice(2)) : 0;
        variable = "";
      } else if (variable === "$DWGCODEPAGE") {
        if (reader) reader.declare(code === 3 ? value : "");
        variable = "";
      } else if (variable === "$MEASUREMENT") {
        measurement = measurement === undefined && code === 70 && /^[01]$/.test(value) ? Number(value) : null;
        variable = "";
      } else if (variable === "$INSUNITS" && code === 70) {
        if (!/^\d{1,5}$/.test(value)) fail("invalid");
        // Once two declarations disagree, a later repetition cannot
        // establish what an importer used.
        const unit = Number(value);
        if (stats.units !== null && stats.units !== unit) stats.unitConflict = true;
        stats.units = stats.unitConflict ? null : unit;
        variable = "";
      }
    } else if (!section || (section === "ENTITIES" && !record)) fail("invalid");
    else if (section === "ENTITIES" && code === 67) {
      // A corrupt space flag must not make a paper entity look like model data.
      if (!/^\+?0*[01]$/.test(value)) fail("invalid");
      paper = Number(value) === 1;
    } else if (row && (code === 1 || (row.mtext && code === 3)) &&
               (record === "TEXT" || record === "MTEXT")) {
      const text = reader.read(row,value,lineNumber,version);
      capture(row,code,text);
    } else if (row && code === 7 && (record === "TEXT" || record === "MTEXT")) {
      row.style = row.style === undefined ? styleString(value, version >= 1021) : null;
    } else if (row) capture(row, code, value);
  }
  if (!done || !entities) fail("invalid");
  // FreeCAD 1.0 can fall back to imperial units in this case. This hint
  // must never supply missing units for the comparison.
  if (!stats.units && !stats.unitConflict && measurement === 0) stats.imperialHint = true;
  if (snapshot) {
    Object.assign(snapshot, {units:stats.units, omitted, skipped:stats.model - snapshot.rows.length});
    for (const item of snapshot.rows) {
      if (item.kind === "TEXT" && (crowded || unreadable.has(String(item.points[0])))) item.blocked = true;
      if (item.style) item.font = table.fonts.get(item.style.toLowerCase()) || null;
    }
  }
  return stats;
}

// Collect only flat model-space primitives. Unknown fields stay out of the
// projection. The inventory above remains available even after these limits.
const supported = new Set(["LINE", "CIRCLE", "TEXT", "MTEXT", "LWPOLYLINE", "SOLID", "HATCH"]);
// Keep the DXF type in reports, but never match a dot against a polygon,
// even if source tags are identical and a vertex lies on the dot's centre.
const family = r => r.layer || r.kind;
const pathKind = r => r.kind === "LWPOLYLINE" || r.kind === "SOLID" || r.layer === "SP_FILL";
const roundKind = r => r.kind === "CIRCLE" || r.layer === "SP_DOT";
// disk() in dxf.go writes one external edge path. Codes 10/20 also occur
// in the elevation and seed data, so never collect all XY pairs as centres.
const arcCodes = [72, 10, 20, 40, 50, 51, 73];
const tail = [97, 75, 76, 98];
const dotCodes = [91, 92, 93, ...arcCodes, ...arcCodes, ...tail];
const fillHeader = [91, 92, 72, 73, 93];
function hatchCode(row) {
  const data = row.hatch, i = data.length;
  if (i === 0) row.layer = row[8]?.toUpperCase();
  if (row.layer === "SP_DOT") return dotCodes[i];
  if (row.layer !== "SP_FILL") return;
  if (i < fillHeader.length) return fillHeader[i];
  const count = data[4], offset = i - fillHeader.length;
  if (!Number.isInteger(count) || count < 3 || count > 129) return;
  return offset < 2*count ? (offset % 2 ? 20 : 10) : tail[offset - 2*count];
}

function hatch(row) {
  const data = row.hatch;
  if (row[2] !== "SOLID" || row[70] !== 1 || row[71] !== 0 ||
      row[10] !== 0 || row[20] !== 0 || data[0] !== 1) return;
  const [refs, style, pattern, seeds] = data.slice(-tail.length);
  if (refs || seeds || ![0,1,2].includes(style) || pattern !== 1) return;
  if (row.layer === "SP_FILL") {
    // One closed polyline. Code 72 here is the bulge flag.
    const [, flags, bulge, closed, n] = data;
    if (![2,3].includes(flags) || bulge !== 0 || closed !== 1 ||
        data.length !== fillHeader.length + 2*n + tail.length) return;
    const points = [];
    for (let i = fillHeader.length; i < data.length - tail.length; i += 2) {
      points.push([rounded(data[i]), rounded(data[i+1])]);
    }
    // GDAL repeats the first XY at the end and omits the external bit.
    // Only discard a closing duplicate on this explicitly closed boundary.
    if (String(points[0]) === String(points.at(-1))) points.pop();
    if (points.length > 128 || new Set(points.map(String)).size < 3) return;
    return {points:canonical(points, true), props:[true]};
  }
  if (data.length !== dotCodes.length) return;
  const [, flags, edges, type, x, y, radius, start, end, ccw,
    type2, x2, y2, radius2, start2, end2, ccw2] = data;
  if (flags !== 1 || edges !== 2 || type !== 2 || type2 !== 2 ||
      rounded(x) !== rounded(x2) || rounded(y) !== rounded(y2) ||
      rounded(radius) <= 0 || rounded(radius) !== rounded(radius2)) return;
  // Two copies of the same semicircle are not a disk. A changed seam or
  // reversing both edges leaves the centre and radius unchanged.
  const angle = a => rounded((a % 360 + 360) % 360) % 360;
  if (![0,1].includes(ccw) || ccw !== ccw2 || angle(end - start) !== 180 ||
      angle(end2 - start2) !== 180 || angle(start2 - start) !== 180) return;
  return {points:[[rounded(x), rounded(y)]], props:[rounded(radius)]};
}
const fields = new Set([1, 8, 10, 11, 12, 13, 20, 21, 22, 23, 30, 31, 32, 33, 38, 39, 40,
  41, 42, 43, 50, 60, 70, 72, 73, 90, 210, 220, 230]);
// Single horizontal MTEXT only. In particular, group 71 is the attachment
// point, not TEXT alignment. Group 3 chunks, columns and direction vectors
// require a layout parser. Keep collecting XY even if the content is excluded.
const mtextCodes = new Set([1, 5, 6, 7, 8, 10, 20, 30, 40, 41, 42, 43, 50, 60,
  62, 71, 72, 100, 210, 220, 230, 330, 370, 410, 420]);

// Count explicit font requests even when a CAD writer omitted units or
// supplied a wrapping width. Only one run covering the entire label is safe.
// A QGIS height prefix is useful for the inventory, not for XY comparison.
function inlineRun(row) {
  let raw = row[1];
  if (!raw || row.bad || row.chunked || raw.length >= 250) return;
  if (raw.startsWith("{") && raw.endsWith("}")) raw = raw.slice(1,-1);
  const match = /^\\[fF]([^;]+);(?:\\H(\d+(?:\.\d+)?x?);)?(.+)$/u.exec(raw);
  if (!match) return;
  const [, declaration, height, body] = match;
  if (height && !(parseFloat(height) > 0)) return;
  if (/[{}^]|\\(?!~|U\+[0-9a-fA-F]{4})|%%|%<|>%/.test(body)) return;
  const [name, ...flags] = declaration.split("|");
  if (!name || name.length > 96 || name.trim() !== name ||
      /[\\/:{}<>%\u202a-\u202e\u2066-\u2069]/u.test(name) || !styleString(name,row.utf8)) return;
  const seen = new Set();
  for (const flag of flags) {
    if (!/^(?:[bi][01]|[cp]\d{1,3})$/.test(flag) || seen.has(flag[0])) return;
    seen.add(flag[0]);
  }
  return {font:[name,...flags.sort()].join("|"), body, height};
}

function collectInline(snapshot,row) {
  const info = snapshot.inline ??= {fonts:new Map(), unknown:0};
  const run = inlineRun(row);
  if (!run) { info.unknown++; return; }
  const key = run.font.toLowerCase();
  if (info.fonts.has(key)) info.fonts.get(key).count++;
  else if (info.fonts.size < 128) info.fonts.set(key,{name:run.font,count:1});
  else info.unknown++;
  if (!run.height) {
    row.inline = run.font;
    row[1] = run.body;
  }
}

function inlineChanges(result, left, right) {
  if (result.limited || (!left && !right)) return;
  const a = left?.fonts || new Map(), b = right?.fonts || new Map();
  const keys = new Set([...a.keys(), ...b.keys()]);
  const counts = fonts => [...fonts.values()].reduce((sum,f) => sum + f.count,0);
  const report = result.inline = {counts:[counts(a),counts(b)],
    unknown:[left?.unknown || 0,right?.unknown || 0], groups:[], changes:0, paired:0, examples:[]};
  for (const key of keys) {
    const before = a.get(key), after = b.get(key);
    report.groups.push({name:(before || after).name, from:before?.count || 0, to:after?.count || 0});
  }
  report.groups.sort((x,y) => Number(x.from === x.to) - Number(y.from === y.to));
  report.more = report.groups.length > 12;
  report.groups.length = Math.min(report.groups.length,12);
  return (x,y,uncertain) => {
    if ((!x.inline && !y.inline) || uncertain || x.overlap || y.overlap) return;
    report.paired++;
    if (x.inline?.toLowerCase() === y.inline?.toLowerCase()) return;
    report.changes++;
    if (report.examples.length < 12) {
      report.examples.push({point:x.points[0],from:x.inline,to:y.inline});
    }
  };
}

function plainMtext(row) {
  const raw = row[1];
  if (!raw || raw.length >= 250) return "markup";
  // Byte decoding is complete. Decode DXF escapes once, never strip formatting.
  const text = raw.replace(/\\(?:~|U\+([0-9a-fA-F]{4}))/g,
    (_, hex) => hex ? String.fromCharCode(parseInt(hex, 16)) : "\u00a0");
  if (/[\\{}^\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff\ufffd]|%%|%<|>%/u.test(text)) return "markup";
  row[1] = text;
}

function capture(row, code, value) {
  if (row.mtext && (code === 1 || code === 3)) {
    if (/\\[fF]/.test(value)) row.directive = true;
    if (code === 3) row.chunked = true;
  }
  if (row.mtext && !mtextCodes.has(code)) {
    row.reason = code === 3 ? "markup" : "layout";
    return;
  }
  // SPLAN8 offsets distinguish repeated symbols on a resave. Handles do not.
  if (code === 1001) row.source = value === "SPLAN8" ? [] : null;
  else if (row.source && code >= 1000 && row.source.length < 4) {
    row.source.push(value.length <= 64 ? [code, value] : null);
  }
  if (row.bad && !(row.mtext && (code === 10 || code === 20))) return;
  const boundary = row.hatch && code < 1000 && (code === 91 || row.hatch.length);
  if (boundary) {
    // Strict, bounded grammar. Reject extra loops, seeds, gradients or
    // partial edges instead of allocating from a count supplied by a DXF.
    if (code !== hatchCode(row)) { row.bad = true; return; }
  } else if (row.hatch && ((code >= 72 && code <= 99) || (code >= 450 && code <= 470) ||
             (code >= 40 && code <= 53))) {
    // Edge, pattern and gradient data cannot precede the path count.
    row.bad = true;
    return;
  } else if (!fields.has(code) && !(row.hatch && (code === 2 || code === 71)) &&
             !(row.mtext && code === 71)) return;
  if ((!boundary && code in row) || value.length > (code === 1 ? 2048 : 256)) {
    row.bad = true;
  } else if (code === 1 || code === 2 || code === 8) row[code] = value;
  else if (/^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/.test(value) &&
           Math.abs(Number(value)) <= 1e9) {
    const n = Number(value);
    if (boundary) row.hatch.push(n);
    else if (row.path && (code === 10 || code === 20)) {
      // Do not preallocate from a declared vertex count. Require complete XY pairs.
      if (row.path.length >= 256 || code !== (row.path.length % 2 ? 20 : 10)) row.bad = true;
      else row.path.push(rounded(n));
    } else if (row.path && code >= 40 && code <= 43) {
      // Variable and constant widths and bulged segments are not plain lines.
      if (n !== 0) row.bad = true;
    } else row[code] = n;
  } else row.bad = true;
}

// Millionth of one drawing unit. Round off text serialization noise only.
const rounded = n => Math.round(n * 1e6) / 1e6;
function project(kind, row) {
  if (row.bad || row[60] || row[8]?.toUpperCase() === "SP_HIDDEN" ||
      row[30] || row[31] || row[32] || row[33] || row[38] || row[39] || row[210] || row[220] ||
      // Uniform unit conversion may serialize a +Z normal as 0.9999999999999999.
      Math.abs((row[230] ?? 1)-1) > 4*Number.EPSILON) return;
  const source = row.source;
  const id = source?.length === 4 && source[0]?.[0] === 1071 && source[1]?.[0] === 1070 &&
    source[2]?.[0] === 1000 && [1070,1071].includes(source[3]?.[0]) ? JSON.stringify(source) : "";
  if (kind === "HATCH") {
    const shape = hatch(row);
    return shape && {kind, layer:row.layer, ...shape, id};
  }
  const point = code => [row[code], row[code + 10]].map(rounded);
  let points = [point(10)], props = [];
  if (kind === "LWPOLYLINE") {
    const flags = row[70] ?? 0;
    if (![0, 1, 128, 129].includes(flags) || !Number.isInteger(row[90]) ||
        row[90] < 2 || row.path.length !== 2 * row[90]) return;
    props = [Boolean(flags & 1)];
    points = [];
    for (let i = 0; i < row.path.length; i += 2) points.push(row.path.slice(i, i+2));
  } else if (kind === "SOLID") {
    // DXF stores SOLID vertices in strip order. A triangle repeats the third vertex.
    points = [point(10), point(11), point(13), point(12)];
    if (String(points[2]) === String(points[3])) points.pop();
    props = [true];
  } else if (kind === "LINE") {
    points.push(point(11));
    // Direction alone makes no difference to the endpoints of a segment.
    points.sort((a,b) => a[0] - b[0] || a[1] - b[1]);
  } else if (kind === "CIRCLE") {
    if (!(row[40] > 0)) return;
    props = [rounded(row[40])];
  } else if (row.mtext) {
    if (row.reason || !(rounded(row[40]) > 0) || row[41] || row[50] ||
        !Number.isInteger(row[71]) || row[71] < 1 || row[71] > 9 ||
        (row[72] ?? 1) !== 1) return;
    row.reason = plainMtext(row);
    if (row.reason) return;
    props = [row[1], rounded(row[40]), 0, row[71], 0];
  } else {
    if (row.reason || row[1] === undefined || !(row[40] > 0)) return;
    if (row.legacy && row[1].includes("\\U+")) {
      if (/\\\\|\\U\+(?![0-9a-fA-F]{4})/.test(row[1])) return;
      const decoded = styleString(row[1],true);
      if (!decoded || decoded.includes("\\")) return;
      row[1] = decoded;
    }
    const h = row[72] || 0, v = row[73] || 0;
    if (![0,1,2,3,4,5].includes(h) || ![0,1,2,3].includes(v)) return;
    // Aligned and Fit use both endpoints. Other justified text relies on
    // the second alignment point, not the CAD-recomputed insertion point.
    if (h === 3 || h === 5) points.push(point(11));
    else if (h || v) points = [point(11)];
    props = [row[1], rounded(row[40]), rounded(((row[50] || 0) % 360 + 360) % 360) % 360, h, v];
  }
  if (!points.every(p => p.every(Number.isFinite))) return;
  if (kind === "LWPOLYLINE" || kind === "SOLID") {
    if (new Set(points.map(String)).size < (props[0] ? 3 : 2)) return;
    points = canonical(points, props[0]);
  }
  return {kind, points, props, id};
}

// Open paths may reverse. Closed paths may also start on any vertex. Preserve
// adjacency (sorting all vertices would hide a changed route through the same points).
function canonical(points, closed) {
  const order = (a,b) => a[0] - b[0] || a[1] - b[1];
  let best = points;
  for (const path of [points, [...points].reverse()]) {
    for (let i = 0; i < (closed ? path.length : 1); i++) {
      for (let j = 0; j < path.length; j++) {
        const diff = order(path[(i+j) % path.length], best[j]);
        if (diff < 0) best = path.slice(i).concat(path.slice(0,i));
        if (diff) break;
      }
    }
  }
  return best;
}

// A moved vertex can become the new first point. Try legal alignments and
// report the largest displacement in the best one, limited to 12 display rows.
function pathChange(before, after) {
  const points = before.points, n = points.length, closed = before.props[0];
  if (n !== after.points.length || closed !== after.props[0]) return {};
  let best = Infinity, focus;
  for (const path of [after.points, [...after.points].reverse()]) {
    for (let i = 0; i < (closed ? n : 1); i++) {
      let worst = -1, pair;
      for (let j = 0; j < n; j++) {
        const p = points[j], q = path[(i+j) % n];
        const shift = Math.hypot(p[0] - q[0], p[1] - q[1]);
        if (shift > worst) { worst = shift; pair = [p,q]; }
        if (worst >= best) break;
      }
      if (worst < best) { best = worst; focus = pair; }
    }
  }
  return {moved:rounded(best), focus};
}

function movement(a, b) {
  const dist = (p,q) => Math.hypot(p[0] - q[0], p[1] - q[1]);
  const [p,q] = a.points, [r,s] = b.points;
  if (!q || !s) return dist(p,r);
  const forward = Math.max(dist(p,r), dist(q,s));
  return a.kind === "LINE" ? Math.min(forward, Math.max(dist(p,s), dist(q,r))) : forward;
}

// Font differences are independent of geometry and wording. Count affected
// labels once per category, even if several properties changed together.
function styleChanges(result) {
  const report = result.styles = {labels:0, ref:0, font:0, unknown:0, groups:[]};
  const examples = new Map();
  return (x,y,ambiguous = false) => {
    if (x.kind !== "TEXT" && x.kind !== "MTEXT") return;
    report.labels++;
    if (ambiguous || !x.style || !y.style) {
      report.unknown++;
      return;
    }
    const a = x.font, b = y.font;
    const renamed = x.style.toLowerCase() !== y.style.toLowerCase();
    if (renamed) report.ref++;
    const changed = [];
    if (!a || !b) report.unknown++;
    else {
      // GDAL may omit group 3 when it writes ACAD typeface data. ezdxf adds
      // the default "txt" on save. Neither is proof of a font substitution.
      const missingFile = !a.file !== !b.file;
      const defaultFile = missingFile && (a.file || b.file).toLowerCase() === "txt" && a.face && b.face;
      if ((missingFile && !defaultFile) || !a.face !== !b.face) report.unknown++;
      if (a.file && b.file && a.file !== b.file) changed.push("file");
      if (a.big !== b.big) changed.push("big");
      if (a.face && b.face) {
        if (a.face.toLowerCase() !== b.face.toLowerCase()) changed.push("face");
        if (a.bold !== b.bold) changed.push("bold");
        if (a.italic !== b.italic) changed.push("italic");
      }
    }
    if (changed.length) report.font++;
    if (!renamed && !changed.length) return;
    const key = JSON.stringify([x.style,y.style]);
    if (examples.has(key)) examples.get(key).count++;
    else if (examples.size < 12) {
      const group = {count:1, from:x.style, to:y.style, renamed, changed, a, b};
      examples.set(key, group);
      report.groups.push(group);
    } else report.more = true;
  };
}

// A CAD save can change LINE into an open two-vertex LWPOLYLINE. Compare
// their length distributions and spans without pairing or converting any
// entities. This is evidence about the segments only, not a drawing scale.
const mmPerUnit = {1:25.4, 2:304.8, 4:1, 5:10, 6:1000, 7:1e6};
function spans(rows) {
  const lengths = [];
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const row of rows) {
    if (row.kind !== "LINE" &&
        !(row.kind === "LWPOLYLINE" && row.points.length === 2 && !row.props[0])) continue;
    const [[x,y],[u,v]] = row.points;
    const length = Math.hypot(x-u,y-v);
    if (length < 1e-4) return;
    lengths.push(length);
    x0 = Math.min(x0,x,u); x1 = Math.max(x1,x,u);
    y0 = Math.min(y0,y,v); y1 = Math.max(y1,y,v);
  }
  if (lengths.length < 3) return;
  lengths.sort((a,b) => a-b);
  // Repeated copies of one symbol are weak evidence for a unit change.
  if (lengths[lengths.length-1] < lengths[0]*1.01) return;
  return {lengths, width:x1-x0, height:y1-y0};
}

function scaleHint(left, right) {
  const from = mmPerUnit[left.units], to = mmPerUnit[right.units];
  if (!from || !to) return;
  const a = spans(left.rows);
  if (!a) return;
  const b = spans(right.rows);
  if (!b || a.lengths.length !== b.lengths.length) return;
  const count = a.lengths.length;
  // Only test the unit conversion implied by the headers or a common
  // scale mistake. Allow rounding to six decimals at each endpoint.
  function fits(factor) {
    const close = (x,y) => Math.abs(x*factor-y) <= 0.000002*(factor+1);
    return close(a.width,b.width) && close(a.height,b.height) &&
      a.lengths.every((x,i) => close(x,b.lengths[i]));
  }
  if (from !== to) {
    if (fits(1)) return {kind:"header", count, factor:to/from};
    if (fits(from/to)) return {kind:"converted", count, factor:1};
  } else {
    for (const step of [10, 25.4, 100, 1000]) {
      for (const factor of [step, 1/step]) {
        if (fits(factor)) return {kind:"geometry", count, factor};
      }
    }
  }
}

// Cancel equal records as a multiset, then require a unique candidate in
// both directions. Never turn a stack of overlapping labels into arbitrary pairs.
export function compareContent(left, right) {
  const result = {changes:0, items:[], paired:0, ambiguous:0,
    skipped:[left.skipped, right.skipped], limited:left.limited || right.limited,
    units:left.units, incompatible:!(left.units >= 1 && left.units <= 24) || left.units !== right.units};
  if (!result.limited) {
    const scale = scaleHint(left,right);
    if (scale) result.scale = scale;
  }
  if (right.reading) result.copyReading = right.reading;
  const inline = inlineChanges(result,left.inline,right.inline);
  if (result.incompatible || result.limited) return result;
  result.omitted = [left.omitted, right.omitted];
  const a = new Set(left.rows), b = new Set(right.rows);
  function index(rows, key, duplicates = false) {
    const map = new Map();
    for (const row of rows) {
      const k = key(row);
      if (!k) continue;
      if (!map.has(k)) map.set(k, []);
      const bin = map.get(k);
      if (duplicates || bin.length < 2) bin.push(row);
    }
    return map;
  }
  const exact = r => JSON.stringify([family(r), r.points, r.props]);
  const styles = styleChanges(result);
  const pool = index(b, exact, true);
  const uncertain = new Set();
  function cancel(x,y,ambiguous) {
    a.delete(x);
    b.delete(y);
    result.paired++;
    inline?.(x,y,ambiguous);
    styles(x,y,ambiguous);
  }
  for (const [key, group] of index(a, exact, true)) {
    const matches = pool.get(key);
    if (!matches) continue;
    if (group.length === 1 && matches.length === 1) {
      cancel(group[0],matches[0],false);
      continue;
    }
    // Cancel identical style references first on stacks of otherwise equal
    // labels. File order must not decide which labels appear to change font.
    const byStyle = index(matches, r => r.style?.toLowerCase(), true);
    for (const x of group) {
      const y = byStyle.get(x.style?.toLowerCase())?.pop();
      if (y) cancel(x,y,false);
    }
    const xs = group.filter(r => a.has(r)), ys = matches.filter(r => b.has(r));
    const ambiguous = xs.length > 1 || ys.length > 1;
    // A leftover may still pair by position or source ID below. Its style
    // would depend on which identical label happened to be cancelled first.
    if (ambiguous && xs.length && ys.length) {
      for (const r of xs) uncertain.add(r);
      for (const r of ys) uncertain.add(r);
    }
    for (let i = 0; i < Math.min(xs.length,ys.length); i++) cancel(xs[i],ys[i],ambiguous);
  }
  function pair(key, compatible) {
    const first = index(a, key), second = index(b, key);
    for (const [k, group] of first) {
      const other = second.get(k);
      if (group.length !== 1 || other?.length !== 1) continue;
      const before = group[0], after = other[0];
      if (before.blocked || after.blocked || (compatible && !compatible(before, after))) continue;
      a.delete(before);
      b.delete(after);
      result.paired++;
      const ambiguous = uncertain.has(before) || uncertain.has(after);
      inline?.(before, after, ambiguous);
      styles(before, after, ambiguous);
      result.changes++;
      if (result.items.length < 12) {
        const delta = pathKind(before) ? pathChange(before, after) : {moved:rounded(movement(before, after))};
        result.items.push({before, after, ...delta});
      }
    }
  }
  // Prefer consistent source metadata, then landmarks surviving XDATA removal.
  // An offset is local to a particular export. Do not pair an unrelated
  // drawing by its offset alone. Require a shared geometric or text cue.
  pair(r => r.id && family(r) + r.id, (x,y) => {
    const vertices = new Set(x.points.map(String));
    return y.points.some(p => vertices.has(String(p))) ||
      ((roundKind(x) || x.kind === "TEXT") && x.props[0] === y.props[0]);
  });
  pair(r => r.kind === "TEXT" && r.kind + r.points[0]);
  // Do not infer moves or TEXT↔MTEXT conversion. A competing label at
  // another position can mean two identifiers swapped places.
  const mtext = r => r.kind === "MTEXT" && r.props[0];
  const namesA = index(a, mtext), namesB = index(b, mtext);
  pair(r => r.kind === "MTEXT" && !r.overlap && r.kind + r.points[0],
    (x,y) => x.props[0] === y.props[0] || (!namesA.has(y.props[0]) && !namesB.has(x.props[0])));
  // Without source tags use shared vertices, rejecting contradictory matches.
  // A crowded junction never expands into a product of candidate pairs.
  const anchors = new Map();
  for (const rows of [a,b]) for (const r of rows) if (pathKind(r)) {
    const side = rows === a ? 0 : 1;
    for (const p of r.points) {
      const k = r.kind + p;
      if (!anchors.has(k)) anchors.set(k, [null,null]);
      const slot = anchors.get(k);
      if (slot[side] !== r) slot[side] = slot[side] === null ? r : false;
    }
  }
  pair(r => {
    if (!pathKind(r)) return;
    const keys = new Set();
    let candidate;
    for (const p of r.points) {
      const k = r.kind + p;
      const [left,right] = anchors.get(k);
      if (!left || !right) continue;
      const other = left === r ? right : left;
      if (candidate && candidate !== other) return;
      candidate = other;
      keys.add(k);
    }
    if (keys.size >= 2 || (keys.size === 1 && r.points.length === 2)) return [...keys].sort()[0];
  });
  pair(r => r.kind === "TEXT" && r.props[0]);
  // Without source tags a changed radius at a fixed centre can also look
  // like a move along an axis. Check all three cues on the same unmatched
  // set. Filtering out a conflict must not make a neighbour look unique.
  const cues = [
    r => r.points[0],
    r => r.props[0] + "/" + r.points[0][0],
    r => r.props[0] + "/" + r.points[0][1]
  ].map((cue,i) => {
    const key = r => roundKind(r) && r.kind + "/" + i + "/" + cue(r);
    return {key, first:index(a,key), second:index(b,key)};
  });
  pair(r => {
    if (!roundKind(r)) return;
    let hit;
    for (const {key, first, second} of cues) {
      const k = key(r), left = first.get(k), right = second.get(k);
      if (!left || !right) continue;
      if (hit || left.length !== 1 || right.length !== 1) return;
      hit = k;
    }
    return hit;
  });
  // Index a line by its unchanged endpoint, regardless of drawing direction.
  const ends = new Map();
  for (const rows of [a,b]) for (const r of rows) if (r.kind === "LINE") {
    for (const p of r.points) {
      const k = String(p);
      if (!ends.has(k)) ends.set(k, [0,0]);
      ends.get(k)[rows === a ? 0 : 1]++;
    }
  }
  pair(r => {
    if (r.kind !== "LINE") return;
    const keys = r.points.map(String).filter(k => ends.get(k).every(n => n === 1));
    if (keys.length === 1) return keys[0];
  });
  result.unmatched = [a.size, b.size];
  for (const kind of new Set(Array.from(a, family))) {
    const count = rows => Array.from(rows).filter(row => family(row) === kind).length;
    result.ambiguous += Math.min(count(a), count(b));
  }
  return result;
}

if (typeof WorkerGlobalScope !== "undefined" && self instanceof WorkerGlobalScope) {
  self.onmessage = async ({data:{file, baseline}}) => {
    if (file.size > limit) return self.postMessage({error:"large"});
    try {
      const types = {}, snapshot = {};
      const stats = inspect(await file.arrayBuffer(), types, snapshot);
      self.postMessage(baseline ? {stats, types, delta:compareContent(baseline, snapshot)} :
        {stats, types, snapshot});
    } catch (err) {
      self.postMessage({error:["binary", "large", "invalid"].includes(err.message) ? err.message : "failed"});
    }
  };
}
