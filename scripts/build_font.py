#!/usr/bin/env python3
"""Build the Plantist color glyph from the authoritative plantist.svg artwork.

The SVG is converted element-by-element. Each original filled element becomes
one monochrome outline glyph; COLR v0 layers those outlines in SVG paint order.
SVG transforms and the SVG viewBox are applied before outlines enter the font.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path as FilePath

import pathops
from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.fontBuilder import FontBuilder
from fontTools.misc.transform import Transform
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont


GLYPH_CODEPOINT = 0x102040
FAMILY_NAME = "Plantist"
UNITS_PER_EM = 1000
SVG_NS = "{http://www.w3.org/2000/svg}"
TRANSFORM_RE = re.compile(r"([A-Za-z]+)\s*\(([^)]*)\)")
NUMBER_RE = re.compile(r"[-+]?(?:\d*\.)?\d+(?:[eE][-+]?\d+)?")


def multiply(a: Transform, b: Transform) -> Transform:
    """Return a*b using SVG's affine matrix convention."""
    aa, ab, ac, ad, ae, af = a
    ba, bb, bc, bd, be, bf = b
    return Transform(
        aa * ba + ac * bb,
        ab * ba + ad * bb,
        aa * bc + ac * bd,
        ab * bc + ad * bd,
        aa * be + ac * bf + ae,
        ab * be + ad * bf + af,
    )


def parse_svg_transform(value: str | None) -> Transform:
    result = Transform()
    if not value:
        return result

    consumed = ""
    for match in TRANSFORM_RE.finditer(value):
        consumed += match.group(0)
        name = match.group(1)
        values = [float(x) for x in NUMBER_RE.findall(match.group(2))]
        if name == "matrix" and len(values) == 6:
            op = Transform(*values)
        elif name == "translate" and len(values) in (1, 2):
            op = Transform(1, 0, 0, 1, values[0], values[1] if len(values) == 2 else 0)
        elif name == "scale" and len(values) in (1, 2):
            op = Transform(values[0], 0, 0, values[1] if len(values) == 2 else values[0], 0, 0)
        elif name == "rotate" and len(values) in (1, 3):
            angle = math.radians(values[0])
            c, s = math.cos(angle), math.sin(angle)
            rotation = Transform(c, s, -s, c, 0, 0)
            if len(values) == 3:
                cx, cy = values[1], values[2]
                op = multiply(multiply(Transform(1, 0, 0, 1, cx, cy), rotation),
                              Transform(1, 0, 0, 1, -cx, -cy))
            else:
                op = rotation
        elif name == "skewX" and len(values) == 1:
            op = Transform(1, 0, math.tan(math.radians(values[0])), 1, 0, 0)
        elif name == "skewY" and len(values) == 1:
            op = Transform(1, math.tan(math.radians(values[0])), 0, 1, 0, 0)
        else:
            raise ValueError(f"Unsupported or malformed SVG transform: {match.group(0)}")
        result = multiply(result, op)

    if re.sub(r"[\s,]+", "", consumed) != re.sub(r"[\s,]+", "", value):
        raise ValueError(f"Could not parse complete SVG transform: {value}")
    return result


def parse_color(value: str) -> tuple[int, int, int, int]:
    value = value.strip().lower()
    if value == "none":
        raise ValueError("Unfilled SVG elements are not supported in this source")
    if value == "white":
        return (255, 255, 255, 255)
    if value == "black":
        return (0, 0, 0, 255)
    if value.startswith("#"):
        h = value[1:]
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        if len(h) == 6:
            return tuple(bytes.fromhex(h)) + (255,)
        if len(h) == 8:
            return tuple(bytes.fromhex(h))
    raise ValueError(f"Unsupported SVG fill color: {value}")


def style_value(element: ET.Element, key: str, inherited: str | None = None) -> str | None:
    direct = element.attrib.get(key)
    if direct is not None:
        return direct
    style = element.attrib.get("style", "")
    for item in style.split(";"):
        if ":" in item:
            k, v = item.split(":", 1)
            if k.strip() == key:
                return v.strip()
    return inherited


