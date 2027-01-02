// The Python driver supplies only generated test data and the bundled examples.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {pathToFileURL} from "node:url";
import {isDeepStrictEqual} from "node:util";

const inputs = JSON.parse(readFileSync(0, "utf8"));
const {inspect, compareContent} = await import(pathToFileURL("./inspect.mjs"));
await import(pathToFileURL("./wasm_exec.js"));
const go = new globalThis.Go();
const {instance} = await WebAssembly.instantiate(readFileSync("converter.wasm"), go.importObject);
void go.run(instance);
function convert(raw, sheets, format) {
  return globalThis.splanConvert(Buffer.from(raw, "base64"), "en", false, "auto",
    sheets, format ? "en" : undefined, format);
}
function checked(raw, format) {
  const result = convert(raw, undefined, format);
  assert.ifError(result.error);
  return result;
}
function entities(result) {
  assert.equal(result.ext, "dxf");
  const dxf = Buffer.from(result.data).toString("utf8").replaceAll("\r\n", "\n");
  const match = dxf.match(/\nENTITIES\n([\s\S]*?)\n  0\nENDSEC\n/);
  assert.ok(match?.[1].length, "Missing DXF entities");
  return match[1];
}
const {pairs, styles, metadata, wires, examples, edits} = inputs;
const control = checked(pairs.control);
assert.deepEqual([control.objects, control.texts], [2, 1]);
const report = {};
for (const [key, r] of Object.entries({
  dimension:convert(pairs.dimension), multi:convert(pairs.multisheet),
  firstOnly:convert(pairs.multisheet, [0]), firstList:convert(pairs.multisheet, [0], "listing")
})) report[key] = r.error ?? {sheets:r.sheets, rows:r.rows, warnings:r.warnings};
for (const key of ["direction", "corner", "scale"]) {
  const [a,b] = [0,1].map(n => checked(pairs[key + n]));
  assert.ok(a.previews[0].svg && b.previews[0].svg);
  report[key] = {sameEntities:entities(a) === entities(b), sameSVG:a.previews[0].svg === b.previews[0].svg,
    warnings:[a.warnings, b.warnings]};
}
for (const format of ["csv", "xlsx"]) {
  const pair = [0,1].map(n => checked(pairs["extras" + n], format));
  for (const r of pair) {
    assert.equal(r.ext, format);
    assert.equal(r.rows, 2);
    assert.ok(r.data.length);
  }
  report[format] = {sameBytes:Buffer.from(pair[0].data).equals(Buffer.from(pair[1].data))};
}
report.styles = {};
for (const shape of ["line","polyline"]) {
  const run = name => checked(styles[shape + "-" + name]);
  const solid = run("solid"), dash = run("dash");
  assert.deepEqual([solid.warnings, dash.warnings], [[], []]);
  for (const name of ["longitudinal", "transverse", "both", "gap"]) {
    const result = run(name);
    const same = entities(result) === entities(name === "gap" ? dash : solid);
    if (same) assert.ok(result.warnings.length, name + " simplified without a warning");
    report.styles[shape + "-" + name] = {sameEntities:same, warnings:result.warnings};
  }
}
function inventory(raw, snapshot) {
  const types = {};
  return {stats:inspect(Buffer.from(raw, "base64"), types, snapshot), types};
}
const original = {};
const baseline = inventory(readFileSync("indicator.dxf"), original);
assert.deepEqual([baseline.stats.model, baseline.stats.text, baseline.stats.groups,
  baseline.stats.units], [162, 66, 11, 4]);
report.inventoryChanged = {};
report.content = {};
for (const [name, raw] of Object.entries(edits)) {
  const copy = {};
  report.inventoryChanged[name] = !isDeepStrictEqual(baseline, inventory(raw, copy));
  assert.equal(report.inventoryChanged[name], name === "unit", name);
  const {changes, items, paired, unmatched, skipped, incompatible} = compareContent(original, copy);
  report.content[name] = {changes, paired, unmatched, skipped, incompatible, movement:items[0]?.moved};
  assert.equal(incompatible, name === "unit");
  if (incompatible) continue;
  if (name === "polygon") {
    assert.equal(changes, 0);
    assert.equal(paired, 161);
    assert.deepEqual(skipped, [0,1]);
    assert.deepEqual(unmatched, [1,0]);
    continue;
  }
  assert.equal(changes, ["resave","reversed","arcs"].includes(name) ? 0 : 1, name);
  assert.equal(paired, 162, name);
  assert.deepEqual(skipped, [0,0]);
  assert.deepEqual(unmatched, [0,0]);
  if (name === "junction" || name === "radius") {
    const {before, after, moved} = items[0];
    assert.deepEqual([before.kind, after.kind], ["HATCH", "HATCH"]);
    assert.deepEqual(before.points, [[55,255]]);
    assert.deepEqual(before.props, [0.75]);
    assert.deepEqual(after.points, [[name === "junction" ? 56 : 55, 255]]);
    assert.deepEqual(after.props, [name === "radius" ? 0.5 : 0.75]);
    assert.equal(moved, name === "junction" ? 1 : 0);
    report.content[name].radii = [before.props[0], after.props[0]];
  }
  if (name === "terminal") assert.equal(items[0].moved, 1);
  if (name === "wire") assert.equal(items[0].moved, 0.3);
  if (name === "bend") assert.equal(items[0].moved, 0.4);
  if (name === "tip") assert.equal(items[0].moved, 0.5);
  if (name === "closure") {
    assert.deepEqual(items[0].before.props, [false]);
    assert.deepEqual(items[0].after.props, [true]);
    assert.equal(items[0].moved, undefined);
  }
}
report.sheets = {};
for (const [name, raw] of Object.entries(metadata)) {
  const result = checked(raw);
  report.sheets[name] = result.previews.length;
  assert.equal(result.previews.length, name === "05-multi" ? 3 :
    name === "06-large" || name.startsWith("description-") ? 2 : 1);
}
report.wires = {};
for (const [name, raw] of Object.entries(wires)) {
  const section = entities(checked(raw));
  const lines = ("\n" + section).split(/\n  0\n/).filter(s => s.startsWith("LINE\n"));
  assert.equal(lines.length, 2);
  const endY = line => Number(line.match(/\n 21\n([^\n]+)/)[1]);
  const deltaMM = endY(lines[0]) - endY(lines[1]);
  const dot = section.includes("\nHATCH\n");
  assert.equal(dot, name === "wire-dot");
  assert.ok(Math.abs(deltaMM - (dot ? 10 : Number(name.slice(4)) / 10)) < 1e-6);
  report.wires[name] = {deltaMM:Number(deltaMM.toFixed(3)), dot};
}
report.componentRows = {};
for (const [name, raw] of Object.entries(examples))
  report.componentRows[name] = checked(raw, "listing").rows;
console.log(JSON.stringify(report));
