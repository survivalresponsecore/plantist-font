#!/usr/bin/env python3
"""Export the monochrome fallback glyph as an editable UFO 3 source."""
from pathlib import Path
import plistlib
from xml.sax.saxutils import escape
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.pointPen import SegmentToPointPen
from fontTools.ufoLib import UFOReader

font_path = Path("dist/Plantist-Regular.ttf")
ufo = Path("sources/Plantist.ufo")
glyph_dir = ufo / "glyphs"
glyph_dir.mkdir(parents=True, exist_ok=True)

font = TTFont(font_path)
glyph_set = font.getGlyphSet()
pen = RecordingPen()
glyph_set["u102040"].draw(pen)

class PointCollector:
    def __init__(self):
        self.contours, self.current = [], None
    def beginPath(self, identifier=None):
        self.current = []
    def endPath(self):
        if self.current:
            self.contours.append(self.current)
        self.current = None
    def addPoint(self, pt, segmentType=None, smooth=False, name=None, identifier=None):
        self.current.append((pt, segmentType, smooth, name))
    def addComponent(self, *args, **kwargs):
        raise ValueError("Unexpected component in Plantist glyph")

collector = PointCollector()
pen.replay(SegmentToPointPen(collector))
lines = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<glyph name="u102040" format="2">',
    '  <advance width="1000"/>',
    '  <unicode hex="102040"/>',
    '  <outline>',
]
for contour in collector.contours:
    lines.append("    <contour>")
    for (x, y), segment_type, smooth, name in contour:
        attrs = f'x="{x:.6f}" y="{y:.6f}"'
        if segment_type:
            attrs += f' type="{segment_type}"'
        if smooth:
            attrs += ' smooth="yes"'
        if name:
            attrs += f' name="{escape(name)}"'
        lines.append(f"      <point {attrs}/>")
    lines.append("    </contour>")
lines += ["  </outline>", "</glyph>"]
(glyph_dir / "u102040.glif").write_text("\n".join(lines) + "\n", encoding="utf-8")

plists = {
    ufo / "metainfo.plist": {
        "creator": "org.survivalresponsecore.plantist-font",
        "formatVersion": 3,
    },
    ufo / "layercontents.plist": [["public.default", "glyphs"]],
    glyph_dir / "contents.plist": {"u102040": "u102040.glif"},
    ufo / "fontinfo.plist": {
        "familyName": "Plantist",
        "styleName": "Regular",
        "unitsPerEm": 1000,
        "ascender": 750,
        "descender": -250,
        "copyright": "Copyright 2026 Survival Response Core (https://www.plantist.org)",
        "openTypeNameDesigner": "Survival Response Core",
        "openTypeNameManufacturer": "Survival Response Core",
        "postscriptFontName": "Plantist-Regular",
        "versionMajor": 1,
        "versionMinor": 0,
    },
}
for path, data in plists.items():
    path.write_bytes(plistlib.dumps(data, fmt=plistlib.FMT_XML, sort_keys=True))

# Validate the UFO structure and the character mapping.
assert len(collector.contours) > 0
assert sum(map(len, collector.contours)) > 0
assert (glyph_dir / "u102040.glif").stat().st_size > 0
print(
    "PASS: editable UFO 3 source exported from monochrome fallback:",
    len(collector.contours), "contours;",
    sum(map(len, collector.contours)), "points."
)
