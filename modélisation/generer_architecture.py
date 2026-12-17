"""Génère une slide éditable et les exports vectoriels de l'architecture RIVÉO.

Dépendances : python-pptx, cairosvg, Pillow.
Exécution : python modélisation/generer_architecture.py
Les deux images de ce dossier sont les sources de la consolidation.
"""

from pathlib import Path
from html import escape
import math
import zipfile
import xml.etree.ElementTree as ET

import cairosvg
from PIL import ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.util import Inches, Pt


OUT = Path(__file__).resolve().parent
W, H = 1600, 900
NAVY = "142D46"
INK = "19334A"
MUTED = "597080"
TEAL = "087F75"
BLUE = "2765A4"
ORANGE = "A66417"
WHITE = "FFFFFF"
PALE = "F4F7FA"
GREEN_BG = "E9F5F0"
BLUE_BG = "EAF2FB"
AMBER_BG = "FFF2DB"
RULE = "D9E3EA"

prs = Presentation()
prs.slide_width = Inches(16)
prs.slide_height = Inches(9)
slide = prs.slides.add_slide(prs.slide_layouts[6])
slide.background.fill.solid()
slide.background.fill.fore_color.rgb = RGBColor.from_string("FBFCFD")
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">', '<rect width="1600" height="900" fill="#FBFCFD"/>']
font_path = "/usr/share/fonts/truetype/ubuntu/Ubuntu-R.ttf"
if not Path(font_path).exists():
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
text_bounds = []


def unit(v):
    return Inches(v / 100)


def box(x, y, w, h, fill=WHITE, stroke=None, radius=14):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE, unit(x), unit(y), unit(w), unit(h))
    if radius:
        shape.adjustments[0] = min(radius / min(w, h), 0.5)
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor.from_string(fill)
    if stroke:
        shape.line.color.rgb = RGBColor.from_string(stroke)
        shape.line.width = Pt(1)
    else:
        shape.line.fill.background()
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="#{fill}" stroke="#{stroke or fill}"/>')


def text(x, y, content, size=22, color=INK, bold=False, w=300, h=None):
    h = h or size * 1.35
    tf = slide.shapes.add_textbox(unit(x), unit(y), unit(w), unit(h)).text_frame
    tf.word_wrap = False
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.space_before = p.space_after = Pt(0)
    p.font.name = "Ubuntu"
    p.font.size = Pt(size * 0.72)
    p.font.bold = bold
    p.font.color.rgb = RGBColor.from_string(color)
    p.text = content
    svg.append(f'<text x="{x}" y="{y + size * .96}" fill="#{color}" font-family="Ubuntu, sans-serif" font-size="{size}" font-weight="{700 if bold else 400}">{escape(content)}</text>')
    font = ImageFont.truetype(font_path, size)
    tw = font.getlength(content) * (1.04 if bold else 1)
    assert tw <= w + 3, (content, round(tw), w)
    assert x + w <= W and y + h <= H
    text_bounds.append((content, x, y, w, h))


def line(x1, y1, x2, y2, color=RULE, width=2, dashed=False):
    shp = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, unit(x1), unit(y1), unit(x2), unit(y2))
    shp.line.color.rgb = RGBColor.from_string(color)
    shp.line.width = Pt(width * .72)
    if dashed:
        shp.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    dash = ' stroke-dasharray="7 6"' if dashed else ''
    svg.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#{color}" stroke-width="{width}"{dash}/>')


def arrow(x1, y1, x2, y2, color=TEAL, dashed=False, width=3):
    line(x1, y1, x2, y2, color, width, dashed)
    angle = math.atan2(y2 - y1, x2 - x1)
    for delta in [-.58, .58]:
        line(x2, y2, x2 - 11 * math.cos(angle + delta), y2 - 11 * math.sin(angle + delta), color, width)


def row(x, y, title, detail, color=TEAL):
    box(x, y + 6, 5, 37, color, radius=2)
    text(x + 17, y, title, 22, bold=True, w=270)
    text(x + 17, y + 29, detail, 18, MUTED, w=277)


# Titre et séquence de lecture.
text(54, 28, "RIVÉO / ECOLOCAL", 20, TEAL, True, 550)
text(54, 67, "Architecture de la pipeline de données", 49, NAVY, True, 1460)
text(56, 128, "Métropole Rouen Normandie  ·  Des sources de mobilité à l’exploitation", 23, MUTED, w=1470)
cols = [54, 444, 834, 1224]
cw = 322
for i, (x, label) in enumerate(zip(cols, ["SOURCES", "PRÉPARATION", "STOCKAGE", "EXPLOITATION"])):
    box(x, 191, cw, 58, NAVY, radius=11)
    text(x + 19, 206, f"0{i+1}", 21, "78C5BA", True, 40)
    text(x + 64, 204, label, 23, WHITE, True, 250)
    box(x, 266, cw, 448, WHITE, RULE, 15)
