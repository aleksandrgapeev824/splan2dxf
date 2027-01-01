"""Public routes shared by static generation and deployment notifications."""
from dataclasses import dataclass

OWNER = "OopsSec"
REPO = f"https://github.com/{OWNER}/splan2dxf"
HOST = f"{OWNER.lower()}.github.io"
BASE = f"https://{HOST}/splan2dxf/"

VIEW = {"en": "spl8-viewer/", "ru": "ru/otkryt-spl8/", "de": "de/spl8-oeffnen/"}
HOME = {"en": "", "ru": "ru/", "de": "de/"}
GUIDE = {"en": "splan-to-dxf/", "ru": "ru/splan-v-dxf/", "de": "de/splan-in-dxf/"}
KOMPAS = {"en": "splan-to-kompas/", "ru": "ru/splan-v-kompas/", "de": "de/splan-in-kompas/"}
PDF = {"en": "splan-to-pdf/", "ru": "ru/splan-v-pdf/", "de": "de/splan-als-pdf/"}
COMPARE = {"en": "compare-splan/", "ru": "ru/sravnit-shemy-splan/", "de": "de/splan-vergleichen/"}
PARTS = {"en": "splan-to-excel/", "ru": "ru/splan-v-excel/", "de": "de/splan-stueckliste/"}
LAB = {"en": "splan-lab/", "ru": "ru/praktikum-splan/", "de": "de/splan-uebung/"}


@dataclass(frozen=True)
class Page:
    prefix: str
    routes: dict[str, str]
    template: str
    schema: str
    card: str


# Keep the same public paths for page generation, sharing and IndexNow.
PUBLIC_PAGES = (
    Page("", HOME, "page.html", "SoftwareApplication", "social.png"),
    Page("view-", VIEW, "view.html", "WebApplication", "viewer-card.png"),
    Page("pdf-", PDF, "pdf.html", "WebApplication", "pdf-card.png"),
    Page("parts-", PARTS, "parts.html", "WebApplication", "parts-card.png"),
    Page("compare-", COMPARE, "review.html", "WebApplication", "compare-card.png"),
    Page("lab-", LAB, "lab.html", "LearningResource", "lab-card.png"),
    Page("kompas-", KOMPAS, "kompas.html", "WebApplication", "kompas-card.png"),
    Page("guide-", GUIDE, "guide.html", "TechArticle", "social.png"),
)
