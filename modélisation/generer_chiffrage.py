"""Génère une slide éditable de chiffrage RIVÉO et ses exports de présentation.

Dépendances identiques au générateur d’architecture, python-pptx, cairosvg et Pillow.
Exécuter avec python modélisation/generer_chiffrage.py.
"""
from pathlib import Path
from html import escape
import zipfile
import xml.etree.ElementTree as ET

import cairosvg
from PIL import ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent
W, H = 1600, 900
NIGHT, BLUE, ORANGE, TEAL, YELLOW = '111A31', '2B4FFF', 'FF5A1F', '00B7A7', 'FFD42A'
CHALK, WHITE, MUTED, BORDER = 'FAFAF6', 'FFFFFF', '626A7C', 'E1E4EB'
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(16), Inches(9)
slide = prs.slides.add_slide(prs.slide_layouts[6])
slide.background.fill.solid()
slide.background.fill.fore_color.rgb = RGBColor.from_string(CHALK)
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">', f'<rect width="{W}" height="{H}" fill="#{CHALK}"/>']

def unit(v):
    return Inches(v / 100)

def box(x, y, w, h, color, radius=18, stroke=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
                                   unit(x), unit(y), unit(w), unit(h))
    if radius:
        shape.adjustments[0] = min(radius / min(w, h), .5)
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor.from_string(color)
    if stroke:
        shape.line.color.rgb = RGBColor.from_string(stroke)
        shape.line.width = Pt(.7)
    else:
        shape.line.fill.background()
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="#{color}" stroke="#{stroke or color}"/>')
    return shape

def text(x, y, content, size=22, color=NIGHT, bold=False, w=600):
    font = ImageFont.truetype(f'/usr/share/fonts/truetype/ubuntu/Ubuntu-{"B" if bold else "R"}.ttf', size)
    assert font.getlength(content) <= w, (content, font.getlength(content), w)
    h = size * 1.4
    assert x >= 0 and y >= 0 and x + w <= W and y + h <= H
    frame = slide.shapes.add_textbox(unit(x), unit(y), unit(w), unit(h)).text_frame
    frame.word_wrap = False
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    paragraph = frame.paragraphs[0]
    paragraph.space_before = paragraph.space_after = Pt(0)
    paragraph.font.name = 'Ubuntu'
    paragraph.font.size = Pt(size * .72)
    paragraph.font.bold = bold
    paragraph.font.color.rgb = RGBColor.from_string(color)
    paragraph.text = content
    svg.append(f'<text x="{x}" y="{y + size * .96}" fill="#{color}" font-family="Ubuntu, sans-serif" font-size="{size}" font-weight="{700 if bold else 400}">{escape(content)}</text>')

# Titre et périmètre du scénario.
text(64, 34, 'RIVÉO / ECOLOCAL', 22, BLUE, True, 1000)
text(64, 78, 'Quel budget pour lancer le pilote ?', 51, NIGHT, True, 1480)
text(66, 145, 'Android  ·  1 000 utilisateurs actifs mensuels  ·  Première année', 26, MUTED, w=1450)

# Les trois postes sont exprimés sur la même durée et s’additionnent au total.
rows = [
    (222, '01', 'PRÉPARATION INITIALE', '21–42 k€', 'Finaliser le POC et mettre en service',
     '35–70 jours de travail valorisés à 600 €/jour', BLUE, 'EDF0FF'),
    (390, '02', 'EXPLOITATION SUR 12 MOIS', '9,6 k€', '800 €/mois pour faire fonctionner le service',
     '200 € de services techniques + 600 € de maintenance', TEAL, 'E0F4EF'),
    (558, '03', 'ENVELOPPE DE BONS SUR 12 MOIS', '12 k€', '1 000 €/mois de bons financés',
     'Hypothèse : 200 personnes × un bon de 5 € par mois', ORANGE, 'FFF0E8'),
]
for y, number, label, amount, description, detail, accent, tint in rows:
    box(64, y, 964, 148, WHITE, stroke=BORDER)
    box(64, y, 8, 148, accent, radius=3)
    box(88, y + 22, 42, 34, tint, radius=8)
    text(97, y + 26, number, 19, accent, True, 28)
    text(145, y + 26, label, 19, MUTED, True, 840)
    text(90, y + 69, amount, 47, accent, True, 285)
    text(390, y + 71, description, 23, NIGHT, True, 610)
    text(390, y + 108, detail, 21, MUTED, w=610)

# Total annuel dominant.
box(1060, 222, 476, 484, NIGHT, radius=24)
text(1092, 252, 'BUDGET DE PREMIÈRE ANNÉE', 23, WHITE, True, 420)
text(1092, 325, '43–64 k€', 73, YELLOW, True, 420)
text(1094, 420, 'Enveloppe indicative HT', 26, WHITE, w=410)
box(1092, 472, 412, 2, '35405B', radius=0)
text(1094, 502, 'Dont 21,6 k€ / an', 31, WHITE, True, 410)
text(1094, 547, 'd’exploitation et de bons', 25, 'C9D0E0', w=410)
box(1092, 610, 412, 56, YELLOW, radius=12)
text(1111, 626, 'Bons financés intégralement', 22, NIGHT, True, 378)

