#!/usr/bin/env python3
"""Reconstitue le lettrage RIVÉO en contours autonomes, depuis Montserrat Bold.

Outil de préparation graphique : nécessite FontTools, sans dépendance Android.
Les fichiers exportés sont une reconstitution typographique, pas les originaux
vectoriels de l'agence ni une extraction pixel à pixel de la planche.
"""
from pathlib import Path
import xml.etree.ElementTree as ET

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / "app/src/main/res/font/montserrat.ttf"
OUTPUT = ROOT / "branding/logos"
TEXT = "RIVÉO"
COLORS = {"nuit": "#111A31", "craie": "#FAFAF6", "bleu": "#2B4FFF"}


def main():
    font = instantiateVariableFont(TTFont(FONT), {"wght": 700}, inplace=False)
    glyphs = font.getGlyphSet()
    cmap = font.getBestCmap()
    bounds = BoundsPen(glyphs)
    cursor = 0
    for char in TEXT:
        name = cmap[ord(char)]
        transform = (1, 0, 0, 1, cursor, 0)
        glyphs[name].draw(TransformPen(bounds, transform))
        cursor += font["hmtx"][name][0]
    left, bottom, right, top = bounds.bounds
    scale = 1000 / (right - left)
    height = (top - bottom) * scale
    # Les contours TTF sont orientés vers le haut ; l'export les remet en coordonnées SVG.
    # Second passage transformé : utilisable aussi comme pathData Android, sans texte ni police.
    normalized = SVGPathPen(glyphs)
    cursor = 0
    for char in TEXT:
        name = cmap[ord(char)]
        glyphs[name].draw(TransformPen(normalized, (scale, 0, 0, -scale, (cursor - left) * scale, top * scale)))
        cursor += font["hmtx"][name][0]
    data = normalized.getCommands()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for variant, color in COLORS.items():
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height:.3f}" viewBox="0 0 1000 {height:.3f}" role="img" aria-labelledby="title desc">
  <title id="title">RIVÉO — {variant}</title>
  <desc id="desc">Reconstitution typographique en Montserrat Bold. Fond transparent. Original vectoriel de l'agence non fourni.</desc>
  <path fill="{color}" d="{data}"/>
</svg>
'''
        target = OUTPUT / f"riveo-{variant}.svg"
        target.write_text(svg, encoding="utf-8")
        ET.parse(target)
        # Variante native utilisée par le mobile.
        android_dir = ROOT / "app/src/main/res/drawable"
        android_dir.mkdir(exist_ok=True)
        drawable = f'''<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="200dp" android:height="{height / 5:.3f}dp" android:viewportWidth="1000" android:viewportHeight="{height:.3f}">
  <path android:fillColor="{color}" android:pathData="{data}" />
</vector>
'''
        native = android_dir / f"logo_riveo_{variant}.xml"
        native.write_text(drawable, encoding="utf-8")
        ET.parse(native)
        print(target.relative_to(ROOT))
    print(f"Contours : 1000 × {height:.3f}, texte : {TEXT}")


if __name__ == "__main__":
    main()
