"""Text side of the obfuscation.

Every visible character is replaced by a random code point of the Unicode
Private Use Area. Each word is then written backwards inside a right-to-left
override, wrapped in a left-to-right isolate, so the browser displays it in the
right order while the underlying text is reversed. Invisible characters are
sprinkled inside words. Whitespace and line breaks are kept as they are, so the
text still wraps like the original.
"""

import random
import unicodedata

PUA_START = 0xE000
PUA_END = 0xF8FF  # inclusive

LRI = "\u2066"  # left-to-right isolate
PDI = "\u2069"  # pop directional isolate
RLO = "\u202e"  # right-to-left override
PDF = "\u202c"  # pop directional formatting
BIDI = (LRI, PDI, RLO, PDF)

# Zero-width characters inserted inside words. None of them is a line-break
# opportunity, so words never get split.
NOISE = ("\u200c", "\u200d", "\u2060", "\u2063", "\u034f")


def is_space(ch):
    return ch in "\n" or unicodedata.category(ch) == "Zs"


def normalize(text):
    """NFC, Unix line endings, tabs as spaces, no trailing whitespace at the end."""
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    return text.replace("\t", "    ").rstrip()


def visible_chars(text):
    """Characters that need a glyph in the obfuscated font."""
    return sorted({ch for ch in text if not is_space(ch)})


def make_mapping(chars, rng):
    """Map each character to a distinct random Private Use Area code point."""
    codes = rng.sample(range(PUA_START, PUA_END + 1), len(chars))
    return dict(zip(chars, (chr(c) for c in codes)))


def _encode_word(word, mapping, rng, noise):
    encoded = [mapping[ch] for ch in word]
    # Reversing is only safe without combining marks (they must follow their base).
    reversible = not any(unicodedata.category(ch).startswith("M") for ch in word)
    if reversible:
        encoded.reverse()
    out = []
    for i, ch in enumerate(encoded):
        if i and rng.random() < noise:
            out.append(rng.choice(NOISE))
        out.append(ch)
    body = "".join(out)
    return f"{LRI}{RLO}{body}{PDF}{PDI}" if reversible else body


def encode(text, mapping, rng, noise=0.35):
    """Obfuscate a line of text (no newline) with an existing mapping."""
    out = []
    word = []
    for ch in text:
        if is_space(ch):
            if word:
                out.append(_encode_word(word, mapping, rng, noise))
                word = []
            out.append(ch)
        else:
            word.append(ch)
    if word:
        out.append(_encode_word(word, mapping, rng, noise))
    return "".join(out)


def decode(cipher, mapping):
    """Inverse of encode(), given the mapping. Used by tests and for debugging."""
    inverse = {v: k for k, v in mapping.items()}
    out = []
    i = 0
    while i < len(cipher):
        ch = cipher[i]
        if ch == LRI:
            end = cipher.index(PDI, i)
            body = [c for c in cipher[i + 1:end] if c not in BIDI and c not in NOISE]
            out.extend(inverse[c] for c in reversed(body))
            i = end + 1
            continue
        if ch not in NOISE and ch not in BIDI:
            out.append(inverse.get(ch, ch))
        i += 1
    return "".join(out)


def new_rng(seed=None):
    """Unpredictable by default; reproducible when a seed is given (tests)."""
    return random.Random(seed) if seed is not None else random.SystemRandom()
