# SPDX-License-Identifier: CC0-1.0
"""Add the Workshop's square-pixel PETSCII graphics to its bundled BESCII font."""

from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path

from fontTools.otlLib.builder import buildLookup, buildSingleSubstSubtable
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables


def blocks(*rectangles):
    """Draw rectangles in coordinates measured from the top-left of an 8×8 cell."""
    rows = [0] * 8
    for x, y, width, height in rectangles:
        mask = ((1 << width) - 1) << (8 - x - width)
        for row in range(y, y + height):
            rows[row] |= mask
    return bytes(rows)


# Use outlines from the upstream CC0 BESCII font for nonrectangular
# symbols. Do not substitute patterns obtained from a character ROM.
BESCII_SYMBOLS = {
    0xC1: '♠', 0xC9: '╮', 0xCA: '╰', 0xCB: '╯', 0xCD: '╲', 0xCE: '╱',
    0xD1: '●', 0xD3: '♥', 0xD5: '╭', 0xD6: '╳', 0xD7: '○', 0xD8: '♣',
    0xDA: '♦',
}

RECTANGLES = {
    0xA1: ((0, 0, 4, 8),), 0xA2: ((0, 4, 8, 4),), 0xA3: ((0, 0, 8, 1),),
    0xA5: ((0, 0, 2, 8),), 0xA7: ((6, 0, 2, 8),), 0xAA: ((6, 0, 2, 8),),
    0xAB: ((3, 0, 2, 8), (3, 3, 5, 2)), 0xAC: ((4, 4, 4, 4),),
    0xAD: ((3, 0, 2, 5), (3, 3, 5, 2)), 0xAE: ((3, 3, 2, 5), (0, 3, 5, 2)),
    0xAF: ((0, 6, 8, 2),), 0xB0: ((3, 3, 2, 5), (3, 3, 5, 2)),
    0xB1: ((3, 0, 2, 5), (0, 3, 8, 2)), 0xB2: ((3, 3, 2, 5), (0, 3, 8, 2)),
    0xB3: ((3, 0, 2, 8), (0, 3, 5, 2)), 0xB4: ((0, 0, 2, 8),),
    0xB5: ((0, 0, 3, 8),), 0xB6: ((5, 0, 3, 8),), 0xB7: ((0, 0, 8, 2),),
    0xB8: ((0, 0, 8, 3),), 0xB9: ((0, 5, 8, 3),), 0xBB: ((0, 4, 4, 4),),
    0xBC: ((4, 0, 4, 4),), 0xBD: ((3, 0, 2, 5), (0, 3, 5, 2)),
    0xBE: ((0, 0, 4, 4),), 0xBF: ((0, 0, 4, 4), (4, 4, 4, 4)),
    0xC2: ((3, 0, 2, 8),), 0xC3: ((0, 3, 8, 2),), 0xC4: ((0, 2, 8, 2),),
    0xC5: ((0, 1, 8, 2),), 0xC6: ((0, 4, 8, 2),), 0xC7: ((2, 0, 2, 8),),
    0xC8: ((4, 0, 2, 8),), 0xCC: ((0, 0, 2, 8), (0, 6, 8, 2)),
    0xCF: ((0, 0, 2, 8), (0, 0, 8, 2)), 0xD0: ((6, 0, 2, 8), (0, 0, 8, 2)),
    0xD2: ((0, 5, 8, 2),), 0xD4: ((1, 0, 2, 8),), 0xD9: ((5, 0, 2, 8),),
}

# The earlier editor accepted these Unicode spellings. Keep them mapped to
# the native glyphs so existing source and clipboard text stay compatible.
LEGACY_SHIFTED = '♠🭲🭸🭷🭶🭺🭱🭴╮╰╯🭼╲╱🭽🭾•🭻♥🭰╭╳○♣🭵♦'


def install_character_sets(font, graphics, lowercase):
    """Add opt-in case/graphics substitutions without replacing existing features."""
    table = font['GSUB'].table
    features = table.FeatureList.FeatureRecord
    lookups = table.LookupList.Lookup
    for tag, glyph_map in [('ss01', graphics), ('ss02', lowercase)]:
        lookup = buildLookup([buildSingleSubstSubtable(glyph_map)])
        record = next((record for record in features if record.FeatureTag == tag), None)
        if record is not None:
            lookups[record.Feature.LookupListIndex[0]] = lookup
            continue
        record = otTables.FeatureRecord()
        record.FeatureTag = tag
        record.Feature = otTables.Feature()
        record.Feature.FeatureParams = None
        record.Feature.LookupListIndex = [len(lookups)]
        record.Feature.LookupCount = 1
        index = len(features)
        features.append(record)
        lookups.append(lookup)
        for script in table.ScriptList.ScriptRecord:
            languages = [script.Script.DefaultLangSys]
            languages.extend(record.LangSys for record in script.Script.LangSysRecord)
            for language in filter(None, languages):
                language.FeatureIndex.append(index)
                language.FeatureCount = len(language.FeatureIndex)
    table.FeatureList.FeatureCount = len(features)
    table.LookupList.LookupCount = len(lookups)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('upstream', type=Path, help='Unmodified upstream BESCII Mono 2.0 WOFF2')
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    font = TTFont(args.upstream, recalcTimestamp=False)
    font['post'].isFixedPitch = 1
    glyphs = font['glyf']
    names = {}
    patterns = {code: blocks(*rects) for code, rects in RECTANGLES.items()}
    for code, rows in sorted(patterns.items()):
        name = f'c64Petscii{code:02X}'
        pen = TTGlyphPen(None)
        for row, mask in enumerate(rows):
            for column in range(8):
                if not mask & (0x80 >> column):
                    continue
                left, top = column * 128, 896 - row * 128
                pen.moveTo((left, top))
                pen.lineTo((left + 128, top))
                pen.lineTo((left + 128, top - 128))
                pen.lineTo((left, top - 128))
                pen.closePath()
        glyphs[name] = pen.glyph()
        font['hmtx'][name] = (1024, min(7 - (mask.bit_length() - 1) for mask in rows if mask) * 128)
        names[0xE000 + code] = name
    cmap = font.getBestCmap()
    for code, symbol in BESCII_SYMBOLS.items():
        original = cmap[ord(symbol)]
        name = f'c64Petscii{code:02X}'
        glyphs[name] = deepcopy(glyphs[original])
        font['hmtx'][name] = font['hmtx'][original]
        names[0xE000 + code] = name
    graphics = {}
    lowercase = {}
    for index, character in enumerate(LEGACY_SHIFTED):
        upper = cmap[ord('A') + index]
        lower = cmap[ord('a') + index]
        graphic = names[0xE0C1 + index]
        # A separate glyph ID keeps shifted uppercase distinct from ordinary ASCII.
        shifted = f'c64ShiftedLetter{chr(ord("A") + index)}'
        glyphs[shifted] = deepcopy(glyphs[upper])
        font['hmtx'][shifted] = font['hmtx'][upper]
        names[0xE1C1 + index] = shifted
        names[ord(character)] = graphic
        graphics.update({lower: upper, shifted: graphic})
        lowercase.update({upper: lower, graphic: upper})
    font.setGlyphOrder(glyphs.glyphOrder)
    for table in font['cmap'].tables:
        if table.isUnicode():
            table.cmap.update({code: name for code, name in names.items() if code <= 0xffff or table.format == 12})
    install_character_sets(font, graphics, lowercase)
    font.save(args.output)


if __name__ == '__main__':
    main()
