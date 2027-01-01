// Run after site/build.py with Node 24. All inputs come from the built site.
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { crc32, deflateSync, inflateRawSync } from "node:zlib";

const root = new URL("../build/pages/", import.meta.url);
const read = name => readFileSync(new URL(name, root));
const base = "https://oopssec.github.io/splan2dxf/";
const routes = { en: "", ru: "ru/", de: "de/" };
for (const file of ["parts-card.png", "lab-card.png", "compare-card.png", "viewer-card.png", "social.png"]) {
  const png = read(file);
  assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [1200, 630], file);
}
const sitemap = read("sitemap.xml").toString();
const entries = sitemap.match(/<url>[\s\S]*?<\/url>/g) ?? [];
assert.equal(entries.length, 24);
const kompas = {en:"splan-to-kompas/", ru:"ru/splan-v-kompas/", de:"de/splan-in-kompas/"};
const labs = {en:"splan-lab/", ru:"ru/praktikum-splan/", de:"de/splan-uebung/"};
const parts = {en:"splan-to-excel/", ru:"ru/splan-v-excel/", de:"de/splan-stueckliste/"};
const reviews = {en:"compare-splan/", ru:"ru/sravnit-shemy-splan/", de:"de/splan-vergleichen/"};
const views = {en:"spl8-viewer/",ru:"ru/otkryt-spl8/",de:"de/spl8-oeffnen/"};
const papers = {en:"splan-to-pdf/", ru:"ru/splan-v-pdf/", de:"de/splan-als-pdf/"};
const guides = {en: "splan-to-dxf/", ru: "ru/splan-v-dxf/", de: "de/splan-in-dxf/"};
const engine = createHash("sha256").update(read("worker.js")).update(read("wasm_exec.js"))
  .update(read("converter.wasm")).digest("hex").slice(0, 12);