def circle_as_path(element: ET.Element) -> str:
    cx = float(element.attrib.get("cx", 0))
    cy = float(element.attrib.get("cy", 0))
    r = float(element.attrib["r"])
    k = 0.5522847498307936 * r
    return (
        f"M {cx+r} {cy} "
        f"C {cx+r} {cy+k} {cx+k} {cy+r} {cx} {cy+r} "
        f"C {cx-k} {cy+r} {cx-r} {cy+k} {cx-r} {cy} "
        f"C {cx-r} {cy-k} {cx-k} {cy-r} {cx} {cy-r} "
        f"C {cx+k} {cy-r} {cx+r} {cy-k} {cx+r} {cy} Z"
    )


def build_glyph(element: ET.Element, view_transform: Transform, fill_rule: str, glyph_name: str):
    tag = element.tag.rsplit("}", 1)[-1]
    if tag == "path":
        d = element.attrib.get("d")
        if not d:
            raise ValueError(f"{glyph_name}: path has no d attribute")
    elif tag == "circle":
        d = circle_as_path(element)
    else:
        raise ValueError(f"{glyph_name}: unsupported SVG element {tag!r}")

    transform = multiply(view_transform, parse_svg_transform(element.attrib.get("transform")))
    path = pathops.Path()
    svg_pen = TransformPen(path.getPen(), transform)
    parse_path(d, svg_pen)

    rule = style_value(element, "fill-rule", fill_rule) or "nonzero"
    path.fillType = pathops.FillType.EVEN_ODD if rule.strip() == "evenodd" else pathops.FillType.WINDING
    # Simplification converts the SVG fill rule into correctly oriented,
    # non-overlapping contours suitable for TrueType's non-zero fill rule.
    bounds = path.bounds
    path = pathops.simplify(path, clockwise=True)
    pen = TTGlyphPen(None)
    path.draw(pen)
    glyph = pen.glyph()
    glyph.recalcBounds(None)
    return glyph, bounds


