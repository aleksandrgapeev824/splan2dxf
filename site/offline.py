"""Build a portable viewer from the same parser, controls and styles as Pages."""
import base64
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from translations import PAGES
from view import VIEW_TEXT
from viewer_assets import SCRIPTS, styles
from counts_text import COUNTS_TEXT
from pdf_text import PDF_TEXT


COPY = {
    "ru": dict(area="Открыть схему", samples="Примеры схем",
               private="Работает без интернета. Файлы остаются на устройстве.",
               help="Поиск, линейка и печать", licenses="Лицензии",
               reset="При смене языка схема закроется. Продолжить?",
               failed="Не удалось обработать схему. Проверьте файл или откройте его в другой версии браузера."),
    "en": dict(area="Open a schematic", samples="Example drawings",
               private="Works offline. Files stay on your device.",
               help="Search, measurement and printing", licenses="Licenses",
               reset="Switching languages will close this drawing. Continue?",
               failed="Could not process the drawing. Check the file or try a different browser."),
    "de": dict(area="Schaltplan öffnen", samples="Beispielschaltungen",
               private="Funktioniert offline. Dateien bleiben auf Ihrem Gerät.",
               help="Suchen, messen und drucken", licenses="Lizenzen",
               reset="Beim Sprachwechsel wird der Schaltplan geschlossen. Fortfahren?",
               failed="Verarbeitung fehlgeschlagen. Prüfen Sie die Datei oder versuchen Sie es mit einem anderen Browser."),
}


def text(path):
    return Path(path).read_text(encoding="utf-8-sig")


def encoded(path):
    return base64.b64encode(Path(path).read_bytes()).decode("ascii")


def digest(source):
    return base64.b64encode(sha256(source.encode("utf-8")).digest()).decode("ascii")


def make_viewer(folder, repo):
    templates = []
    version = text("VERSION").strip()
    css = styles("offline")
    worker = text(folder / "wasm_exec.js") + "\n" + text("site/worker.js")
    js = "\n".join(text("site/" + name) for name in ("offline.js", *SCRIPTS))
    if "</script" in (worker + js).lower() or "</style" in css.lower():
        raise ValueError("Unexpected end tag in bundled source")
    svg = "data:image/svg+xml;base64,"
    for lang, copy in COPY.items():
        trans = {**PAGES[lang], **VIEW_TEXT[lang], **COUNTS_TEXT[lang], **copy}
        status = {**trans["status"], **{k: trans[k] for k in ("reading", "loading", "cancel", "cancelled", "failed")}}
        params = {k: escape(v) for k, v in trans.items() if isinstance(v, str)}
        params.update(messages=escape(json.dumps(status, ensure_ascii=False)), engine=version,
                      version=version, repo=repo, anchor="english", icon=svg + encoded("res/icon.svg"),
                      circuit=svg + encoded("examples/circuit.svg"), card_alt=escape(PDF_TEXT[lang]["circuit_alt"]),
                      notices=escape(text("LICENSE") + "\n\n" + text("docs/NOTICES.txt")))
        picker = text("site/picker.html").format(cad_help="", **params)
        # Replace online feedback links with inert targets for shared UI state.
        start = picker.index('<div id="feedback"')
        end = picker.index('<p class="notice"', start)
        picker = picker[:start] + '<div id="feedback" hidden></div><div id="failure" hidden></div>' + picker[end:]
        params["picker"] = picker.replace('<h2 id="area">', '<h1 id="area">').replace('</h2>', '</h1>')
        body = text("site/offline.html").format(**params)
        templates.append(f'<template id="ui-{lang}">{body}</template>')
    result = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; connect-src 'none'; base-uri 'none'; form-action 'none'; worker-src blob:; img-src blob: data:; style-src 'sha256-{digest(css)}'; script-src 'sha256-{digest(js)}' 'wasm-unsafe-eval'">
<title>splan2dxf · Offline viewer · {version}</title>
<link rel="icon" href="{svg + encoded('res/icon.svg')}">
<style id="viewer-style">{css}</style>
</head><body data-viewer="auto">
<noscript>Enable JavaScript to view drawings. Для просмотра схем включите JavaScript. Bitte JavaScript aktivieren.</noscript>
<div id="app"></div>
{''.join(templates)}
<script type="text/plain" id="embedded-worker">{worker}</script>
<script type="application/octet-stream" id="data-wasm">{encoded(folder / 'converter.wasm')}</script>
<script type="application/octet-stream" id="data-demo.spl8">{encoded('examples/demo.spl8')}</script>
<script type="application/octet-stream" id="data-indicator.spl8">{encoded('examples/indicator.spl8')}</script>
<script type="application/octet-stream" id="data-variants.spl8">{encoded('examples/variants.spl8')}</script>
<script>{js}</script>
</body></html>
"""
    (folder / "SPlanViewer.html").write_bytes(result.encode("utf-8"))