for (const [lang, path] of Object.entries(routes)) {
  const page = read(path + "index.html").toString();
  const url = base + path;
  const lab = read(labs[lang] + "index.html").toString();
  const lesson = JSON.parse(lab.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1]);
  assert.equal(lesson["@type"], "LearningResource");
  assert.equal(lesson.url, base + labs[lang]);
  assert.equal(lesson.image, base + "lab-card.png");
  assert.ok(page.includes(labs[lang] + '"') && lab.includes('id="lab-report"'));
  const view = read(views[lang] + "index.html").toString();
  assert.equal(lesson.encoding.contentUrl, base + "splan-lab-" + lang + ".zip");
  assert.equal(lesson.encoding.encodingFormat, "application/zip");
  for (const entry of [page, view]) assert.ok(entry.includes(labs[lang] + '#worksheet"'));
  const viewURL = base + views[lang];
  assert.ok(view.includes('rel="canonical" href="' + viewURL + '"'));
  assert.ok(view.includes('data-viewer="auto"'));
  assert.ok(page.includes('href="' + "../".repeat(path ? 1 : 0) + views[lang] + '"'));
  const viewEntry = entries.find(item => item.includes("<loc>" + viewURL + "</loc>"));
  for (const [key, target] of Object.entries({...views, "x-default":views.en})) {
    const alt = 'hreflang="' + key + '" href="' + base + target + '"';
    assert.ok(view.includes(alt) && viewEntry.includes(alt));
  }
  const print = read(papers[lang] + "index.html").toString();
  const printURL = base + papers[lang];
  assert.ok(print.includes('rel="canonical" href="' + printURL + '"'));
  assert.match(print, /<title>[^<]*PDF[^<]*<\/title>/i);
  assert.ok(print.includes('id="pitch"') && print.includes('id="indicator"') && print.includes('id="variants"'));
  assert.ok(print.includes('data-viewer="auto"'));
  const printEntry = entries.find(item => item.includes("<loc>" + printURL + "</loc>"));
  for (const [key, target] of Object.entries({...papers, "x-default":papers.en})) {
    const alt = 'hreflang="' + key + '" href="' + base + target + '"';
    assert.ok(print.includes(alt) && printEntry.includes(alt));
  }
  assert.ok(view.includes(papers[lang] + '"') && page.includes(papers[lang] + '"'));
  const table = read(parts[lang] + "index.html").toString();
  assert.ok(table.includes('rel="canonical" href="' + base + parts[lang] + '"'));
  assert.ok(table.includes('property="og:image" content="' + base + 'parts-card.png"'));
  assert.ok(page.includes('value="' + base + parts[lang] + '#sheets"'));
  assert.ok(table.includes('id="variants"') && table.includes('data-viewer="auto"'));
  assert.ok(page.includes(parts[lang] + '"') && view.includes(parts[lang] + '"'));
  const review = read(reviews[lang] + "index.html").toString();
  assert.ok(review.includes('rel="canonical" href="' + base + reviews[lang] + '"'));
  assert.ok(review.includes('property="og:image" content="' + base + 'compare-card.png"'));
  assert.ok(review.includes('id="compare-demo"') && review.includes('data-viewer="auto"'));
  assert.ok(page.includes(reviews[lang] + '"') && view.includes(reviews[lang] + '"'));
  assert.ok(print.includes('id="search"'));
  const transfer = read(kompas[lang] + "index.html").toString();
  assert.ok(transfer.includes('id="terminal-reading"') && transfer.includes('id="kompas-note"'));
  assert.ok(transfer.includes('href="https://github.com/OopsSec/splan2dxf/issues/36"'));
  assert.ok(transfer.includes('kompas.js?v=' + createHash("sha256").update(read("kompas.js")).digest("hex").slice(0,12)));
  assert.ok(page.includes(kompas[lang] + '#trial"') && view.includes(kompas[lang] + '#steps"'));
  for (const html of [view, page, print, table, review, lab, transfer]) {
    assert.match(html, /id="expand"[^>]*aria-pressed="false"/);
    assert.match(html, /id="view" data-previous="[^"]+"/);
    for (const id of ["file","view","drawing","find-label","sheet","drawing-image","paper","save-cad","save-svg","librecad",
                      "all-sheets","measure","snap","ruler","length","paper-length","frame-check","frame-layer","print-sheet","print-pages","print-range","print-note","print-error",
                      "frame-copy","save-unframed","paper-size","paper-margin","paper-binding","print-scale","save-parts","save-xlsx","pick-sheets","sheet-selector","parts-panel","parts-toggle"]) {
      assert.equal(html.split('id="' + id + '"').length, 2);
    }
    for (const key of ["reading","loading","cancel","cancelled"]) assert.ok(html.includes("&quot;" + key + "&quot;:"));
    for (const script of ["counts.js", "ruler.js", "print.js", "frame-geometry.js", "frame.js", "preview.js", "diff.js", "compare.js", "folder.js"]) {
      assert.ok(html.includes(script + "?v=" + createHash("sha256").update(read(script)).digest("hex").slice(0,12)));
    }
    assert.ok(html.includes('data-engine="' + engine + '"'));
    assert.ok(html.includes("img-src 'self' blob: data:;"));
  }
  assert.ok(page.includes('data-engine="' + engine + '"'));
  assert.ok(page.includes('id="previous" hidden'));
  const guide = read(guides[lang] + "index.html").toString();
  for (const html of [page, view, print, table, review, guide, lab, transfer]) {
    for (const id of ["public-links", "share", "share-open", "share-target", "share-url", "share-status"]) {
      assert.equal(html.split('id="' + id + '"').length, 2);
    }
    assert.ok(html.includes("share.js?v=" + createHash("sha256").update(read("share.js")).digest("hex").slice(0,12)));
  }
  const guideURL = base + guides[lang];
  const guideEntry = entries.find(item => item.includes('<loc>' + guideURL + '</loc>'));
  assert.ok(guideEntry);
  assert.ok(guide.includes('rel="canonical" href="' + guideURL + '"'));
  assert.ok(page.includes(views[lang] + '#a4"'));
  assert.ok(view.includes('id="indicator"'));
  assert.ok(page.includes('href="' + guides[lang].slice(path.length) + '"'));
  for (const id of ["compare-dxf", "second-dxf", "dxf-comparison", "has-masks"]) {
    assert.equal(guide.split('id="' + id + '"').length, 2);
  }
  assert.match(guide, /SPLAN80/);
  assert.match(guide, /QElectroTech/);
  assert.match(guide, /abacom-online\.de\/PDF\/sPlan80_/);
  const article = JSON.parse(guide.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1]);
  assert.equal(article["@type"], "TechArticle");
  assert.equal(article.url, guideURL);
  assert.equal(article.inLanguage, lang);
  for (const [key, target] of Object.entries({...guides, "x-default": guides.en})) {
    const alt = 'hreflang="' + key + '" href="' + base + target + '"';
    assert.ok(guide.includes(alt) && guideEntry.includes(alt));
  }
  const entry = entries.find(item => item.includes(`<loc>${url}</loc>`));
  assert.ok(entry, `Missing sitemap entry for ${url}`);
  for (const tag of [
    `<html lang="${lang}">`, `rel="canonical" href="${url}"`,
    `property="og:url" content="${url}"`, `property="og:image" content="${base}social.png"`,
  ]) assert.ok(page.includes(tag), `Missing ${tag} in ${lang}`);

  for (const label of ["feedback", "failure", "share", "share-status"]) {
    assert.equal(page.split('id="' + label + '"').length, 2);
  }
  const support = page.split('<section id="support">')[1].split('</section>')[0];
  for (const path of ["issues/36", "issues/39", "issues/7", "issues/new?template=compatibility.yml", "discussions/categories/ideas",
    "issues/new?template=bug.yml", "discussions/categories/q-a"]) {
    assert.ok(support.includes('href="https://github.com/OopsSec/splan2dxf/' + path + '"'), lang + " " + path);
  }
  assert.match(page, /<title>[^<]*DXF[^<]*<\/title>/i);
  assert.match(page, /<meta name="description" content="[^"]+">/);
  for (const [key, target] of Object.entries({ ...routes, "x-default": "" })) {
    const link = `rel="alternate" hreflang="${key}" href="${base}${target}"`;
    assert.ok(page.includes(link) && entry.includes(link), `Missing ${key} alternate for ${lang}`);
  }

  const json = page.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)?.[1];
  assert.ok(json, `Missing structured data in ${lang}`);
  const app = JSON.parse(json);
  assert.equal(app["@type"], "SoftwareApplication");
  assert.equal(app.url, url);
  assert.equal(app.inLanguage, lang);
  const digest = createHash("sha256").update(json).digest("base64");
  assert.ok(page.includes(`'sha256-${digest}'`), `Stale JSON-LD policy hash in ${lang}`);
}
console.log("PASS  English, Russian and German pages, metadata and sitemap");

const offline = read("SPlanViewer.html").toString();
assert.ok(offline.includes("connect-src 'none'"));
assert.ok(!/<script\b[^>]*\ssrc=|<link\b[^>]*\bstylesheet/i.test(offline));
for (const source of [
  offline.match(/<script>([\s\S]*?)<\/script>/)?.[1],
  offline.match(/<style id="viewer-style">([\s\S]*?)<\/style>/)?.[1],
]) {
  assert.ok(source);
  const hash = createHash("sha256").update(source).digest("base64");
  assert.ok(offline.includes("'sha256-" + hash + "'"), "Inline asset blocked by CSP");
}
const workerSource = ["wasm_exec.js", "worker.js"].map(name => read(name).toString().replaceAll("\r\n", "\n")).join("\n");
assert.ok(offline.includes('id="embedded-worker">' + workerSource + "</script>"), "Stale offline Go runtime or worker");
for (const name of ["converter.wasm", "demo.spl8", "variants.spl8", "indicator.spl8"]) {
  const id = name === "converter.wasm" ? "wasm" : name;
  const data = offline.split('id="data-' + id + '">')[1].split("</script>")[0];
  assert.ok(Buffer.from(data, "base64").equals(read(name)), "Stale offline asset " + name);
}
for (const lang of Object.keys(routes)) {
  assert.ok(offline.includes('id="ui-' + lang + '"'));
  for (const path of [routes[lang], views[lang]]) {
    const html = read(path + "index.html").toString();
    const link = "../".repeat(path.split("/").length - 1) + "SPlanViewer.html";
    assert.ok(html.includes('download="SPlanViewer.html" href="' + link + '"'));
    assert.ok(html.includes('accept=".spl7,.spl8"') && html.includes('id="encoding"'));
  }
}
console.log("PASS  Offline runtime, examples, integrity and localized download links");

