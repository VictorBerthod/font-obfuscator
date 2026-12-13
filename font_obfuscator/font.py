"""Font side of the obfuscation.

Builds a small WOFF2 font that contains only the glyphs of the text, reachable
only through the random Private Use Area code points of the mapping. Glyph
names and layout tables (ligatures, kerning) are dropped: they would reveal
which glyph is which letter, and contextual rules would misfire on reversed words.
"""

import io
from importlib import resources

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

from .cipher import NOISE

DEFAULT_FONT = "EBGaramond-Regular.ttf"


def default_font_path():
    return resources.files("font_obfuscator") / "fonts" / DEFAULT_FONT


def load_cmap(font_path):
    """Unicode code point -> glyph name of the base font."""
    with TTFont(font_path, lazy=True) as font:
        return font.getBestCmap()


def missing_chars(chars, cmap):
    return [ch for ch in chars if ord(ch) not in cmap]


def _zero_width_glyph(font):
    hmtx = font["hmtx"]
    for name in font.getGlyphOrder():
        if hmtx[name][0] == 0 and name != ".notdef":
            return name
    return None


def build_font(font_path, mapping, spaces, family):
    """Return WOFF2 bytes.

    mapping: visible character -> Private Use Area character
    spaces:  whitespace characters used in the text (kept as they are)
    family:  font family name written in the font (random, per document)
    """
    base_cmap = load_cmap(font_path)
    keep = {ord(ch) for ch in mapping} | {0x20, 0x200C}
    keep |= {ord(ch) for ch in spaces if ord(ch) in base_cmap}

    options = subset.Options()
    options.layout_features = []
    options.drop_tables += ["GSUB", "GPOS", "GDEF", "kern", "STAT", "DSIG"]
    options.hinting = False
    options.name_IDs = [0, 13, 14]  # copyright, license, license URL (required by the OFL)
    options.name_languages = [0x409]
    options.glyph_names = False
    options.notdef_outline = True

    font = TTFont(font_path, recalcTimestamp=False)  # stable output for a given seed
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=keep)
    subsetter.subset(font)
    cmap = font.getBestCmap()

    new_map = {ord(pua): cmap[ord(ch)] for ch, pua in mapping.items()}
    space_glyph = cmap[0x20]
    for ch in spaces:
        new_map[ord(ch)] = cmap.get(ord(ch), space_glyph)
    zero = _zero_width_glyph(font) or space_glyph
    for ch in NOISE:
        new_map[ord(ch)] = zero

    table = CmapSubtable.newSubtable(4)
    table.platformID, table.platEncID, table.language = 3, 1, 0
    table.cmap = new_map
    font["cmap"].tables = [table]

    font["post"].formatType = 3.0  # no glyph names
    name = font["name"]
    for name_id, value in ((1, family), (2, "Regular"), (4, family), (6, family)):
        name.setName(value, name_id, 3, 1, 0x409)

    font.flavor = "woff2"
    buf = io.BytesIO()
    font.save(buf)
    return buf.getvalue()
