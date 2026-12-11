# Bundled asset sources

Rebuild the Virtual Hard Drive utility with cc65 (the approved binary was built with Debian cc65 2.19-2), Make and patch:

```sh
python3 source/virtual-drive-companion/build.py --source source/companion-source --output /tmp/virtual-drive-companion.prg
cmp /tmp/virtual-drive-companion.prg Development/virtual-drive-companion.prg
```

Build the Workshop font from Damian Vila’s [BESCII Mono 2.0 WOFF2](https://github.com/damianvila/font-bescii/blob/a230fe2d3e4e0dd61c999b5b4bb8cf79dd9edc54/fonts/v2.0/Bescii-Mono.woff2). The upstream SHA-256 is `a5d39401a937b810fc63c003a661c8d250a02181ac5c9981e9a319f54c7dc4f8`. The generator uses fontTools with WOFF2 support and retains the upstream outlines for nonrectangular symbols.

```sh
python3 source/build-petscii-glyphs.py /path/to/upstream/Bescii-Mono.woff2 Development/fonts/Bescii-Mono.woff2
```

See [Attribution](../ATTRIBUTION.md) and the [bundled font license](../Development/fonts/BESCII-LICENCE.txt).

The project generator also draws basic geometric lines and blocks from explicit rectangle positions and creates character aliases. It takes the upstream font as its only asset input. PETSCII byte assignments are kept separately from glyph shapes. The prior ROM-matching bitmap definitions are excluded.