await import(new URL("wasm_exec.js", root));
const go = new globalThis.Go();
const { instance } = await WebAssembly.instantiate(read("converter.wasm"), go.importObject);
void go.run(instance); // main registers a synchronous callback and then waits.
const convert = globalThis.splanConvert;
assert.equal(typeof convert, "function");

const input = read("demo.spl8");
function entities(bytes) {
  // File GUIDs and timestamps outside the ENTITIES section vary on every export.
  const text = Buffer.from(bytes).toString("utf8").replaceAll("\r\n", "\n");
  assert.ok(text.trimEnd().endsWith("\nEOF"), "DXF is incomplete");
  const body = text.match(/\nENTITIES\n([\s\S]*?)\n  0\nENDSEC\n/)?.[1];
  assert.ok(body, "Missing DXF entities");
  return body;
}
const expected = entities(read("demo.dxf"));
function checkResult(result, ext, count) {
  assert.ifError(result.error);
  assert.ok(result.data instanceof Uint8Array);
  assert.equal(result.ext, ext);
  assert.equal(result.sheets, count);
  assert.equal(result.texts, 8 * count);
  assert.equal(result.objects, 26 * count);
  assert.deepEqual(result.warnings, []);
}
const indicator = convert(read("indicator.spl8"), "ru");
assert.ifError(indicator.error);
assert.deepEqual(indicator.warnings, []);
assert.equal(indicator.texts, 66);
assert.equal(indicator.previews.length, 1);
assert.equal(indicator.previews[0].width, 210);
assert.equal(indicator.previews[0].height, 297);
assert.equal(indicator.previews[0].svg, read("indicator.svg").toString());
assert.equal(entities(indicator.data), entities(read("indicator.dxf")));
console.log("PASS  A4 indicator, native DXF and browser SVG match");
const variations = convert(read("variants.spl8"), "en");
checkResult(variations, "zip", 3);
for (const [i, value] of ["330", "470", "680"].entries()) {
  assert.equal(variations.previews[i].name, "R1 · " + value + " Ω");
  assert.ok(variations.previews[i].svg.includes(value + " Ω"));
  const refs = JSON.parse(variations.previews[i].references);
  const labels = [...variations.previews[i].svg.matchAll(/<text [^>]*>(.*?)<\/text>/g)];
  assert.ok(Object.keys(refs).every(pos => Number(pos) > 0));
  assert.deepEqual(Object.values(refs).map(index => labels[index][1]).sort(), ["R1", "S1", "VD1"]);
}
const single = convert(input, "en");
checkResult(single, "dxf", 1);
assert.ok(entities(single.data) === expected, "Unexpected DXF entities in demo");
console.log("PASS  WebAssembly demo matches the reference DXF, 26 entities and 8 labels");

// Skip the SPLAN80 header, two counted UTF-16 strings and one reserved int.
// The sheet field stores the last zero-based index. Duplicate the complete page.
let offset = 17;
for (let i = 0; i < 2; i++) offset += 4 + 2 * input.readInt32LE(offset);
offset += 4;
assert.equal(input.readInt32LE(offset), 0);
const sheet = input.subarray(offset + 4);
const pair = Buffer.concat([input, sheet]);
pair.writeInt32LE(1, offset);
const multi = convert(pair, "ru");
assert.equal(multi.previews.length, 2);
const preview = single.previews[0].svg;
assert.equal(single.previews[0].name, "Тест");
assert.equal(single.previews[0].width,160);
assert.equal(single.previews[0].height,80);
assert.equal(preview.match(/<text /g).length,8);
assert.ok(preview.includes("330 Ω") && preview.includes("Ключ"));
assert.equal(multi.previews[1].svg, preview);
const libre = convert(input, "ru", true);
assert.equal(entities(libre.data).split("lc_opengost-ar").length - 1, 8);
assert.ok(!entities(single.data).includes("lc_opengost-ar"));
assert.equal(libre.previews[0].svg.match(/<text /g).length,8);
console.log("PASS  Vector preview, repeated sheets and optional LibreCAD text style");
checkResult(multi, "zip", 2);

// Go streams entries, so read lengths and CRCs from the central directory.
// Only small, deflated ZIPs without comments are expected in these tests.
function readZip(bytes) {
  const zip = Buffer.from(bytes);
  const end = zip.length - 22;
  assert.equal(zip.readUInt32LE(end), 0x06054b50);
  const entries = new Map();
  let at = zip.readUInt32LE(end + 16);
  for (let i = 0; i < zip.readUInt16LE(end + 10); i++) {
    assert.equal(zip.readUInt32LE(at), 0x02014b50);
    assert.equal(zip.readUInt16LE(at + 10), 8);
    const nameEnd = at + 46 + zip.readUInt16LE(at + 28);
    const name = zip.toString("utf8", at + 46, nameEnd);
    assert.ok(!entries.has(name), `Duplicate ZIP entry ${name}`);
    const local = zip.readUInt32LE(at + 42);
    assert.equal(zip.readUInt32LE(local), 0x04034b50);
    const localNameEnd = local + 30 + zip.readUInt16LE(local + 26);
    assert.equal(zip.toString("utf8", local + 30, localNameEnd), name);
    const start = localNameEnd + zip.readUInt16LE(local + 28);
    const data = inflateRawSync(zip.subarray(start, start + zip.readUInt32LE(at + 20)));
    assert.equal(data.length, zip.readUInt32LE(at + 24));
    assert.equal(crc32(data), zip.readUInt32LE(at + 16));
    entries.set(name, data);
    at = nameEnd + zip.readUInt16LE(at + 30) + zip.readUInt16LE(at + 32);
  }
  assert.equal(at, end);
  return entries;
}

