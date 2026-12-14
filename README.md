# Plantist

Plantist is a specialist single-character font for the Plantist Sign, mapped in this implementation to U+102040 (Supplementary Private Use Area-B).

## Font implementation

The primary generated font includes:
- OpenType COLRv1 colour glyph data and CPAL palette data.
- An equivalent OpenType SVG glyph representation.
- A monochrome TrueType outline fallback derived from the dedicated halftone artwork.

A separate COLRv0 compatibility font is also generated:
- It uses the same 126 ordered vector layers and 93 exact source colours.
- It uses the same glyph outlines and metrics as the COLRv1 font.
- It is intended for older colour-font engines that support COLRv0 but not COLRv1.
- It retains the monochrome halftone outline fallback.

The COLRv0 font is a separate file because the COLR table version is selected for the font as a whole. The COLRv1 font remains the primary modern build and includes the equivalent SVG table required for static COLRv1 submissions to Google Fonts.

## Project authorship and metadata

Project author and font designer: Survival Response Core  
Manufacturer: Survival Response Core  
Project: https://www.plantist.org  
Character: U+102040 (Supplementary Private Use Area-B)

## Source files

- `plantist.svg`: original full-colour vector artwork and source for the colour layers.
- `plantist-halftone.svg`: monochrome halftone artwork used to construct the outline fallback.
- `scripts/build_font.py`: reproducible font build for COLRv1, COLRv0, CPAL and OpenType-SVG.
- `sources/Plantist.ufo`: editable UFO 3 source for the monochrome outline glyph and its font metrics. The UFO is exported from the generated fallback outline by `scripts/export_ufo.py`.

The UFO format represents the editable monochrome outline. The layered colour artwork and colour-font tables remain represented by the original SVG source and the reproducible Python build process; UFO does not encode the COLRv1 or OpenType-SVG paint structures.

## Licensing

The font software, including generated font files, editable UFO source, build scripts and accompanying font-production documentation, is licensed under the SIL Open Font License 1.1. See [OFL.txt](OFL.txt).

The original symbol artwork is separately dedicated to the public domain under CC0 1.0 Universal. The existing [LICENSE](LICENSE) applies to that artwork. The CC0 dedication of the artwork is not replaced by the OFL licensing of the font software.

## Distribution files

Primary COLRv1 build:
- `fonts/ttf/Plantist-Regular.ttf`
- `fonts/web/Plantist-Regular.woff2`

COLRv0 compatibility build:
- `fonts/ttf/Plantist-COLRv0-Regular.ttf`
- `fonts/web/Plantist-COLRv0-Regular.woff2`

Both variants are generated and validated by the GitHub Actions build workflow. The workflow compares both colour-font renders against the original SVG at 16 sizes from 10 to 512 pixels. The font intentionally contains the space character and the Plantist Sign only. It is not a general-purpose text family and does not claim Latin Core coverage.