def build_font(svg_path: FilePath, output_path: FilePath) -> None:
    root = ET.parse(svg_path).getroot()
    view_box = [float(x) for x in re.split(r"[\s,]+", root.attrib["viewBox"].strip())]
    if len(view_box) != 4:
        raise ValueError("SVG viewBox must contain four numbers")
    vx, vy, vw, vh = view_box
    if vw <= 0 or vh <= 0:
        raise ValueError("SVG viewBox dimensions must be positive")

    scale = UNITS_PER_EM / max(vw, vh)
    drawn_w, drawn_h = vw * scale, vh * scale
    x_offset = (UNITS_PER_EM - drawn_w) / 2 - vx * scale
    y_offset = (UNITS_PER_EM - drawn_h) / 2 + (vy + vh) * scale
    view_transform = Transform(scale, 0, 0, -scale, x_offset, y_offset)

    inherited_rule = root.attrib.get("fill-rule", "nonzero")
    elements = [e for e in list(root) if e.tag.rsplit("}", 1)[-1] in ("path", "circle")]
    if not elements:
        raise ValueError("No supported filled paths found in SVG")

    glyph_order = [".notdef", "space", "u102040"]
    color_layers = []
    glyphs = {}
    metrics = {".notdef": (UNITS_PER_EM, 0), "space": (UNITS_PER_EM, 0), "u102040": (UNITS_PER_EM, 0)}

    empty_pen = TTGlyphPen(None)
    glyphs[".notdef"] = empty_pen.glyph()
    glyphs["space"] = TTGlyphPen(None).glyph()
    glyphs["u102040"] = TTGlyphPen(None).glyph()

    palette_colors: list[tuple[int, int, int, int]] = []
    palette_index: dict[tuple[int, int, int, int], int] = {}

    skipped_backgrounds = 0
    for index, element in enumerate(elements):
        fill = style_value(element, "fill", "black")
        if fill is None:
            fill = "black"
        rgba = parse_color(fill)

        layer_name = f"layer{index:03d}"
        glyph, source_bounds = build_glyph(element, view_transform, inherited_rule, layer_name)

        # A font glyph must have a transparent canvas. The supplied SVG begins
        # with a white rectangle whose transformed bounds equal the full
        # viewBox. Exclude only such full-canvas white backgrounds; preserve
        # all white details that occupy less than the complete canvas.
        if rgba == (255, 255, 255, 255) and source_bounds:
            xs = sorted((source_bounds[0], source_bounds[2]))
            ys = sorted((source_bounds[1], source_bounds[3]))
            tolerance = 1.5
            is_canvas_background = (
                abs(xs[0]) <= tolerance
                and abs(ys[0]) <= tolerance
                and abs(xs[1] - UNITS_PER_EM) <= tolerance
                and abs(ys[1] - UNITS_PER_EM) <= tolerance
            )
            if is_canvas_background:
                skipped_backgrounds += 1
                continue

        if rgba not in palette_index:
            palette_index[rgba] = len(palette_colors)
            palette_colors.append(rgba)

        glyphs[layer_name] = glyph
        metrics[layer_name] = (0, 0)
        glyph_order.append(layer_name)
        color_layers.append((layer_name, palette_index[rgba]))

    if skipped_backgrounds != 1:
        raise ValueError(
            f"Expected to identify exactly one full-canvas white background; "
            f"identified {skipped_backgrounds}. Review SVG before building."
        )

    fb = FontBuilder(UNITS_PER_EM, isTTF=True)
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap({0x20: "space", GLYPH_CODEPOINT: "u102040"})
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=1000, descent=0)
    fb.setupNameTable({
        "familyName": FAMILY_NAME,
        "styleName": "Regular",
        "uniqueFontIdentifier": "Plantist Regular 1.0",
        "fullName": "Plantist Regular",
        "psName": "Plantist-Regular",
        "version": "Version 1.000",
    })
    fb.setupOS2(
        sTypoAscender=1000, sTypoDescender=0, sTypoLineGap=0,
        usWinAscent=1000, usWinDescent=0,
        usWeightClass=400, usWidthClass=5,
    )
    fb.setupPost()
    fb.setupMaxp()

    font = fb.font
    font["COLR"] = buildCOLR({"u102040": color_layers}, version=0)
    cpal_palette = [
        (r / 255, g / 255, b / 255, a / 255)
        for r, g, b, a in palette_colors
    ]
    # Three named palette entries are supplied from the same faithful artwork
    # colors initially. They can be tuned after contrast review.
    font["CPAL"] = buildCPAL(
        [cpal_palette, cpal_palette, cpal_palette],
        paletteLabels=[
            {"en": "Original"},
            {"en": "Light background"},
            {"en": "Dark background"},
        ],
    )
    font["head"].created = font["head"].modified = 0
    font.save(output_path)

    # Reopen and validate the compiled result, not just the in-memory object.
    check = TTFont(output_path)
    cmap = {cp for table in check["cmap"].tables for cp in table.cmap}
    assert GLYPH_CODEPOINT in cmap, "U+102040 missing from cmap"
    assert check["COLR"].version == 0, "Output is not COLR version 0"
    assert "CPAL" in check, "CPAL table missing"
    assert len(check["COLR"].ColorLayers["u102040"]) == len(elements) - skipped_backgrounds
    print(
        f"Built {output_path}: U+{GLYPH_CODEPOINT:06X}, "
        f"{len(color_layers)} layers, {len(palette_colors)} colors, "
        f"{skipped_backgrounds} full-canvas background excluded, COLR v0."
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--svg", default="plantist.svg")
    parser.add_argument("--output", default="dist/Plantist.ttf")
    args = parser.parse_args()
    output = FilePath(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        build_font(FilePath(args.svg), output)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())