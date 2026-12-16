# Plantist

Plantist is a specialist single-character font for the Plantist Sign, mapped in this implementation to U+102040 (Supplementary Private Use Area-B).

## Google Fonts submission build

The distribution font is **COLRv0**:

- `fonts/ttf/Plantist.ttf`
- `fonts/web/Plantist.woff2`

This is the primary submission build. It uses the original 126 ordered vector layers and 93 exact source colours. The font also retains the monochrome TrueType outline fallback derived from the dedicated halftone artwork. The distribution build sets `fsType=0` (Installable Embedding), leaves the optional vendor ID blank, and identifies the SIL Open Font License 1.1 in OpenType license metadata. Twenty-one collapsed zero-area contours are removed from the monochrome fallback outline during generation; the color layers and palette are generated from the unchanged original artwork.

COLRv0 is explicitly supported by the Google Fonts color-font specification. It does not require an SVG table. The build workflow also generates and tests a COLRv1 version against the original SVG, but that version is retained as a diagnostic/build artifact and is not included in the distribution font directory.

## Project authorship and metadata

Project author and font designer: Survival Response Core  
Manufacturer: Survival Response Core  
Project: https://www.plantist.org  
Character: U+102040 (Supplementary Private Use Area-B)

## Source files

- `plantist.svg`: original full-colour vector artwork and source for the colour layers.
- `plantist-halftone.svg`: monochrome halftone artwork used to construct the outline fallback.
- `scripts/build_font.py`: reproducible font build for COLRv0, COLRv1, CPAL and OpenType-SVG.
- `sources/Plantist.ufo`: editable UFO 3 source for the monochrome outline glyph and its font metrics. The UFO is exported from the generated fallback outline by `scripts/export_ufo.py`.

The UFO format represents the editable monochrome outline. The layered colour artwork and colour-font tables are represented by the original SVG source and the reproducible Python build process; UFO does not encode the colour paint structures.

## Licensing

The font software, including generated font files, editable UFO source, build scripts and accompanying font-production documentation, is licensed under the SIL Open Font License 1.1. See [OFL.txt](OFL.txt).

The original symbol artwork is separately dedicated to the public domain under CC0 1.0 Universal. The existing [LICENSE](LICENSE) applies to that artwork. The CC0 dedication of the artwork is not replaced by the OFL licensing of the font software.

## Build and validation

The GitHub Actions workflow builds both COLRv0 and COLRv1 from the same original SVG artwork. It checks the COLR/CPAL tables, verifies the monochrome halftone fallback, and compares both colour-font renders with the original SVG in Chromium at 16 sizes from 10 to 512 pixels.

The COLRv0 build is installed as `Plantist.ttf` and `Plantist.woff2` in the distribution directories. The COLRv1 build is retained in the workflow artifact for diagnostics, not as an alternative distribution font.

The font intentionally contains the space character and the Plantist Sign only. It is a specialist symbol font, not a general-purpose text family, and does not claim Latin Core coverage. A Google Fonts submission will therefore require an explicit exception to the standard glyph-set requirement.
