(() => {
  "use strict";
  const local = window.splanDXFOffline;
  const byId = id => document.getElementById(id);
  const box = byId("inspect"), input = byId("dxf-input"), status = byId("dxf-status");
  const results = byId("dxf-results"), labels = JSON.parse(box.dataset.labels);
  const units = {1:"in", 2:"ft", 4:"mm", 5:"cm", 6:"m", 7:"km"};
  const unitNote = byId("check-unit"), unitTip = unitNote.textContent;
  const choose = byId("choose-dxf"), secondary = byId("second-dxf");
  const compareButton = byId("compare-dxf"), details = byId("dxf-types");
  const comparison = byId("dxf-comparison"), prompt = choose.textContent;
  const samples = byId("dxf-samples"), reference = byId("dxf-reference");
  let generation = 0, worker, timer, original, queuedCopy, coverage;

  function showReference(sample, stats) {
    for (const button of samples.children) button.setAttribute("aria-pressed", String(button === sample));
    reference.hidden = !sample;
    reference.replaceChildren();
    delete reference.dataset.sample;
    delete reference.dataset.match;
    if (!sample) return;
    // The inventory counts entities. It cannot measure a drawing or check its scale.
    const data = sample.dataset;
    const countsMatch = ["model", "text", "groups"].every(key => stats[key] === Number(data[key]));
    const match = countsMatch && stats.units === 4; // Both examples declare millimetres in $INSUNITS.
    reference.dataset.sample = data.sample;
    reference.dataset.match = String(match);
    const verdict = document.createElement("strong"), manual = document.createElement("div");
    verdict.textContent = match ? samples.dataset.ok :
      countsMatch ? samples.dataset.unitMismatch : samples.dataset.mismatch;
    manual.textContent = data.manual;
    reference.append(verdict, " ", data.expected, manual);
    const download = document.createElement("a");
    download.href = box.dataset[data.sample];
    download.download = data.sample + ".dxf";
    download.textContent = download.download + " ↓";
    reference.append(download);
  }

  // Encoding is independent of drawing units and label layout. Keep this
  // visible for a single file and for comparisons without a usable scale.
  function showReading(first, second, compare) {
    const panel = byId("dxf-reading"), words = labels.content;
    panel.replaceChildren();
    panel.hidden = !first && !second;
    if (panel.hidden) return;
    const sides = compare ? [first,second] : [first];
    const warn = sides.some(r => r && (r.invalid || r.unknown || r.ambiguous));
    panel.classList.toggle("warning",warn);
    function add(tag,text,parent = panel) {
      const node = document.createElement(tag);
      node.textContent = text;
      parent.append(node);
      return node;
    }
    add("strong",warn ? words.readTitle : words.readOk);
    for (const [index,report] of sides.entries()) {
      if (!report) continue;
      const parts = [];
      if (compare) parts.push(index ? words.readCopy : words.readSource);
      if (report.page && !report.invalid) parts.push("Windows‑" + report.page);
      for (const [key,title] of [["declared",words.readDeclared],["ambiguous",words.readAmbiguous],
                               ["unknown",words.readUnknown],["invalid",words.readInvalid]]) {
        if (report[key]) parts.push(title + "\u00a0" + report[key]);
      }
      const line = add("div",parts.join(" · "));
      if (report.declaredSample) add("bdi",report.declaredSample,add("div","",line));
      if (report.sample) {
        const sample = add("div",words.readExample + "  ",line);
        add("bdi",report.sample,sample);
      }
    }
    if (warn) add("small",words.readHelp);
    for (const key of ["declared","ambiguous","unknown","invalid"]) {
      const counts = sides.map(r => r?.[key] || 0);
      if (counts.some(Boolean)) coverage.push("encoding." + key + "=" + counts.join("/"));
    }
  }

  const content = byId("dxf-content");
  function showContent(delta, stats) {
    coverage = [];
    content.replaceChildren();
    content.hidden = !delta;
    delete content.dataset.changes;
    delete content.dataset.ambiguous;
    if (!delta) return;
    const words = labels.content;
    function add(tag, text, parent = content) {
      const node = document.createElement(tag);
      node.textContent = text;
      parent.append(node);
      return node;
    }
    content.dataset.changes = String(delta.changes);
    content.dataset.ambiguous = String(delta.ambiguous);
    const lang = document.documentElement.lang || "en";
    const number = new Intl.NumberFormat(lang, {maximumFractionDigits:6, useGrouping:false});
    const unit = delta.units === 4 ? words.mm : units[delta.units] || "#" + delta.units;
    const length = n => number.format(n) + "\u00a0" + unit;
    const coord = p => "(" + p.map(number.format).join(" / ") + ")";
    const arrow = (x,y) => x + " → " + y;
    if (delta.scale) {
      const {kind,count,factor} = delta.scale;
      const group = add("div","");
      group.className = "dxf-scale";
      group.dataset.scale = kind;
      const converted = kind === "converted";
      const title = converted ? words.converted : kind === "header" ? words.insertion : words.scaling;
      const symbol = n => n === 4 ? words.mm : n === 1 ? words.inches : units[n];
      add("strong",title,group);
      const pair = delta.units === stats.units ? symbol(delta.units) : arrow(symbol(delta.units),symbol(stats.units));
      add("div",pair + " · " + words.segments + "\u00a0" + count,group);
      add("div",words[kind+"Lengths"],group);
      if (!converted) {
        const ratio = (factor < 1 ? "÷\u00a0" : "×\u00a0") + number.format(factor < 1 ? 1/factor : factor);
        add("strong",words.relative + " " + ratio,group);
      }
      coverage.push("scale=" + kind, "segments=" + count);
    }
    if (stats.text < original.stats.text) {
      const loss = add("div", "");
      loss.className = "dxf-loss";
      add("strong", words.fewer + " " + arrow(original.stats.text, stats.text), loss);
      add("small", words.findLabels, loss);
    }
    if (delta.inline) {
      const {counts, unknown, groups, changes, paired, examples, more} = delta.inline;
      coverage.push("inline=" + counts.join("/"), "inlineUnknown=" + unknown.join("/"));
      function fontName(value) {
        if (!value) return words.inherited;
        const [name,...flags] = value.split("|");
        const weight = flags.find(f => f[0] === "b"), slant = flags.find(f => f[0] === "i");
        const parts = [];
        if (weight && slant) {
          if (weight === "b1") parts.push(words.bold);
          if (slant === "i1") parts.push(words.italic);
          if (!parts.length) parts.push(words.regular);
        } else if (weight || slant) {
          const key = weight ? words.bold : words.italic;
          parts.push(key + " " + ((weight || slant)[1] === "1" ? words.yes : words.no));
        }
        parts.push(...flags.filter(f => /^[cp]/.test(f)));
        return parts.length ? name + " (" + parts.join(", ") + ")" : name;
      }
      const box = add("details", "");
      box.className = "dxf-inline";
      const title = words.inlineTitle + " " + arrow(...counts);
      const changed = groups.some(g => g.from !== g.to);
      box.open = changed || changes > 0 || unknown.some(Boolean);
      add("summary", title, box);
      if (unknown.some(Boolean)) add("div", words.inlineUnknown + " " + arrow(...unknown), box);
      if (paired) {
        coverage.push("inlineEdits=" + changes + "/" + paired);
        add("strong", words.inlineEdits + " " + changes + " / " + paired, box);
        for (const {point,from,to} of examples) {
          const row = add("div", "", box);
          add("small", "XY " + coord(point) + "\u00a0" + unit, row);
          add("bdi", fontName(from), row);
          row.append(" → ");
          add("bdi", fontName(to), row);
        }
      }
      for (const {name,from,to} of groups) {
        const row = add("div", "", box);
        row.className = "dxf-style";
        add("bdi", fontName(name), row);
        row.append("  ");
        add("span",arrow(from,to),row).className = "dxf-count";
      }
      if (more) add("small", words.moreStyles, box);
      add("small", words.inlineHelp, box);
    }
    if (delta.limited || delta.incompatible) {
      coverage.push("content=skipped");
      add("strong", delta.limited ? words.limit : words.units);
      if (delta.incompatible) add("small", words.measure);
      return;
    }
    const {changes, items, paired, unmatched, skipped} = delta;
    coverage.push("paired=" + paired, "changed=" + changes, "unmatched=" + unmatched.join("/"),
      "skipped=" + skipped.join("/"));
    const styles = delta.styles;
    const what = styles.labels ? words.geometry : words.changes;
    add("strong", words.pairs + " " + paired + " · " + what + " " + changes);
    if (changes > items.length) add("div", words.first);
    function script(c) {
      if (!c) return;
      if (/\p{Script=Cyrillic}/u.test(c)) return words.cyrillic;
      if (/\p{Script=Latin}/u.test(c)) return words.latin;
      if (/\p{Script=Greek}/u.test(c)) return words.greek;
    }
    for (const {before, after, moved, focus} of items) {
      const line = add("div", "");
      line.className = "dxf-edit";
      const a = before.props, b = after.props;
      const dot = before.layer === "SP_DOT", fill = before.layer === "SP_FILL";
      const title = dot ? words.junction : fill ? words.fill : "";
      const main = add("div", title ? title + " · HATCH" : before.kind, line);
      if (before.kind === "TEXT" || before.kind === "MTEXT") {
        // Distinguish scripts and whitespace even if two glyphs look identical.
        const quoted = s => "«" + s + "»";
        main.append(" · ");
        add("bdi", quoted(a[0]), main);
        if (a[0] !== b[0]) {
          main.append(" → ");
          add("bdi", quoted(b[0]), main);
          const u = s => s ? "U+" + s.codePointAt(0).toString(16).toUpperCase().padStart(4,"0") : "∅";
          const x = Array.from(a[0]), y = Array.from(b[0]);
          let i = 0;
          while (x[i] === y[i]) i++;
          const from = script(x[i]), to = script(y[i]);
          if (from && to && from !== to) add("div", arrow(from,to), line);
          add("small", words.char + " " + (i+1) + " · " + arrow(u(x[i]), u(y[i])), line);
        }
        if (a[1] !== b[1]) add("div", words.height + " " + arrow(length(a[1]), length(b[1])), line);
        if (a[2] !== b[2]) add("div", words.angle + " " + arrow(number.format(a[2])+"°", number.format(b[2])+"°"), line);
        if (before.kind === "MTEXT") {
          if (a[3] !== b[3]) add("div", words.attachment + " " + arrow(a[3],b[3]), line);
        } else if (a[3] !== b[3] || a[4] !== b[4]) add("div", words.align, line);
      } else if ((dot || before.kind === "CIRCLE") && a[0] !== b[0]) {
        add("div", words.radius + " " + arrow(length(a[0]), length(b[0])), line);
      }
      if (moved) add("div", (dot ? words.centreShift : words.moved) + " " + length(moved), line);
      if (fill || before.kind === "SOLID" || before.kind === "LWPOLYLINE") {
        const path = row => row.props[0] ? words.closedPath : words.openPath;
        if (before.kind === "LWPOLYLINE") main.append(" · " + (a[0] === b[0] ?
          path(before) : arrow(path(before), path(after))));
        const n = before.points.length, m = after.points.length;
        add("div", words.vertices + " " + (n === m ? n : arrow(n,m)), line);
        // A topology edit does not have a one-to-one displacement.
        const [p,q] = focus || [before.points[0], after.points[0]];
        add("small", "XY · " + arrow(coord(p), coord(q)) + " " + unit, line);
        continue;
      }
      const at = row => row.points.map(coord).join(" — ");
      add("small", "XY · " + (moved ? arrow(at(before), at(after)) : at(before)) + " " + unit, line);
    }
    if (styles.labels) {
      const {ref, font, unknown, groups} = styles;
      coverage.push("styleLabels=" + styles.labels, "styleRefs=" + ref, "fonts=" + font, "styleUnknown=" + unknown);
      const report = add("details", "");
      report.className = "dxf-styles";
      report.open = !!(ref || font || unknown);
      add("summary", words.styleTitle, report);
      add("div", words.styleLabels + " " + styles.labels, report);
      add("div", words.styleRef + " " + ref, report);
      add("div", words.styleFont + " " + font, report);
      if (unknown) add("div", words.styleUnknown + " " + unknown, report);
      if (styles.more) add("small", words.moreStyles, report);
      function display(key, value) {
        if (typeof value === "boolean") return value ? words.yes : words.no;
        if (key === "file" || key === "big") return value.split(/[\\/]/).pop() || "∅";
        return value;
      }
      for (const {count,from,to,renamed,changed,a,b} of groups) {
        const group = add("div", count + " × ", report);
        group.className = "dxf-style";
        add("bdi", from, group);
        if (renamed) {
          group.append(" → ");
          add("bdi", to, group);
        }
        for (const key of changed) {
          const x = display(key,a[key]), y = display(key,b[key]);
          const prop = add("div", words[key] + " · ", group);
          if (x === y) prop.append(words.path);
          else {
            add("bdi", x, prop);
            prop.append(" → ");
            add("bdi", y, prop);
          }
        }
      }
      add("small", words.styleHelp, report);
    }
    if (unmatched.some(Boolean)) add("div", words.unmatched + " " + arrow(...unmatched));
    if (delta.ambiguous) add("div", words.uncertain + " ≤ " + delta.ambiguous);
    add("div", words.skipped + " " + arrow(...skipped));
    for (const key of ["encoding", "markup", "layout"]) {
      const counts = delta.omitted.map(side => side[key]);
      if (counts.some(Boolean)) add("div", "MTEXT · " + words[key] + " " + arrow(...counts));
    }
    const scope = add("details", "");
    add("summary", words.scopeTitle, scope);
    add("small", words.scope, scope);
  }

  function show(file, stats, types, compare, sample, snapshot, delta) {
    showContent(delta, stats);
    // Keep a bounded projection in memory only until the next original.
    if (!compare) original = {name:file.name, stats, types, sample, snapshot};
    showReading(original.snapshot.reading,delta?.copyReading,compare);
    showReference(original.sample, original.stats);
    compareButton.hidden = false;
    choose.classList.remove("primary");
    choose.textContent = choose.dataset.new;
    status.textContent = compare ? original.name + " → " + file.name : file.name;
    const format = (key, n) => key !== "units" ? n : units[n] || (n ? "#" + n : labels.unknown);
    details.replaceChildren();
    if (compare) {
      // Include types that disappeared entirely, as well as newly added types.
      const names = new Set([...Object.keys(original.types), ...Object.keys(types)]);
      // The TEXT + MTEXT card already covers changes in plain text alone.
      if (!original.types.MTEXT && !types.MTEXT) names.delete("TEXT");
      for (const name of [...names].sort()) {
        const before = original.types[name] || 0, after = types[name] || 0;
        if (before === after) continue;
        const item = document.createElement("li");
        item.textContent = name + " " + before + " → " + after;
        details.append(item);
      }
    }
    details.hidden = !details.childElementCount;
    let differences = !details.hidden || delta?.changes || delta?.unmatched?.some(Boolean);
    for (const cell of results.querySelectorAll("[data-field]")) {
      const key = cell.dataset.field, old = original.stats[key], value = stats[key];
      // Missing and zero INSUNITS both display as unspecified.
      const changed = compare && format(key, old) !== format(key, value);
      cell.textContent = (changed ? format(key, old) + " → " : "") + format(key, value);
      cell.parentNode.classList.toggle("changed", changed);
      differences ||= changed;
    }
    comparison.hidden = !compare;
    comparison.textContent = !compare ? "" : differences ? comparison.dataset.changed : comparison.dataset.same;
    byId("no-labels").hidden = stats.text > 0;
    byId("has-blocks").hidden = stats.inserts === 0;
    byId("has-images").hidden = stats.images === 0;
    byId("has-masks").hidden = stats.masks === 0;
    const words = labels.content, hints = [];
    for (const [index,side] of (compare ? [original.stats,stats] : [stats]).entries()) {
      const warning = side.unitConflict ? words.conflict :
        side.units > 24 ? words.unknownUnit : side.imperialHint ? words.imperial : "";
      if (warning) hints.push((compare ? (index ? words.readCopy : words.readSource) + " · " : "") + warning);
    }
    unitNote.textContent = hints.join(" ") || unitTip;
    unitNote.hidden = !hints.length && (stats.units === 4 || delta?.incompatible);
    results.hidden = false;
  }

  function stop() {
    clearTimeout(timer);
    worker?.terminate();
    worker = null;
  }
  async function start(file, compare = false, copy, sample) {
    stop();
    const id = ++generation;
    queuedCopy = copy;
    if (!compare) {
      original = null;
      showReference(null);
      compareButton.hidden = true;
      choose.classList.add("primary");
      choose.textContent = prompt;
    }
    showContent();
    results.hidden = true;
    byId("copy-note").textContent = "";
    status.textContent = labels.busy;
    status.removeAttribute("data-error");
    function fail(key) {
      if (id !== generation) return;
      stop();
      queuedCopy = null;
      // A failed second read must not leave the previous comparison on screen.
      if (compare) {
        show(original, original.stats, original.types, false, original.sample, original.snapshot);
        status.textContent = file.name + " — " + labels[key] + " " + labels.showing + " " + original.name;
      } else status.textContent = labels[key];
      status.dataset.error = "true";
    }
    if (file && !/\.dxf$/i.test(file.name)) return fail("extension");
    try {
      if (!file) {
        if (local) return fail("failed");
        const name = sample.dataset.sample;
        const response = await fetch(box.dataset[name], {signal:AbortSignal.timeout?.(15000)});
        if (!response.ok) return fail("failed");
        file = new File([await response.blob()], name + ".dxf");
        if (id !== generation) return;
      }
      worker = local ? new Worker(local.worker) : new Worker(box.dataset.worker, {type:"module"});
      timer = setTimeout(() => fail("failed"), 15000);
      worker.onerror = () => fail("failed");
      worker.onmessage = ({data:{stats, types, snapshot, delta, error}}) => {
        if (id !== generation) return;
        if (error) return fail(error);
        stop();
        show(file, stats, types, compare, sample, snapshot, delta);
        // Only read a dropped second file once the first has passed inspection.
        if (queuedCopy) start(queuedCopy, true);
      };
      worker.postMessage({file, baseline:compare ? original.snapshot : null});
    } catch { fail("failed"); }
  }
  input.addEventListener("change", () => {
    const file = input.files[0];
    input.value = "";
    if (!file) return;
    if (!local && fromHash()) history.replaceState(history.state, "", "#inspect");
    start(file);
  });
  byId("copy-dxf").onclick = async () => {
    // Copy only the fixed field names and counts, never paths, layer names or labels.
    const id = generation;
    const counts = Array.from(results.querySelectorAll("[data-field]"),
      cell => cell.dataset.field + "=" + cell.textContent);
    for (const item of details.children) counts.push(item.textContent);
    counts.push(...coverage);
    const summary = "splan2dxf DXF · " + counts.join(" · ");
    let note = summary;
    try {
      await navigator.clipboard.writeText(summary);
      note = byId("copy-dxf").dataset.copied;
    } catch { /* Leave the summary selectable when clipboard access is unavailable. */ }
    if (id === generation) byId("copy-note").textContent = note;
  };
  // Two complete inputs follow the same worker path as a dropped pair, even offline.
  function example(name, label, font) {
    const tags = [
      0,"SECTION",2,"HEADER",9,"$ACADVER",1,"AC1024",9,"$INSUNITS",70,4,0,"ENDSEC",
      0,"SECTION",2,"TABLES",0,"TABLE",2,"STYLE",5,"C",100,"AcDbSymbolTable",70,1,
      0,"STYLE",5,"D",330,"C",100,"AcDbSymbolTableRecord",100,"AcDbTextStyleTableRecord",
      2,"Notes",70,0,40,0,41,1,50,0,71,0,42,2.5,3,font,4,"",0,"ENDTAB",0,"ENDSEC",
      0,"SECTION",2,"ENTITIES",
      0,"LINE",5,"A",100,"AcDbEntity",8,"0",100,"AcDbLine",10,0,20,0,11,34,21,0,
      0,"MTEXT",5,"B",100,"AcDbEntity",8,"0",100,"AcDbMText",10,2,20,2,40,2.5,71,7,1,label,7,"Notes",
      0,"ENDSEC",0,"EOF",""
    ];
    return new File([tags.join("\r\n")], name + ".dxf", {type:"image/vnd.dxf"});
  }
  function tryPair(label, font) {
    if (!local && fromHash()) history.replaceState(history.state, "", "#inspect");
    start(example("start", "Ключ", "arialbd.ttf"), false, example("edit", label, font));
  }
  byId("letters").onclick = () => tryPair("Kлюч", "arialbd.ttf");
  byId("font-example").onclick = () => tryPair("Ключ", "arial.ttf");
  choose.onclick = () => input.click();
  compareButton.onclick = () => secondary.click();
  secondary.onchange = () => {
    const file = secondary.files[0];
    secondary.value = "";
    if (file && original) start(file, true);
  };
  local?.onDrop((file, copy) => {
    // A second drop can arrive while the worker is still reading the original.
    if (!copy && worker && !original) queuedCopy = file;
    else start(file, !!original && !copy, copy);
  });
  function fromHash() {
    // The fragment only selects a fixed button. Never use it as a URL or selector.
    return Array.from(samples.children).find(button => location.hash === "#" + button.dataset.sample);
  }
  byId("dxf-actions").hidden = false;
  for (const button of samples.children) {
    const name = button.dataset.sample;
    // One download URL per bundled example. User files never get a URL.
    if (local?.[name]) box.dataset[name] = URL.createObjectURL(local[name]);
    button.onclick = () => {
      if (!local) history.replaceState(history.state, "", "#" + name);
      start(local?.[name], false, null, button);
    };
  }
  function openExample() {
    const button = fromHash();
    if (!button) return;
    box.scrollIntoView({block:"start"});
    start(null, false, null, button);
  }
  if (local) return;
  window.addEventListener("hashchange", openExample);
  openExample();
})();