for x in [388, 778]:
    arrow(x, 489, x + 43, 489, NAVY)
arrow(1168, 344, 1211, 344, NAVY)
arrow(1168, 547, 1231, 547, NAVY)

# Sources : union des deux schémas fournis, sans chiffres volatils.
x = cols[0] + 17
row(x, 281, "Eco-compteur", "Comptages vélo horaires")
line(x + 17, 344, x + 285, 344)
row(x, 352, "Lovélo · GBFS", "Stations et disponibilités")
line(x + 17, 415, x + 285, 415)
row(x, 423, "Stationnements vélo", "Arceaux et parkings · CSV")
line(x + 17, 486, x + 285, 486)
row(x, 494, "OpenAgenda", "Événements · API")
line(x + 17, 557, x + 285, 557)
row(x, 565, "Astuce · GTFS", "Arrêts, lignes et horaires", BLUE)
line(x + 17, 628, x + 285, 628)
row(x, 636, "Référentiel véhicules", "Capacités bus / métro", BLUE)

# Préparation : pipeline rejouable, puis enrichissement.
x = cols[1] + 17
for y, n, title, lines in [
    (283, "1", "Extraire", ["API / fichiers · stockage brut", "Collecte et historisation"]),
    (400, "2", "Nettoyer et charger", ["Dates, coordonnées, doublons", "Rejets isolés · chargement rejouable"]),
    (517, "3", "Relier et enrichir", ["Événements et mobilité proche", "Lovélo ≤ 500 m · parkings ≤ 300 m"]),
]:
    box(x, y, 288, 101, GREEN_BG, radius=9)
    box(x + 12, y + 12, 30, 30, TEAL, radius=7)
    text(x + 20, y + 15, n, 20, WHITE, True, 20)
    text(x + 53, y + 13, title, 22, TEAL, True, 232)
    text(x + 12, y + 48, lines[0], 18, w=275)
    text(x + 12, y + 73, lines[1], 17, MUTED, w=276)
    if y < 517:
        arrow(x + 144, y + 104, x + 144, y + 113, TEAL, width=2)
box(x, 634, 288, 62, AMBER_BG, radius=9)
text(x + 12, 641, "Astuce : calendrier reconstitué", 18, ORANGE, True, 274)
text(x + 12, 669, "Simulation des montées voyageurs", 17, ORANGE, w=274)

# Stockage : schémas regroupés pour la lecture, noms détaillés en notes.
x = cols[2] + 17
text(x + 2, 283, "PostgreSQL 17", 28, BLUE, True, 280)
text(x + 2, 321, "Base conteneurisée · Docker", 19, MUTED, w=280)
for y, label, detail, bg, color in [
    (365, "public", "Vélos, Lovélo, parkings, événements", BLUE_BG, BLUE),
    (435, "transport", "Réseau et horaires Astuce", BLUE_BG, BLUE),
    (505, "simulation", "Montées voyageurs simulées", AMBER_BG, ORANGE),
    (575, "analytics", "Liens spatiaux, vues et indicateurs", GREEN_BG, TEAL),
]:
    box(x, y, 288, 60, bg, radius=8)
    text(x + 12, y + 5, label, 21, color, True, 262)
    text(x + 12, y + 34, detail, 16, color, w=267)
line(x, 652, x + 287, 652)
text(x + 2, 667, "Traçabilité : rejets et exécutions", 18, MUTED, w=286)

# Exploitation : analyses et service des données au mobile par le backend.
x = cols[3] + 17
box(x, 284, 288, 120, BLUE_BG, radius=10)
text(x + 16, 299, "Analyses SQL", 26, BLUE, True, 258)
text(x + 16, 339, "Offre vélo près des événements", 18, w=262)
text(x + 16, 365, "Indicateurs locaux · DBeaver", 18, MUTED, w=262)
arrow(x + 144, 408, x + 144, 418, BLUE, width=2)
box(x, 428, 288, 61, PALE, radius=10)
text(x + 16, 433, "Restitution", 23, INK, True, 256)
text(x + 16, 464, "PowerPoint · résultats et synthèse", 17, MUTED, w=268)
box(x, 510, 288, 73, BLUE_BG, radius=10)
text(x + 16, 518, "Backend · FastAPI", 24, BLUE, True, 260)
text(x + 16, 552, "Sert les données via une API", 18, w=261)
arrow(x + 144, 590, x + 144, 613, TEAL)
box(x, 622, 288, 74, GREEN_BG, radius=10)
text(x + 16, 629, "Mobile RIVÉO", 25, TEAL, True, 260)
text(x + 16, 665, "Application Android développée", 17, w=261)

