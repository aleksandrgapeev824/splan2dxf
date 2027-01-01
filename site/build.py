"""Build only the public assets. Run from the repository root."""
import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from html import escape
from pathlib import Path

from offline import make_viewer
from offline_check import make_check
from check import CHECK, sample_buttons
from classroom import make_kits
from guides import GUIDES
from kompas_text import KOMPAS_TEXT
from lab_text import LAB_TEXT
from parts_text import PARTS_TEXT
from counts_text import COUNTS_TEXT
from routes import BASE, COMPARE, GUIDE, HOME, KOMPAS, LAB, PARTS, PDF, PUBLIC_PAGES, REPO, VIEW
from view import VIEW_TEXT
from viewer_assets import SCRIPTS, styles
from pdf_text import PDF_TEXT
from translations import PAGES
from public_text import REVIEW, SHARE

ZIP = REPO + "/releases/latest/download/SPlan8ToDXF_Win64.zip"
OUT = Path("build/pages")
GOOGLE_FILE = Path("site/googleb0dbb239fa3d78db.html")
HEAD = Path("site/head.html").read_text(encoding="utf-8")


def verification_tag(lang, routes):
    # A Google URL-prefix property covers the project subtree only.
    if routes is not HOME or lang != "en":
        return ""
    token = os.getenv("GOOGLE_SITE_VERIFICATION", "").strip()
    if not token or token == GOOGLE_FILE.name:
        return ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,128}={0,2}", token):
        raise ValueError("Expected just the public Google verification content value")
    return f'<meta name="google-site-verification" content="{token}">\n'


def revision(*files):
    digest = hashlib.sha256()
    for name in files:
        digest.update((OUT / name).read_bytes())
    return digest.hexdigest()[:12]


def public_links(lang, routes, text):
    # The browser selects one of these static URLs, never a local file or an
    # arbitrary destination passed through a query string.
    links = (
        (routes, "", "share_page"),
        (VIEW if routes is VIEW else COMPARE, "#compare", "compare_example"),
        (GUIDE, "#demo", "sample_demo") if routes is GUIDE else (VIEW, "#demo", "simple_example"),
        (GUIDE, "#indicator", "sample_indicator") if routes is GUIDE else (VIEW if routes is VIEW else PDF, "#a4", "print_example"),
        (routes, "#sheets", "sheets_example") if routes in (PDF, VIEW) else (PARTS, "#sheets", "parts_example"),
        (PDF, "#search", "pdf_search"),
        (GUIDE, "#inspect", "share_check"),
        (GUIDE, "#autocad", "cad_link"),
    )
    if routes is KOMPAS:
        links += ((KOMPAS, "#a4", "a4_label"), (KOMPAS, "#trial", "try_import"),
                  (KOMPAS, "#steps", "guide_short"), (KOMPAS, "#formats", "formats_label"))
    else:
        links += ((KOMPAS, "", "kompas_link"),)
    if routes is GUIDE:
        links += ((GUIDE, "#dist", "measure_title"),)
    if routes is VIEW:
        links += ((VIEW, "#frame", "frame_demo"),)
    if routes is LAB:
        links += ((LAB, "#worksheet", "lab_class"), (LAB, "#eskd", "eskd_title"))
    else:
        links += ((LAB, "", "lab_link"),)
    return "".join(f'<option value="{BASE}{path[lang]}{fragment}">{escape(text[key])}</option>'
                   for path, fragment, key in links)