const drawings = readZip(multi.data);
assert.deepEqual([...drawings.keys()], ["Sheet_001.dxf", "Sheet_002.dxf"]);
for (const [name, data] of drawings) {
  // Metadata 1071 records the original byte position of each object.
  const shift = name === "Sheet_002.dxf" ? sheet.length : 0;
  const reference = expected.replace(/(1001\nSPLAN8\n1071\n)(\d+)/g,
    (_, prefix, pos) => prefix + (Number(pos) + shift));
  assert.ok(entities(data) === reference, `Unexpected DXF entities in ${name}`);
}
console.log("PASS  Two-sheet ZIP contains two valid DXF copies");

// Replace the demo geometry with synthetic 1x1 RGB images. Even a single
// sheet needs a ZIP, with one asset per distinct BMP, sorted as on desktop.
function pixel(blue) {
  const bmp = Buffer.alloc(58);
  bmp.write("BM");
  bmp.writeUInt32LE(bmp.length, 2);
  bmp.writeUInt32LE(54, 10);
  bmp.writeUInt32LE(40, 14);
  bmp.writeInt32LE(1, 18);
  bmp.writeInt32LE(1, 22);
  bmp.writeUInt16LE(1, 26);
  bmp.writeUInt16LE(24, 28);
  bmp[54] = blue;
  return bmp;
}

function image(bmp, size = bmp.length) {
  const header = Buffer.alloc(56);
  header[0] = 9;
  [0, 0, 100, 0, 100, 100, 0, 100].forEach((v, i) => header.writeFloatLE(v, 24 + 4 * i));
  const length = Buffer.alloc(4);
  length.writeUInt32LE(size);
  return Buffer.concat([header, deflateSync(Buffer.concat([length, bmp])), Buffer.alloc(4)]);
}

function withRecords(records) {
  const header = Buffer.from(sheet.subarray(0, 4 + 2 * sheet.readInt32LE(0) + 28));
  header.writeInt32LE(records.length - 1, header.length - 4);
  return Buffer.concat([input.subarray(0, offset + 4), header, ...records, sheet.subarray(-102)]);
}

// Exercise UTF-8 and UTF-16 limits in the actual exporter and SVG preview.
// The labels below contain no XML delimiters. Keep the original code points.
{
  const tails = [
    "Ω", "µ", "μ", "ϕ", "φ", "⚡", "⏚", "⌀", "Ø", "⏻",
    "Ω⁻¹", "Т₂", "🔧", "Ž", "한", "하", "नमस्ते", "क्ष", "त्र", "मराठी",
    "क्\u200dष", "বাংলা", "गा", "👩🏽\u200d🔧", "👩🏽", "👨\u200d👩\u200d👧\u200d👦", "🇷🇺", "🇨🇳", "🇨🇳🇯🇵", "क्\u200cष",
    "أُ", "℃", "é", "ў", "e⃗", "U̅", "A\u200b", "a\u200d", "a\u200c", "⚠️",
    "a\u034f", "\\U+03A9", "%%D", "^2", "\u200b\ufeff", "R₁₂", "H₂O", "\u0600ا", "تَ", "🔆",
    "👨\u200d🦰", "☹️", "👩\u200d💻", "КС1", "Л1", "3×2,5 мм²", "△/Y", "GND", "∑", "≠",
    "№", "±", "10⁻⁶", "─┬─", "R4–R7", "µΩ", "ВОЗДУХ", "⎓", "✓", "~",
    "△", "↔", "泵", "停止", "警告", "見積", "操作盤", "배선", "☼", "الجهد",
    "מתח", "Á", "ℓ", "ℜ", "Ω Δt → ≤",
  ];
  const labels = [];
  for (const [prefix, first, last] of [["x",120,126], ["漢",80,84]]) {
    for (const tail of tails) {
      for (let n = first; n <= last; n++) labels.push(prefix.repeat(n) + tail + "Z");
    }
  }
  for (const n of [123,124,125,126,248,249,250,251,254,255,256]) labels.push("Ж".repeat(n) + "Ω");
  function caption(s) {
    const header = Buffer.alloc(60);
    header[0] = 3;
    [0, 0, 1400, 0, 1400, 50, 0, 50].forEach((v,i) => header.writeFloatLE(v, 24+4*i));
    header.writeInt32LE(s.length, 56);
    // Empty font (5), attributes (14), empty hyperlink (4), reserved tail (38).
    return Buffer.concat([header, Buffer.from(s, "utf16le"), Buffer.alloc(5+14+4+38)]);
  }
  const symbols = withRecords(["U₂ = 24 В", "PE ⏚", "24 V ⎓"].map(caption));
  assert.deepEqual(convert(symbols, "en").warnings, []);
  for (const lang of ["en", "ru"]) {
    const check = convert(symbols, lang, true);
    assert.equal(check.warnings.length, 1);
    assert.match(check.warnings[0], /lc_opengost-ar.*\(2\)$/);
    assert.ok(check.previews[0].svg.includes(">PE ⏚</text>"));
  }
  const result = convert(withRecords(labels.map(caption)), "en");
  assert.ifError(result.error);
  const pieces = [];
  for (const part of entities(result.data).split("  0\nTEXT\n").slice(1)) {
    const value = part.match(/\n  1\n([^\n]*)\n/)[1];
    assert.ok(value.length && value.length * 2 <= 250 && Buffer.byteLength(value) <= 250);
    pieces.push(value.replaceAll("^ ", "^").replaceAll("%%%%%%", "%%"));
  }
  const preview = [...result.previews[0].svg.matchAll(/<text [^>]*>(.*?)<\/text>/g)];
  assert.deepEqual(preview.map(m => m[1]), pieces);
  const segments = new Intl.Segmenter("en", {granularity:"grapheme"});
  let index = 0, broken = 0;
  for (const label of labels) {
    const positions = new Set([...segments.segment(label)].map(s => s.index));
    let joined = "";
    while (joined.length < label.length) {
      if (!positions.has(joined.length)) broken++;
      assert.ok(index < pieces.length);
      joined += pieces[index++];
    }
    assert.equal(joined, label);
  }
  assert.equal(index, pieces.length);
  assert.equal(broken, 0, "Grapheme breaks in DXF and SVG");
  console.log("PASS  Unicode boundaries", labels.length, "labels", pieces.length, "spans");
}

