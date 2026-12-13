# Plantist

Plantist is a specialist single-character OpenType font for the Plantist Sign, encoded at U+102040.

The font includes:
- OpenType COLRv1 colour glyph data and CPAL palette data.
- An OpenType SVG glyph representation.
- A monochrome TrueType outline fallback derived from the dedicated halftone artwork.

## Project authorship and metadata

Project author and font designer: Survival Response Core  
Manufacturer: Survival Response Core  
Project: https://www.plantist.org  
Character: U+102040 (Private Use Area-A)

## Licensing

The font software, including generated font files, build scripts and accompanying font-production documentation, is licensed under the SIL Open Font License 1.1. See [OFL.txt](OFL.txt).

The original symbol artwork is separately dedicated to the public domain under CC0 1.0 Universal. The existing [LICENSE](LICENSE) file applies to that artwork. The CC0 artwork is not relicensed by the OFL.

## Source artwork

- `plantist.svg`: original full-colour symbol artwork.
- `plantist-halftone.svg`: monochrome halftone artwork used to construct the TrueType fallback outline.

## Build

The GitHub Actions workflow builds the TTF and WOFF2 files and tests the COLRv1, SVG and monochrome rendering paths.

The font is intentionally a single-symbol font. It does not claim Latin Core or general-purpose text coverage.