# Hypothèses et exclusions visibles pour ne pas présenter un devis ferme.
text(66, 745, 'À préciser avec le réseau de transport', 23, NIGHT, True, 1450)
text(66, 782, 'Accès aux validations et intégration transport exclus, ainsi que l’iOS, la communication et l’animation partenaires.',
     21, MUTED, w=1470)
text(66, 832, 'Estimation de cadrage · 17 décembre 2026 · Sources et détail des hypothèses dans les notes', 18, MUTED, w=1470)

assert 35 * 600 == 21000 and 70 * 600 == 42000
assert (200 + 600) * 12 == 9600
assert 1000 * .20 * 5 * 12 == 12000
assert (21000 + 9600 + 12000, 42000 + 9600 + 12000) == (42600, 63600)

slide.notes_slide.notes_text_frame.text = '''Estimation de cadrage du 17 décembre 2026. Scénario illustratif et non devis fournisseur.
Périmètre retenu pour cette slide : pilote Android, 1 000 utilisateurs actifs mensuels, 12 mois. Hébergement backend et données applicatives en France ou dans l’UE. Les tarifs en dollars ne sont pas assimilés à des prix en euros.

Calcul du budget initial : finalisation du POC vers un pilote réel, 30–60 jours × 600 € = 18 000–36 000 €, puis mise en service technique, 5–10 jours × 600 € = 3 000–6 000 €. Total 21 000–42 000 €. Comptes, flux de données, règles côté serveur, validation, points, bons simples et administration minimale sont à prévoir selon ce qui est déjà livré par l’équipe. Ne pas compter deux fois les développements déjà réalisés. Si l’application et le backend sont déjà prêts, le déploiement technique seul est estimé à 3 000–6 000 €.

Services techniques du pilote : enveloppe 100–300 €/mois, hypothèse centrale 200 €. API, collecte périodique, PostgreSQL, stockage, sauvegardes, fournisseur cartographique, courriels et supervision. Maintenance centrale, une journée par mois valorisée à 600 €, sans astreinte permanente. Total 800 €/mois × 12 = 9 600 €/an. La maintenance internalisée reste une charge de personnel.

Bons : exemple de financement intégral, 1 000 actifs × 20 % convertissant un bon de 5 € chaque mois = 1 000 €/mois = 12 000 €/an. Hypothèse budgétaire, aucune conversion point/euro n’a été décidée. La valeur des bons dépend des conversions et de la participation financière des commerçants et de la collectivité. L’expression HT concerne les prestations et services estimés, la fiscalité des bons n’a pas été modélisée.

Total première année : 21 000–42 000 + 9 600 + 12 000 = 42 600–63 600 €, arrondi à 43–64 k€. La préparation initiale est ponctuelle. Le récurrent du scénario atteint 21 600 €/an avec bons.

Exclusions : accès aux validations, convention et intégration spécifiques au transport, version iOS, communication, assistance aux citoyens et animation des partenaires. Les exigences institutionnelles encore inconnues, les évolutions majeures et une expertise de sécurité indépendante ne sont pas chiffrées. Il faudra mesurer la charge réelle et les pics lors des événements. Le POC courant utilise des données locales et accepte des QR et tags NFC quelconques.

Document détaillé : dev/docs/estimation-deploiement.md.
Repères fournisseurs consultés pour l’estimation :
https://www.scaleway.com/en/pricing/virtual-instances/
https://www.scaleway.com/en/pricing/managed-databases/
https://www.maptiler.com/cloud/pricing/
https://operations.osmfoundation.org/policies/tiles/
https://support.google.com/googleplay/android-developer/answer/6112435?hl=en
https://developer.apple.com/programs/whats-included/
'''
prs.core_properties.title = 'RIVÉO — Budget du pilote'
prs.core_properties.subject = 'Estimation de déploiement et exploitation sur un an'
prs.core_properties.author = 'ECOLOCAL'
prs.save(OUT / 'chiffrage_riveo.pptx')
svg.append('</svg>')
source = '\n'.join(svg).encode()
(OUT / 'chiffrage_riveo.svg').write_bytes(source)
cairosvg.svg2png(bytestring=source, write_to=str(OUT / 'chiffrage_riveo.png'), output_width=2400, output_height=1350)
cairosvg.svg2pdf(bytestring=source, write_to=str(OUT / 'chiffrage_riveo.pdf'))

with zipfile.ZipFile(OUT / 'chiffrage_riveo.pptx') as archive:
    assert archive.testzip() is None
    slides = [p for p in archive.namelist() if p.startswith('ppt/slides/slide') and p.endswith('.xml')]
    assert len(slides) == 1
    for member in archive.namelist():
        if member.endswith('.xml'):
            ET.fromstring(archive.read(member))
for shape in slide.shapes:
    assert shape.left >= 0 and shape.top >= 0
    assert shape.left + shape.width <= prs.slide_width
    assert shape.top + shape.height <= prs.slide_height
print(f'Une slide validée, {len(slide.shapes)} éléments éditables. PPTX, PDF, PNG et SVG dans {OUT}.')