const assets = new Map();
for (const blue of [0, 1, 2, 3, 4]) {
  const bmp = pixel(blue);
  const hash = createHash("sha256").update(bmp).digest("hex").slice(0, 20);
  assets.set(`SP_${hash}.bmp`, bmp);
}
const records = [...assets.values()].map(bmp => image(bmp));
const raster = convert(withRecords([...records, records[0]]), "en");
assert.ifError(raster.error);
assert.equal(raster.ext, "zip");
assert.equal(raster.sheets, 1);
assert.equal(raster.objects, records.length + 1);
assert.equal(raster.previews[0].skipped,0);
assert.equal(raster.previews[0].images,6);
assert.equal(raster.previews[0].svg.match(/data:image\/bmp;base64,/g).length,6);
const files = readZip(raster.data);
const names = [...assets.keys()].sort();
assert.deepEqual([...files.keys()], ["Sheet_001.dxf", ...names]);
for (const name of names) assert.deepEqual(files.get(name), assets.get(name));
const rasterDXF = files.get("Sheet_001.dxf").toString().replaceAll("\r\n", "\n");
const refs = rasterDXF.matchAll(/\n  1\n(SP_[a-f0-9]{20}\.bmp)\n/g);
assert.deepEqual(Array.from(refs, match => match[1]).sort(), names);
assert.equal(entities(rasterDXF).split("\nIMAGE\n").length - 1, raster.objects);
console.log("PASS  Single raster sheet with sorted, deduplicated BMP assets");

// Selected DXF, PDF, XLSX and CSV use the same page order. A file with an
// unselected bitmap must not silently include it in the exported archive.
const subset = (data, indices, csv) => convert(data, "en", false, "auto", indices, csv);
const openList = (data, lang = "en") => convert(data, "en", false, "auto", undefined, lang, "listing");
const chosen = subset(read("variants.spl8"), [2,0]);
checkResult(chosen, "zip", 2);
const chosenZip = readZip(chosen.data);
assert.deepEqual([...chosenZip.keys()], ["Sheet_003.dxf", "Sheet_001.dxf"]);
const fullZip = readZip(variations.data);
for (const [name, contents] of chosenZip) {
  assert.equal(entities(contents), entities(fullZip.get(name)));
}
const chosenOne = subset(read("variants.spl8"), [1]);
checkResult(chosenOne, "dxf", 1);
assert.equal(entities(chosenOne.data), entities(fullZip.get("Sheet_002.dxf")));
const combine = (...pages) => {
  const bytes = Buffer.concat([input.subarray(0, offset+4), ...pages.map(p => p.subarray(offset+4))]);
  bytes.writeInt32LE(pages.length - 1, offset);
  return bytes;
};
const mixed = combine(input, withRecords([records[0]]), withRecords([records[1]]));
checkResult(subset(mixed, [0]), "dxf", 1);
const pickedBMP = readZip(subset(mixed, [1]).data);
assert.deepEqual([...pickedBMP.keys()], ["Sheet_002.dxf", [...assets.keys()][0]]);
assert.deepEqual([...pickedBMP.values()][1], pixel(0));
for (const invalid of [[], [-1], [0, 0], [3], [2.5], [NaN], ["0"], [2**32], null, "1"]) {
  assert.deepEqual(Object.keys(subset(mixed, invalid)), ["error"]);
}
for (const lang of ["en", "ru", "de"]) {
  const first = openList(read("variants.spl8"), lang);
  const all = convert(read("variants.spl8"), "en", false, "auto", [0,1,2], lang, "listing");
  const {sheetInfo, encoding, ...list} = first;
  assert.equal(encoding, variations.encoding);
  assert.deepEqual(sheetInfo, variations.previews.map(({name, width, height}) => ({name, width, height})));
  assert.deepEqual(list, all);
  assert.equal(list.rows, 9);
  assert.equal(list.ext, "xlsx");
  assert.ok(!("previews" in first) && !("objects" in first));
  const workbook = convert(read("variants.spl8"), "en", false, "auto", [2,0], lang, "xlsx");
  assert.equal(workbook.ext, "xlsx");
  assert.equal(workbook.rows, 6);
  const parts = readZip(workbook.data);
  const listing = convert(read("variants.spl8"), "en", false, "auto", [2,0], lang, "listing");
  assert.deepEqual(listing.data, workbook.data);
  const counts = JSON.parse(listing.counts);
  const targets = JSON.parse(listing.targets);
  assert.equal(targets.length, counts.length);
  counts.forEach(([number, , , , ref], i) => {
    const sheet = variations.previews[Number(number)-1];
    const pos = targets[i].positions;
    assert.equal(pos.length, 1);
    const node = JSON.parse(sheet.references)[pos[0]];
    assert.equal([...sheet.svg.matchAll(/<text [^>]*>(.*?)<\/text>/g)][node][1], ref);
  });
  assert.deepEqual(counts.map(row => row[0]), ["3", "3", "3", "1", "1", "1"]);
  assert.ok(counts.every(row => row[3] === "1" && !row[5]));
  assert.match(parts.get("xl/worksheets/sheet2.xml").toString(), /680 Ω[\s\S]*330 Ω/);
  const xml = parts.get("xl/worksheets/sheet1.xml").toString();
  assert.ok(xml.includes({en:"Reference", ru:"Обозначение", de:"Kennzeichen"}[lang]));
  assert.match(xml, /680 Ω[\s\S]*330 Ω/);
  assert.doesNotMatch(xml, /470 Ω|<f[ >]/);
  const csv = subset(read("variants.spl8"), [2,0], lang);
  assert.equal(csv.ext, "csv");
  assert.equal(csv.rows, 6);
  const text = Buffer.from(csv.data).toString("utf8");
  assert.ok(text.startsWith("\ufeff"));
  const rows = text.trimEnd().split("\r\n").slice(1).map(row => row.split(lang === "en" ? "," : ";"));
  assert.deepEqual(rows.map(c => c[0]), ["3", "3", "3", "1", "1", "1"]);
  assert.deepEqual(rows.filter(c => c[2] === "R1").map(c => c[3]), ["680 Ω", "330 Ω"]);
  assert.ok(!text.includes("470 Ω"));
}
assert.equal(subset(input, [0], "en").rows, 0);
console.log("PASS  Ordered DXF, selected BMP assets, component CSV and XLSX in three languages, invalid selections");