# Socle transverse et distinction des observations / simulations.
box(54, 744, 1492, 62, NAVY, radius=12)
text(75, 762, "ETL Python", 22, WHITE, True, 150)
text(231, 763, "Pandas · NumPy · PyArrow · Psycopg", 21, "D5E4ED", w=600)
line(853, 760, 853, 792, "4D6477", 1)
text(882, 762, "Qualité", 22, WHITE, True, 100)
text(992, 763, "Pytest", 21, "D5E4ED", w=140)
text(1170, 762, "Code", 22, WHITE, True, 90)
text(1256, 763, "GitHub", 21, "D5E4ED", w=200)
box(54, 828, 8, 24, TEAL, radius=2)
text(74, 826, "Comptages vélo observés", 21, TEAL, True, 360)
box(475, 828, 8, 24, ORANGE, radius=2)
text(495, 826, "Montées Astuce simulées", 21, ORANGE, True, 370)
text(969, 828, "Schéma consolidé à partir des deux visuels fournis", 18, MUTED, w=578)

slide.notes_slide.notes_text_frame.text = """Architecture consolidée à partir des deux images fournies dans modélisation :
- Capture d'écran 2026-12-17 105449.png : Lovélo, stationnements, OpenAgenda, extraction/nettoyage/chargement, rapprochements, tables et restitution.
- Image générée 1.png : comptages vélo, GTFS Astuce, capacités véhicules, calendrier reconstitué et simulation, schémas PostgreSQL, analyses et application.
Cette slide décrit l'architecture des visuels ; elle ne vaut pas vérification du déploiement des différents traitements ou schémas.
Les seuils 500 m (Lovélo) et 300 m (parkings) proviennent du premier visuel. Les nombres de stations, d'événements et de stationnements sont volontairement omis car dépendants d'un instant de collecte.
Tables du premier visuel : lovelo_stations, lovelo_status, bike_parkings, events, event_occurrences, event_lovelo, event_parkings, rejects, pipeline_runs ; vues v_event_offre_velo et v_event_occupation_lovelo.
Le bloc exploitation précise, à la demande de l'utilisateur, l'architecture de service : PostgreSQL alimente un backend FastAPI qui sert les données via une API à l'application mobile Android RIVÉO développée par l'équipe (Kotlin / Jetpack Compose). Cette représentation décrit le rôle du backend ; l'intégration effective n'a pas été vérifiée lors de la mise à jour de la slide.
Les montées Astuce du visuel sont simulées, distinctes des comptages vélo réels. GTFS fournit les horaires, arrêts et lignes, et ne fournit pas les validations voyageurs réelles. L'accès à celles-ci reste à confirmer selon le README.
Les liens entre événements et mobilité ne prouvent ni la participation à un événement, ni l'usage individuel d'un transport. Les récompenses ECOLOCAL portent sur la présence dans une zone et un déplacement éligible. La formule d'affluence et les multiplicateurs restent à définir.
"""
prs.core_properties.title = "RIVÉO — Architecture de la pipeline de données"
prs.core_properties.subject = "Consolidation en une slide des deux schémas fournis"
prs.core_properties.author = "ECOLOCAL"
prs.save(OUT / "architecture_riveo.pptx")
svg.append("</svg>")
svg_bytes = "\n".join(svg).encode()
(OUT / "architecture_riveo.svg").write_bytes(svg_bytes)
cairosvg.svg2png(bytestring=svg_bytes, write_to=str(OUT / "architecture_riveo.png"), output_width=2400, output_height=1350)
cairosvg.svg2pdf(bytestring=svg_bytes, write_to=str(OUT / "architecture_riveo.pdf"))

# Validation du livrable : une seule slide, archive et XML valides, éléments dans le cadre.
with zipfile.ZipFile(OUT / "architecture_riveo.pptx") as archive:
    assert archive.testzip() is None
    slides = [p for p in archive.namelist() if p.startswith("ppt/slides/slide") and p.endswith(".xml")]
    assert len(slides) == 1, slides
    for member in archive.namelist():
        if member.endswith(".xml"):
            ET.fromstring(archive.read(member))
for shape in slide.shapes:
    assert shape.left >= 0 and shape.top >= 0
    assert shape.left + shape.width <= prs.slide_width
    assert shape.top + shape.height <= prs.slide_height
print(f"1 slide validée · {len(slide.shapes)} éléments éditables · exports PPTX, PDF, PNG et SVG dans {OUT}")
