#!/usr/bin/env python3
"""Build the Plantist symbol as a static COLRv1 + SVG OpenType font."""
from __future__ import annotations
import argparse
from array import array
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.misc.transform import Transform
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables.S_V_G_ import SVGDocument
from fontTools.colorLib.builder import buildCOLR, buildCPAL

CODEPOINT = 0x102040
UPM = 1000
NS = "http://www.w3.org/2000/svg"
KAPPA = 0.5522847498307936

def mm(A, B):
    a,b,c,d,e,f=A; g,h,i,j,k,l=B
    return (a*g+c*h, b*g+d*h, a*i+c*j, b*i+d*j, a*k+c*l+e, b*k+d*l+f)

def svg_transform(value):
    result=(1,0,0,1,0,0)
    for name,args in re.findall(r"([A-Za-z]+)\s*\(([^)]*)\)", value or ""):
        v=[float(x) for x in re.findall(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?",args)]
        n=name.lower()
        if n=="matrix" and len(v)==6: m=tuple(v)
        elif n=="translate" and len(v) in (1,2): m=(1,0,0,1,v[0],v[1] if len(v)>1 else 0)
        elif n=="scale" and len(v) in (1,2): m=(v[0],0,0,v[1] if len(v)>1 else v[0],0,0)
        elif n=="rotate" and len(v) in (1,3):
            angle=math.radians(v[0]); co=math.cos(angle); si=math.sin(angle)
            r=(co,si,-si,co,0,0)
            if len(v)==3:
                cx,cy=v[1:]; m=mm(mm((1,0,0,1,cx,cy),r),(1,0,0,1,-cx,-cy))
            else: m=r
        elif n=="skewx" and len(v)==1: m=(1,0,math.tan(math.radians(v[0])),1,0,0)
        elif n=="skewy" and len(v)==1: m=(1,math.tan(math.radians(v[0])),0,1,0,0)
        else: raise ValueError(f"Unsupported SVG transform: {name}({args})")
        result=mm(result,m)
    return result

def parse_color(value):
    value=(value or "").strip().lower()
    if value.startswith("#"):
        h=value[1:]
        if len(h)==3: h="".join(c*2 for c in h)
        if len(h)==6: return tuple(int(h[i:i+2],16) for i in (0,2,4))
    m=re.fullmatch(r"rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)",value)
    if m: return tuple(int(x) for x in m.groups())
    named={"red":(255,0,0),"white":(255,255,255),"black":(0,0,0)}
    if value in named: return named[value]
    raise ValueError(f"Unsupported fill color: {value!r}")

def draw_element(element, pen, global_transform):
    local=svg_transform(element.attrib.get("transform",""))
    transform=mm(global_transform,local)
    transformed=Cu2QuPen(TransformPen(pen,Transform(*transform)),max_err=0.5,reverse_direction=False)
    tag=element.tag.rsplit("}",1)[-1]
    if tag=="path":
        parse_path(element.attrib["d"],transformed)
    elif tag=="circle":
        cx=float(element.attrib.get("cx",0)); cy=float(element.attrib.get("cy",0)); r=float(element.attrib["r"])
        k=r*KAPPA
        transformed.moveTo((cx+r,cy))
        transformed.curveTo((cx+r,cy+k),(cx+k,cy+r),(cx,cy+r))
        transformed.curveTo((cx-k,cy+r),(cx-r,cy+k),(cx-r,cy))
        transformed.curveTo((cx-r,cy-k),(cx-k,cy-r),(cx,cy-r))
        transformed.curveTo((cx+k,cy-r),(cx+r,cy-k),(cx+r,cy))
        transformed.closePath()
    else:
        raise ValueError(f"Unsupported SVG element: {tag}")

def remove_degenerate_contours(glyph):
    """Remove collapsed zero-area contours from a simple TrueType glyph.

    Only contours with zero signed area AND a zero-width or zero-height
    bounding box are removed. This targets collapsed line/point remnants
    without discarding potentially intentional self-intersecting contours.
    """
    coords = glyph.coordinates
    flags = glyph.flags
    kept_coords = []
    kept_flags = []
    kept_ends = []
    start = 0
    removed = 0
    for end in glyph.endPtsOfContours:
        contour = coords[start:end + 1]
        xs = [point[0] for point in contour]
        ys = [point[1] for point in contour]
        area2 = sum(
            contour[i][0] * contour[(i + 1) % len(contour)][1]
            - contour[(i + 1) % len(contour)][0] * contour[i][1]
            for i in range(len(contour))
        ) if contour else 0
        collapsed = (
            area2 == 0
            and (max(xs) == min(xs) or max(ys) == min(ys))
        ) if contour else True
        if collapsed:
            removed += 1
        else:
            kept_coords.extend(contour)
            kept_flags.extend(flags[start:end + 1])
            kept_ends.append(len(kept_coords) - 1)
        start = end + 1
    glyph.coordinates = type(coords)(kept_coords)
    glyph.flags = array("B", kept_flags)
    glyph.endPtsOfContours = kept_ends
    glyph.numberOfContours = len(kept_ends)
    return removed


def build(source: Path, output: Path, fallback_source: Path, preview: Path | None=None, output_colrv0: Path | None=None):
    ET.register_namespace("",NS)
    root=ET.parse(source).getroot()
    view=[float(x) for x in re.split(r"[\s,]+",root.attrib["viewBox"].strip())]
    if len(view)!=4 or view[2]<=0 or view[3]<=0:
        raise ValueError("Invalid source viewBox")
    elements=[e for e in list(root) if e.tag.rsplit("}",1)[-1] in ("path","circle")]
    if len(elements)!=127:
        raise ValueError(f"Expected 127 drawable source elements, found {len(elements)}")
    first=elements[0]
    if first.tag.rsplit("}",1)[-1]!="path" or first.attrib.get("fill","").lower() not in ("#fff","#ffffff","white"):
        raise ValueError("Refusing to remove an unrecognized background element")
    artwork=elements[1:]
    scale=UPM/max(view[2],view[3])
    # Center the symbol in a lowercase ascender-to-descender span: +750 above baseline, -250 below.
    # The original artwork center is shifted from y=500 to y=250 font units.
    global_transform=(scale,0,0,-scale,-view[0]*scale,(view[1]+view[3])*scale-250)

    # Each source element becomes one independent monochrome outline glyph.
    # COLR layers reference those outlines in original SVG paint order.
    layer_names=[]
    layer_glyphs={}
    colors=[]
    color_to_index={}
    for index,element in enumerate(artwork):
        name=f"layer{index:03d}"
        layer_names.append(name)
        pen=TTGlyphPen(None)
        draw_element(element,pen,global_transform)
        layer_glyphs[name]=pen.glyph()
        color=parse_color(element.attrib.get("fill","#000000"))
        if color not in color_to_index:
            color_to_index[color]=len(colors)
            colors.append(color)
    fallback_root=ET.parse(fallback_source).getroot()
    fallback_view=[float(x) for x in re.split(r"[\s,]+",fallback_root.attrib["viewBox"].strip())]
    if len(fallback_view)!=4 or fallback_view[2]<=0 or fallback_view[3]<=0:
        raise ValueError("Invalid halftone fallback viewBox")
    fallback_paths=[e for e in fallback_root.iter() if e.tag.rsplit("}",1)[-1]=="path"]
    if len(fallback_paths)!=1:
        raise ValueError(f"Expected one compound halftone path, found {len(fallback_paths)}")
    fallback_scale=UPM/max(fallback_view[2],fallback_view[3])
    fallback_transform=(fallback_scale,0,0,-fallback_scale,
                        -fallback_view[0]*fallback_scale,
                        (fallback_view[1]+fallback_view[3])*fallback_scale-250)
    fallback_pen=TTGlyphPen(None)
    draw_element(fallback_paths[0],fallback_pen,fallback_transform)
    fallback=fallback_pen.glyph()
    removed_fallback_contours=remove_degenerate_contours(fallback)
    print(f"Removed {removed_fallback_contours} collapsed zero-area fallback contours.")

    order=[".notdef","space","u102040"]+layer_names
    glyphs={".notdef":TTGlyphPen(None).glyph(),"space":TTGlyphPen(None).glyph(),
            "u102040":fallback,**layer_glyphs}
    fb=FontBuilder(UPM,isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap({0x20:"space",CODEPOINT:"u102040"})
    fb.setupGlyf(glyphs)
    # TrueType side bearings must equal each outline xMin.
    # Zero LSB misaligns COLR PaintGlyph layers relative to their outlines.
    fb.setupHorizontalMetrics({g:(UPM,getattr(glyphs[g],"xMin",0)) for g in order})
    fb.setupHorizontalHeader(ascent=750,descent=-250)
    fb.setupNameTable({
        "familyName":"Plantist COLRv1","styleName":"Regular",
        "uniqueFontIdentifier":"Plantist Regular 1.000",
        "fullName":"Plantist Regular","psName":"Plantist-Regular",
        "version":"Version 1.000",
        "copyright":"Copyright 2026 Survival Response Core (https://www.plantist.org)",
        "manufacturer":"Survival Response Core",
        "designer":"Survival Response Core",
        "description":"A specialist single-character font for the Plantist Sign, U+102040.",
        "vendorURL":"https://www.plantist.org",
        "designerURL":"https://www.plantist.org",
    })
    fb.setupOS2(sTypoAscender=750,sTypoDescender=-250,sTypoLineGap=0,
                usWinAscent=750,usWinDescent=250,usWeightClass=400,usWidthClass=5)
    fb.setupPost()
    fb.setupMaxp()
    font=fb.font

    # COLRv1: ordered PaintGlyph/PaintSolid layers preserve SVG stacking.
    paints=[]
    for index,name in enumerate(layer_names):
        source_element=artwork[index]
        color=parse_color(source_element.attrib.get("fill","#000000"))
        paints.append({"Format":ot.PaintFormat.PaintGlyph,"Glyph":name,
                       "Paint":{"Format":ot.PaintFormat.PaintSolid,
                                "PaletteIndex":color_to_index[color],"Alpha":1.0}})
    root_paint={"Format":ot.PaintFormat.PaintColrLayers,"Layers":paints}
    font["COLR"]=buildCOLR({"u102040":root_paint},version=1,
                           glyphMap=font.getReverseGlyphMap())
    palette=[(r/255,g/255,b/255,1.0) for r,g,b in colors]
    font["CPAL"]=buildCPAL([palette])

    # Static Google Fonts COLRv1 submissions require an equivalent SVG table.
    # Keep original path data, per-element transforms, fills, and z-order.
    inherited={k:root.attrib[k] for k in
               ("fill-rule","clip-rule","stroke-linejoin","stroke-miterlimit") if k in root.attrib}
    group=ET.Element(f"{{{NS}}}g",{"id":"glyph2",
                                  "transform":f"matrix({scale:.15f} 0 0 {-scale:.15f} {-view[0]*scale:.15f} {(view[1]+view[3])*scale-250:.15f})",
                                  **inherited})
    for element in artwork:
        group.append(element)
    svg_root=ET.Element(f"{{{NS}}}svg",{"viewBox":f"0 0 {UPM} {UPM}","version":"1.1"})
    svg_root.append(group)
    svg_doc=ET.tostring(svg_root,encoding="unicode")
    svg_table=newTable("SVG ")
    gid=font.getGlyphID("u102040")
    svg_table.docList=[SVGDocument(svg_doc,gid,gid,False)]
    font["SVG "]=svg_table

    output.parent.mkdir(parents=True,exist_ok=True)
    font.save(output)
    check=TTFont(output)
    cmap={cp:name for table in check["cmap"].tables for cp,name in table.cmap.items()}
    assert cmap.get(CODEPOINT)=="u102040"
    assert check["COLR"].version==1 and "CPAL" in check and "SVG " in check
    assert check["glyf"]["u102040"].numberOfContours != 0
    assert check["SVG "].docList[0].data.find('id="glyph2"')>=0
    assert len(check["SVG "].docList)==1
    print(f"PASS: {output}; U+{CODEPOINT:06X}; COLRv1+CPAL+SVG; {len(layer_names)} ordered layers; {len(colors)} exact source colors; non-empty monochrome fallback.")

    # COLRv0 compatibility build: the artwork uses only ordered solid-color
    # layers, so no COLRv1-only paint operations are required. This separate
    # file supports older color-font engines while preserving the same vectors.
    if output_colrv0 is not None:
        legacy = TTFont(output)
        legacy_layers = [
            (name, color_to_index[parse_color(element.attrib.get("fill", "#000000"))])
            for name, element in zip(layer_names, artwork)
        ]
        legacy["COLR"] = buildCOLR(
            {"u102040": legacy_layers},
            version=0,
            glyphMap=legacy.getReverseGlyphMap(),
        )
        if "SVG " in legacy:
            del legacy["SVG "]
        legacy["name"].setName("Plantist", 1, 3, 1, 0x409)
        legacy["name"].setName("Plantist", 4, 3, 1, 0x409)
        legacy["name"].setName("Plantist", 6, 3, 1, 0x409)
        legacy["name"].setName("Plantist Regular 1.000", 3, 3, 1, 0x409)

        # Distribution metadata: unrestricted embedding, no asserted vendor
        # identity, and the actual font-software license (OFL 1.1).
        legacy["OS/2"].fsType = 0
        legacy["OS/2"].achVendID = "    "
        legacy["name"].setName(
            "This Font Software is licensed under the SIL Open Font License, Version 1.1. See OFL.txt for the complete license text.",
            13, 3, 1, 0x409,
        )
        legacy["name"].setName(
            "https://openfontlicense.org",
            14, 3, 1, 0x409,
        )

        output_colrv0.parent.mkdir(parents=True, exist_ok=True)
        legacy.save(output_colrv0)
        legacy_check = TTFont(output_colrv0)
        assert legacy_check["COLR"].version == 0 and "CPAL" in legacy_check
        assert "SVG " not in legacy_check
        assert legacy_check["glyf"]["u102040"].numberOfContours != 0
        assert legacy_check["OS/2"].fsType == 0
        assert legacy_check["OS/2"].achVendID.strip() == ""
        names = legacy_check["name"]
        assert names.getDebugName(13) and "Open Font License" in names.getDebugName(13)
        assert names.getDebugName(14) == "https://openfontlicense.org"
        assert len(legacy_check["glyf"]["u102040"].endPtsOfContours) == (
            legacy_check["glyf"]["u102040"].numberOfContours
        )
        print(f"PASS: {output_colrv0}; COLRv0+CPAL; {len(layer_names)} ordered vector layers; {len(colors)} exact source colors; fsType=0; blank vendor ID; OFL metadata; {removed_fallback_contours} collapsed fallback contours removed.")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--svg",default="plantist.svg")
    p.add_argument("--fallback-svg",default="plantist-halftone.svg")
    p.add_argument("--output",default="dist/Plantist-Regular.ttf")
    p.add_argument("--output-colrv0",default=None,
                   help="Optional separate COLRv0 compatibility font output")
    args=p.parse_args()
    build(Path(args.svg),Path(args.output),Path(args.fallback_svg),
          output_colrv0=Path(args.output_colrv0) if args.output_colrv0 else None)