def render(lang, page, template, alternates, assets):
    routes = page.routes
    is_app = routes is not GUIDE
    text = {**VIEW_TEXT[lang], **PAGES[lang], **CHECK[lang]}
    text["pdf_link"] = PDF_TEXT[lang]["pdf_link"]
    text["card_alt"] = PDF_TEXT[lang]["circuit_alt"]
    for key in ("lab_link", "lab_volunteer", "eskd_title", "lab_class"):
        text[key] = LAB_TEXT[lang][key]
    if routes in (VIEW, PDF, COMPARE, PARTS, LAB, KOMPAS):
        text.update(VIEW_TEXT[lang])
        shell = Path("site/view-shell.html").read_text(encoding="utf-8")
        template = shell.replace("{content}", template)
    if routes is LAB:
        text.update(LAB_TEXT[lang])
    if routes is KOMPAS:
        text.update(KOMPAS_TEXT[lang])
    if routes is PARTS:
        text.update(PARTS_TEXT[lang])
        text["trydemo"] = text["variants_label"]
    if routes is PDF:
        text.update(PDF_TEXT[lang])
    if routes is COMPARE:
        text.update(REVIEW[lang])
        text["trydemo"] = text["compare_demo"]
    text.update(SHARE[lang])
    text.update(COUNTS_TEXT[lang])
    text["status"] = {**text["status"], **{k: text[k] for k in ("reading","loading","cancel","cancelled")}}
    if not is_app:
        text.update(GUIDES[lang])
    prefix = "../" * routes[lang].count("/")
    canonical = BASE + routes[lang]
    choices = []
    for key, route in routes.items():
        link = prefix + (route or "./")
        current = ' aria-current="page"' if key == lang else ""
        choices.append(f'<a href="{link}" hreflang="{key}" lang="{key}"{current}>{key.upper()}</a>')
    tabs = []
    for pages, label in ((HOME, "nav_home"), (VIEW, "nav_view"), (PDF, "nav_pdf"), (GUIDE, "nav_dxf")):
        href = prefix + (pages[lang] or "./") + ("#inspect" if pages is GUIDE else "")
        current = ' aria-current="page"' if pages is routes else ""
        tabs.append(f'<a href="{href}"{current}>{escape(text[label])}</a>')
    meta = {
        "@context": "https://schema.org", "@type": page.schema,
        "url": canonical, "description": text["description"],
        "inLanguage": lang, "image": BASE + page.card,
    }
    if routes is LAB:
        meta.update(name=text["heading"], learningResourceType="Exercise",
                    isAccessibleForFree=True, about="sPlan", timeRequired="PT3M",
                    encoding={"@type": "MediaObject", "encodingFormat": "application/zip",
                              "contentUrl": BASE + f"splan-lab-{lang}.zip"})
    elif is_app:
        meta.update({
            "name": "splan2dxf" if routes is HOME else "splan2dxf · SPL7 / SPL8 Viewer", "applicationCategory": "DesignApplication",
            "operatingSystem": "Web, Windows x64" if routes is HOME else "Web",
            "license": REPO + "/blob/main/LICENSE",
            "isAccessibleForFree": True,
            "softwareHelp": BASE + GUIDE[lang],
            "sameAs": REPO if routes is HOME else REPO + "/blob/main/docs/VIEWER.md",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
        })
        if routes in (PDF, COMPARE, PARTS, KOMPAS):
            meta.update(name="splan2dxf · " + text["heading"], softwareHelp=canonical + "#steps")
        if routes is HOME:
            meta.update({"downloadUrl": ZIP, "softwareVersion": Path("VERSION").read_text().strip()})
    else:
        meta.update({"headline": text["title"], "mainEntityOfPage": canonical,
                     "about": {"@type": "SoftwareApplication", "name": "splan2dxf",
                               "url": BASE + HOME[lang], "sameAs": REPO},
                     "author": {"@type": "Organization", "name": "splan2dxf", "url": REPO}})
    schema = json.dumps(meta, ensure_ascii=False).replace("<", r"\u003c")
    digest = base64.b64encode(hashlib.sha256(schema.encode()).digest()).decode()
    params = dict(
        **{k: escape(v) for k, v in text.items() if isinstance(v, str)},
        **assets,
        lang=lang, base=BASE, card=page.card, canonical=canonical, repo=REPO, zip=ZIP, path=prefix,
        kompas_path=prefix + KOMPAS[lang], ascon_help="https://help.ascon.ru/KOMPAS/24/ru-RU/",
        parts_path=prefix + PARTS[lang], compare_path=prefix + COMPARE[lang], destinations=public_links(lang, routes, text),
        home=prefix + (HOME[lang] or "./"), guide_path=GUIDE[lang].removeprefix(HOME[lang]) if routes is HOME else prefix + GUIDE[lang],
        skip_target="steps" if routes is LAB else "convert",
        lab_path=prefix + LAB[lang], view_path=prefix + VIEW[lang], pdf_path=prefix + PDF[lang],
        vendor_viewer="https://www.electronic-software-shop.com/" + ("support/kostenlose-datei-viewer/" if lang == "de" else "lng/en/support/free-viewer-software/"),
        de_windows=(' <a href="' + REPO + '/blob/main/docs/QUICKSTART.de.md">Windows-Anleitung ↗</a>' if lang == "de" else ""),
        tabs="".join(tabs), version=Path("VERSION").read_text().strip(),
        choices="".join(choices), alternates=alternates, schema=schema, digest=digest,
        anchor="русский" if lang == "ru" else "english",
        lab_anchor={"en":"english", "ru":"русский", "de":"deutsch"}[lang],
        locale={"en": "en_US", "ru": "ru_RU", "de": "de_DE"}[lang],
        units_label={"ru": "до 32 МиБ", "en": "up to 32 MiB", "de": "bis 32 MiB"}[lang],
        verification=verification_tag(lang, routes),
        check_labels=escape(json.dumps(text["errors"], ensure_ascii=False)),
        og_type="website" if is_app else "article",
        manual="https://www.abacom-online.de/PDF/sPlan80_" + ("DE.pdf#page=97" if lang == "de" else "UK.pdf#page=94"),
    )
    params["link_dialog"] = Path("site/links.html").read_text(encoding="utf-8").format(**params)
    params["header"] = Path("site/header.html").read_text(encoding="utf-8").format(**params)
    if is_app:
        params.update(
            handout=('<a href="' + prefix + 'splan2dxf-ru.png" download>Практикум с QR-кодом ↓</a>' if lang == "ru" and routes is not LAB else ""),
            messages=escape(json.dumps(text["status"], ensure_ascii=False)),
            faq_items="\n".join(
                f"<details><summary>{escape(q)}</summary><p>{escape(a)}</p></details>"
                for q, a in text["answers"]
            ),
        )
        params["cad_help"] = (
            '<a id="cad-help" href="{guide_path}#autocad" target="_blank" rel="noopener noreferrer">{cad_link} ↗</a>'
            '<a id="kompas-help" href="{kompas_path}#steps" target="_blank" rel="noopener noreferrer">{kompas_link} ↗</a>'
            .format(**params) if routes in (HOME, VIEW) else ""
        )
        picker = Path("site/picker.html").read_text(encoding="utf-8").format(**params)
        share = '<button type="button" id="share-example" hidden>{share_example}</button>'.format(**params)
        params["picker"] = picker.replace("</dialog>", share + "</dialog>", 1)
    else:
        params["dxf_samples"] = sample_buttons(text)
    # Keep the external-link mark visible on systems without diagonal arrows.
    arrow = ('<svg width="0.8em" height="0.8em" viewBox="0 0 16 16" aria-hidden="true">'
             '<path d="M3 13 13 3M4 3h9v9" fill="none" stroke="currentColor" stroke-width="2"/></svg>')
    head = HEAD.format(**params)
    if routes is LAB:
        head += ('<link rel="stylesheet" href="{path}lab.css?v={lab_css}">\n'
                 '<script defer src="{path}lab.js?v={lab_js}"></script>\n').format(**params)
    if routes is KOMPAS:
        head += '<script defer src="{path}kompas.js?v={kompas_js}"></script>\n'.format(**params)
    if is_app:
        head += "".join(f'<script defer src="{prefix}{name}?v={rev}"></script>\n'
                        for name, rev in assets["viewer_scripts"].items())
    return template.format(head=head, **params).replace("↗", arrow)