// A sheet without components can still be opened in the drawing view.
const empty = openList(input);
assert.equal(empty.rows, 0);
assert.equal(empty.data.length, 0);
assert.deepEqual(empty.sheetInfo, [{name:"Тест", width:160, height:80}]);

// Collapse the first reference frame after its 23-byte field header.
// Reading components must not depend on a successful DXF render.
const collapsed = read("variants.spl8");
const frame = Number(Object.keys(JSON.parse(variations.previews[0].references))[0]) + 23;
collapsed.fill(0, frame, frame + 32);
assert.match(convert(collapsed, "en").error, /empty text frame/);
assert.deepEqual(openList(collapsed), openList(read("variants.spl8")));

// A sheet name too long for an Excel cell must still allow selecting
// the other sheets, with the same shortened tab name as the viewer.
const variants = read("variants.spl8");
const title = Buffer.from(variations.previews[0].name, "utf16le");
const at = variants.indexOf(title);
assert.ok(at >= 4);
const longName = Buffer.concat([variants.subarray(0, at), Buffer.alloc(32768 * 2, "A", "utf16le"),
  variants.subarray(at + title.length)]);
longName.writeUInt32LE(32768, at - 4);
const limited = openList(longName);
assert.ok(limited.cellLimit && !limited.data);
assert.equal(limited.sheetInfo[0].name, "A".repeat(80) + "…");
assert.equal(limited.sheets, 3);
assert.equal(convert(longName, "en", false, "auto", [2,1], "ru", "listing").rows, 6);
console.log("PASS  Initial parts list without DXF, empty sheet, failed rendering and Excel cell limit");

function rejected(data, lang, pattern) {
  const result = convert(data, lang);
  assert.deepEqual(Object.keys(result), ["error"]);
  assert.match(result.error, pattern);
  assert.deepEqual(convert(data, lang, false, "auto", undefined, lang, "listing"), result);
}
rejected(Buffer.from("not a drawing"), "ru", /[а-я].*SPLAN80/i);
rejected(pair.subarray(0, -1), "en", /Sheet 2/i);
rejected(withRecords([image(pixel(0), 33 << 20)]), "en", /32 MiB/);
rejected(new Uint8Array((16 << 20) + 1), "en", /16 MiB/);
pair.writeInt32LE(100, offset);
rejected(pair, "en", /101.*100/);
console.log("PASS  Invalid input, damaged second sheet, size and sheet limits");

// Exercise the exact preview format from the published WASM. One replacement
// produces two records, preserving both versions even at identical coordinates.
globalThis.window = {};
await import(new URL("diff.js", root));
const {diff, bounds, overlay} = window.splanDiff;
const [oldPage, newPage] = variations.previews;
const change = diff(oldPage,newPage);
assert.equal(change.removed.length,1);
assert.equal(change.added.length,1);
assert.match(change.removed[0],/>330 Ω<\/text>/);
assert.match(change.added[0],/>470 Ω<\/text>/);
assert.ok(bounds(change.removed[0]).every(Number.isFinite));
assert.equal(change.order,false);
assert.equal(change.size,false);
assert.ok(overlay(change).includes("470 Ω"));
assert.deepEqual(diff(oldPage,oldPage).added,[]);
assert.equal(diff(null,newPage).added.length,change.common.length+1);
assert.equal(diff(oldPage,null).removed.length,change.common.length+1);
assert.deepEqual(diff(newPage,oldPage).added,change.removed);
const [wire1,wire2] = oldPage.svg.match(/<path [^>]+\/>/g);
const changed = svg => diff(oldPage,{...oldPage,svg});
assert.deepEqual(changed(oldPage.svg.replace(wire1,wire1+wire1)).added,[wire1]);
const reordered = changed(oldPage.svg.replace(wire1+wire2,wire2+wire1));
assert.ok(reordered.order && !reordered.added.length && !reordered.removed.length);
assert.throws(()=>changed(""));
assert.throws(()=>changed(oldPage.svg.replace(wire1,"<unknown/>")));
assert.equal(diff(oldPage,{...oldPage,width:99}).size,true);
assert.equal(diff(raster.previews[0],raster.previews[0]).raster,true);
assert.equal(diff(raster.previews[0],raster.previews[0]).added.length,0);
console.log("PASS  Sheet comparison, duplicate objects, stacking, image and missing sheet checks");

