#!/usr/bin/env python3
"""Build a Plantist SVG-in-OpenType test font without tracing or altering paths."""
from __future__ import annotations
import argparse
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables.S_V_G_ import SVGDocument

CODEPOINT = 0x102040
UPM = 1000
NS = "http://www.w3.org/2000/svg"

def build(source: Path, output: Path) -> None:
    ET.register_namespace("", NS)
    root = ET.parse(source).getroot()
    view = [float(x) for x in re.split(r"[\\s,]+", root.attrib["viewBox"].strip())]
    if len(view) != 4 or view[2] <= 0 or view[3] <= 0:
        raise ValueError("Invalid SVG viewBox")
    drawables = [e for e in list(root) if e.tag.rsplit("}", 1)[-1] in ("path", "circle")]
    if len(drawables) != 127:
        raise ValueError(f"Expected 127 drawable source elements, found {len(drawables)}")
    first = drawables[0]
    if first.tag.rsplit("}", 1)[-1] != "path" or first.attrib.get("fill", "").lower() not in ("#fff", "#ffffff", "white"):
        raise ValueError("First drawable is not the known white canvas background")

    # Keep every original path, circle, fill, transform and paint-order position.
    # Exclude only the full-canvas white background rectangle.
    inherited = {k: root.attrib[k] for k in ("fill-rule", "clip-rule", "stroke-linejoin", "stroke-miterlimit") if k in root.attrib}
    inherited["transform"] = f"scale({UPM / max(view[2], view[3]):.15f})"
    group = ET.Element(f"{{{NS}}}g", inherited)
    for element in drawables[1:]:
        group.append(element)
    svg_root = ET.Element(f"{{{NS}}}svg", {"viewBox": f"0 0 {UPM} {UPM}", "version": "1.1"})
    svg_root.append(group)
    svg_doc = ET.tostring(svg_root, encoding="unicode")

    fb = FontBuilder(UPM, isTTF=True)
    order = [".notdef", "space", "u102040"]
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap({0x20: "space", CODEPOINT: "u102040"})
    empty = TTGlyphPen(None).glyph()
    fb.setupGlyf({".notdef": empty, "space": TTGlyphPen(None).glyph(), "u102040": TTGlyphPen(None).glyph()})
    fb.setupHorizontalMetrics({g: (UPM, 0) for g in order})
    fb.setupHorizontalHeader(ascent=UPM, descent=0)
    fb.setupNameTable({
        "familyName": "Plantist SVG", "styleName": "Regular",
        "uniqueFontIdentifier": "Plantist SVG-in-OpenType 1.0",
        "fullName": "Plantist SVG", "psName": "Plantist-SVG",
        "version": "Version 1.000",
    })
    fb.setupOS2(sTypoAscender=UPM, sTypoDescender=0, sTypoLineGap=0,
                usWinAscent=UPM, usWinDescent=0, usWeightClass=400, usWidthClass=5)
    fb.setupPost()
    fb.setupMaxp()
    font = fb.font
    svg_table = newTable("SVG ")
    glyph_id = font.getGlyphID("u102040")
    svg_table.docList = [SVGDocument(svg_doc, glyph_id, glyph_id, False)]
    font["SVG "] = svg_table
    output.parent.mkdir(parents=True, exist_ok=True)
    font.save(output)

    check = TTFont(output)
    cmap = {cp: name for table in check["cmap"].tables for cp, name in table.cmap.items()}
    assert cmap.get(CODEPOINT) == "u102040"
    assert "SVG " in check and "COLR" not in check
    assert len(check["SVG "].docList) == 1
    assert check["SVG "].docList[0].data == svg_doc
    print(f"PASS: {output}; U+{CODEPOINT:06X}; exact source SVG embedded; {len(drawables)-1} artwork elements.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--svg", default="plantist.svg")
    parser.add_argument("--output", default="dist/Plantist-SVG.ttf")
    args = parser.parse_args()
    build(Path(args.svg), Path(args.output))