def compile_engine(folder):
    goroot = Path(subprocess.check_output(["go", "env", "GOROOT"], text=True).strip())
    shutil.copyfile(goroot / "lib/wasm/wasm_exec.js", folder / "wasm_exec.js")
    subprocess.run([
        "go", "build", "-trimpath", "-buildvcs=false", "-ldflags=-s -w",
        "-o", str(folder / "converter.wasm"), ".",
    ], env={**os.environ, "GOOS": "js", "GOARCH": "wasm", "CGO_ENABLED": "0", "GOFLAGS": ""}, check=True)
    make_viewer(folder, REPO)


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    for src in ("res/icon.svg", "site/worker.js", *("site/" + name for name in SCRIPTS),
                "site/lab.css", "site/lab.js",
                "site/check.css", "site/check.js", "site/cad.js", "site/kompas.js", "site/inspect.mjs",
                "site/share.js", "examples/demo.spl8", "examples/variants.spl8", "examples/demo.dxf",
                "examples/indicator.spl8", "examples/indicator.dxf", "examples/indicator.pdf", "examples/indicator.svg",
                "examples/demo.svg", "docs/splan2dxf-ru.png", "docs/splan2dxf-ru.svg", "docs/NOTICES.txt", "LICENSE"):
        shutil.copyfile(src, OUT / Path(src).name)
    for card in sorted({page.card for page in PUBLIC_PAGES}):
        shutil.copyfile(Path("site", card), OUT / card)
    for lang, route in LAB.items():
        code = Path(f"site/lab-{lang}.svg")
        if f"<title>{BASE}{route}</title>" not in code.read_text(encoding="utf-8"):
            raise ValueError(f"Update {code} using site/lab_qr.py")
        shutil.copyfile(code, OUT / code.name)
    css = styles("public")
    (OUT / "site.css").write_text(css, encoding="utf-8", newline="\n")
    compile_engine(OUT)
    make_check(OUT / "DXFCheck.html")
    make_kits(OUT)
    # PUBLISH is set by the Pages workflow only for the original project's deployment.
    if os.getenv("PUBLISH") == "true":
        shutil.copyfile(GOOGLE_FILE, OUT / GOOGLE_FILE.name)
    assets = dict(share_js=revision("share.js"), inspector=revision("inspect.mjs"), check_js=revision("check.js"), check_css=revision("check.css"),
                  viewer_scripts={name: revision(name) for name in SCRIPTS},
                  kompas_js=revision("kompas.js"), cad_js=revision("cad.js"), lab_css=revision("lab.css"), lab_js=revision("lab.js"),
                  css=revision("site.css"),
                  engine=revision("worker.js", "wasm_exec.js", "converter.wasm"))
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
               'xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for spec in PUBLIC_PAGES:
        routes = spec.routes
        template = Path("site", spec.template).read_text(encoding="utf-8")
        alternates = [f'rel="alternate" hreflang="{key}" href="{BASE}{path}"'
                      for key, path in {**routes, "x-default": routes["en"]}.items()]
        links = "\n".join(f"<link {tag}/>" for tag in alternates)
        for lang, route in routes.items():
            page = OUT / route / "index.html"
            page.parent.mkdir(parents=True, exist_ok=True)
            html = render(lang, spec, template, links, assets)
            page.write_text(html, encoding="utf-8", newline="\n")
            sitemap.append(f'<url><loc>{BASE}{route}</loc>')
            sitemap.extend(f"<xhtml:link {tag}/>" for tag in alternates)
            sitemap.append("</url>")
    sitemap.append("</urlset>")
    (OUT / "sitemap.xml").write_text("\n".join(sitemap) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path, help="Build just the standalone viewer at this path.")
    args = parser.parse_args()
    if args.offline:
        with tempfile.TemporaryDirectory() as tmp:
            compile_engine(Path(tmp))
            args.offline.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(tmp) / "SPlanViewer.html", args.offline)
    else:
        build()