// The inspector reads the exported DXF itself, not the converter's counters.
await import("../verification/frame_geometry.mjs");
const {inspect, compareContent} = await import(new URL("inspect.mjs", root));
assert.deepEqual(inspect(indicator.data), {
  model:162, text:66, hatches:4, masks:0, solids:6, groups:11, inserts:0, images:0, units:4
});
// Omit only the tagged frame. Keep the original download and structural groups.
const withoutFrame = (data, selected) => convert(data, "ru", false, "auto", selected, "ru", "unframed");
assert.deepEqual([indicator.previews[0].frame, indicator.previews[0].unframed], [99, 63]);
assert.deepEqual([single.previews[0].frame, single.previews[0].unframed], [0, 26]);
const unframed = withoutFrame(read("indicator.spl8"), [0]);
assert.ifError(unframed.error);
assert.equal(unframed.unframed, true);
assert.equal(unframed.ext, "dxf");
assert.deepEqual(inspect(unframed.data), {
  model:63, text:16, hatches:4, masks:0, solids:6, groups:11, inserts:0, images:0, units:4
});
const cleanModel = entities(unframed.data);
assert.doesNotMatch(cleanModel, /SP_FRAME|Светодиод жёлтый|УЧ\.001/);
assert.match(cleanModel, /XT1/);
assert.match(cleanModel, /XT2/);
assert.match(entities(indicator.data), /Светодиод жёлтый/);
assert.ok(withoutFrame(input, undefined).error);
const frameImage = Buffer.from(records[0]);
frameImage[23] = 1;
const emptyCopy = withRecords([frameImage]);
assert.ok(withoutFrame(emptyCopy, [0]).error);
assert.ok(withoutFrame(combine(input, emptyCopy), [0,1]).error);
const partial = withRecords([frameImage, records[1]]);
const cleanZip = readZip(withoutFrame(combine(input, partial), [1,0]).data);
assert.deepEqual([...cleanZip.keys()], ["Sheet_002.dxf", "Sheet_001.dxf", [...assets.keys()][1]]);
assert.equal(inspect(cleanZip.get("Sheet_002.dxf")).images, 1);
assert.equal(entities(cleanZip.get("Sheet_001.dxf")), expected);
console.log("PASS  SP_FRAME copy, group counts, empty selections and omitted image assets");
const known = {model:26, text:8, hatches:2, masks:0, solids:2, groups:3, inserts:0, images:0, units:4};
for (const data of [single.data, read("demo.dxf"), ...drawings.values()]) {
  assert.deepEqual(inspect(data), known);
}
assert.equal(inspect(files.get("Sheet_001.dxf")).images, raster.objects);
const mini = "0\nSECTION\n2\nENTITIES\n";
const tail = "0\nENDSEC\n0\nEOF";
const inputDXF = body => Buffer.from(mini + body + tail);
const unknown = {model:0, text:0, hatches:0, masks:0, solids:0, groups:0, inserts:0, images:0, units:null};
assert.deepEqual(inspect(inputDXF("")), unknown);
const types = {};
inspect(inputDXF("0\nARC\n0\nARC\n0\nLINE\n67\n1\n0\nMTEXT\n0\nTEXT\n0\nPRIVATE_CUSTOM\n"), types);
assert.deepEqual(types, {ARC:2, MTEXT:1, TEXT:1});
for (const flag of ["-1", "2", "1.5", ""]) {
  assert.throws(() => inspect(inputDXF("0\nARC\n67\n" + flag + "\n")), /invalid/);
}
assert.deepEqual(inspect(inputDXF("0\nWIPEOUT\n0\nSOLID\n")), {...unknown, model:2, masks:1, solids:1});
assert.deepEqual(inspect(inputDXF("0\nTEXT\n1\nHATCH\n0\nMTEXT\n1\n\n0\nTEXT\n67\n1\n")), {...unknown, model:2, text:2});
assert.deepEqual(inspect(inputDXF("0\nPOLYLINE\n0\nVERTEX\n0\nSEQEND\n0\nINSERT\n0\nATTRIB\n0\nSEQEND\n")), {...unknown, model:2, inserts:1});
const wrapped = "0\nSECTION\n2\nBLOCKS\n0\nBLOCK\n0\nTEXT\n0\nENDBLK\n0\nENDSEC\n" + mini + tail;
assert.deepEqual(inspect(Buffer.from("\ufeff" + wrapped)), unknown);
for (const bad of ["", "0\nEOF", mini, mini + tail.slice(0,-1), mini + tail + "\n0\nTEXT",
                  mini + mini + tail, mini + "no\nTEXT\n" + tail, mini + "0\nTEXT\n1\n" + tail]) {
  assert.throws(() => inspect(Buffer.from(bad)), /invalid/);
}
assert.throws(() => inspect(Buffer.from("AutoCAD Binary DXF\r\n\x1a\x00")), /binary/);
assert.throws(() => inspect({byteLength:32*1024*1024 + 1}), /large/);
for (const [lang, route] of Object.entries(guides)) {
  const guide = read(route + "index.html").toString();
  assert.ok(guide.includes('id="inspect"'));
  for (const name of ["inspect.mjs","check.js","check.css"]) {
    assert.ok(guide.includes(name+"?v="+createHash("sha256").update(read(name)).digest("hex").slice(0,12)));
  }
  for (const page of [routes[lang], views[lang]]) assert.ok(read(page+"index.html").toString().includes("#inspect"));
}
console.log("PASS  DXF inventory, real WASM exports, spaces, blocks, units, damaged files and page links");

// A CAD editor may strip XDATA, renumber handles or reverse an unchanged line.
{
  const snap = (body, unit = 4) => {
    const data = Buffer.from("0\nSECTION\n2\nHEADER\n9\n$INSUNITS\n70\n" + unit +
      "\n0\nENDSEC\n" + mini + body + tail);
    const result = {};
    inspect(data, {}, result);
    return result;
  };
  const line = (x,y) => "0\nLINE\n10\n" + x + "\n20\n0\n11\n" + y + "\n21\n0\n";
  const circle = (y,x=36) => "0\nCIRCLE\n10\n" + x + "\n20\n" + y + "\n40\n1.5\n";
  const label = (s,x,h=0,end=10) => "0\nTEXT\n1\n" + s + "\n10\n" + x +
    "\n20\n4\n40\n2.5\n72\n" + h + "\n11\n" + end + "\n21\n4\n";
  const diff = (a,b) => compareContent(snap(a), snap(b));
  const l = line(0,10), text = label(" R1 ",1), c = circle(100);
  assert.equal(diff(l, line(10,0)).changes, 0);
  assert.equal(diff(l, line(9.7,0)).items[0].moved, 0.3);
  assert.equal(diff(c, circle(101)).items[0].moved, 1);
  const terminals = circle(0,0) + circle(10,10);
  for (const moved of [circle(1,0) + circle(11,10), circle(0,1) + circle(10,11)]) {
    assert.deepEqual(diff(terminals, moved).items.map(x => x.moved), [1,1]);
  }
  assert.deepEqual(diff(circle(0,0), circle(10,10)).unmatched, [1,1]);
  // Conflicting fixed X and Y candidates must not be resolved by array order.
  assert.deepEqual(diff(terminals, circle(0,10) + circle(10,0)).unmatched, [2,2]);
  assert.equal(diff(text, label("R1",1)).changes, 1);
  assert.equal(diff(label("R1",1,1), label("R1",2,1)).changes, 0);
  assert.equal(diff(label("R1",1,5), label("R1",1,5,11)).items[0].moved, 1);
  assert.deepEqual(diff(text + text, text).unmatched, [1,0]);
  assert.equal(diff(text + label("K9",1), label("K7",1) + label("K8",1)).ambiguous, 2);
  assert.deepEqual(diff(l, c).unmatched, [1,1]);
  const hidden = text + "60\n1\n" + l + "8\nSP_HIDDEN\n" + c + "30\n5\n" +
    l + "210\n1\n" + text + "67\n1\n" + c + "40\n7\n" + "0\nMTEXT\n";
  assert.equal(snap(hidden).skipped, 6);
  assert.equal(snap(hidden).rows.length, 0);
  for (const u of [0,1]) assert.ok(compareContent(snap(l), snap(l,u)).incompatible);
  const big = snap(l.repeat(20001));
  assert.equal(big.rows.length, 0);
  assert.ok(compareContent(big, snap(l)).limited);
  const many = diff(Array.from({length:20}, (_,i) => label("A",i)).join(""),
    Array.from({length:20}, (_,i) => label("B",i)).join(""));
  assert.deepEqual([many.changes, many.items.length], [20,12]);
  console.log("PASS  DXF content, no XDATA, whitespace, Fit, duplicates, hidden and 3D records, bounds");

  const poly = (points, flags = 0) => "0\nLWPOLYLINE\n90\n" + points.length + "\n70\n" + flags +
    "\n" + points.map(([x,y]) => "10\n" + x + "\n20\n" + y + "\n").join("");
  const solid = ([a,b,c,d]) => "0\nSOLID\n" + [a,b,d || c,c].map(([x,y],i) =>
    (10+i) + "\n" + x + "\n" + (20+i) + "\n" + y + "\n").join("");
  const square = [[0,0],[4,0],[4,4],[0,4]];
  const [v0,v1,v2,v3] = square;
  const path = poly(square), loop = poly(square,1), face = solid(square);
  const shifted = [[-0.4,0],v1,v2,v3];
  assert.equal(diff(path, poly([...square].reverse())).changes, 0);
  assert.equal(diff(path, poly([v0,[4,0.4],v2,v3])).items[0].moved, 0.4);
  assert.equal(diff(loop, poly([v2,v1,v0,v3],129)).changes, 0);
  assert.equal(diff(loop, poly([v3,v2,v1,shifted[0]],1)).items[0].moved, 0.4);
  assert.equal(diff(loop, poly([v0,v2,v1,v3],1)).changes, 1);
  assert.equal(diff(path, loop).changes, 1);
  assert.equal(diff(path, loop).items[0].moved, undefined);
  assert.equal(diff(path, poly([v0,v1,v3])).items[0].moved, undefined);
  assert.equal(diff(face, solid([v2,v1,v0,v3])).changes, 0);
  assert.equal(diff(face, solid(shifted)).items[0].moved, 0.4);
  const triangle = solid([v0,v1,v2]);
  assert.equal(snap(triangle).rows[0].points.length, 3);
  assert.equal(diff(triangle, solid([v1,v2,[0.5,0]])).items[0].moved, 0.5);
  assert.deepEqual(diff(path + path, poly(shifted)).unmatched, [2,1]);
  assert.deepEqual(diff(face, loop).unmatched, [1,1]);
  for (const tag of [38,39,40,41,42,43,210,220]) assert.equal(snap(path + tag + "\n1\n").skipped, 1);
  assert.equal(diff(path, path + "40\n0\n41\n0\n42\n0\n").changes, 0);
  for (const bad of [path.replace("90\n4", "90\n5"), poly(square, 8), path + "10\n1\n",
      path.replace("10\n0", "20\n0"), face + "32\n1\n", face + "33\n1\n",
      face.replace("13\n4\n", ""), poly(Array(33).fill(square).flat())]) {
    assert.equal(snap(bad).skipped, 1);
  }
  const tooManyPoints = snap(poly(Array(32).fill(square).flat()).repeat(782));
  assert.ok(tooManyPoints.limited);
  assert.equal(tooManyPoints.rows.length, 0);
  console.log("PASS  Straight polylines, SOLID corners, alternate starts, closure, widths, bulges and vertex limits");
}
