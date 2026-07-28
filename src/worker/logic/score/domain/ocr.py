import re
from functools import lru_cache

from ocr_stringdist import WeightedLevenshtein, ocr_distance_map

# --- OCR engine (optional; requires pillow, pytesseract, and system tesseract-ocr) ---
try:
    from PIL import Image, ImageDraw, ImageFont
    import pytesseract as _pytesseract
    _OCR_ENGINE_AVAILABLE = True
except ImportError:
    _OCR_ENGINE_AVAILABLE = False

# Tesseract single-line mode; whitelist restricts output to domain-safe characters.
_TESSERACT_CONFIG = "--psm 7 -c tessedit_char_whitelist=abcdefghijklmnopqrstuvwxyz0123456789"

# Common TrueType font paths on Debian/Ubuntu; first match wins.
_OCR_FONT_PATHS = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
)

# Build the cost map once at import time:
#   1. Start from the library's empirical OCR confusion data.
#   2. Ensure all entries are lowercased (the library ships mixed-case).
#   3. Extend with multi-character visual confusables that OCR scanners
#      routinely mis-read ("rn" ↔ "m", "vv" ↔ "w", "cl" ↔ "d").
#      WeightedLevenshtein is character-level, so these are stored separately
#      and applied as a pre-normalization step in _score_typo_ocr_similarity.
_OCR_COST_MAP: dict[tuple[str, str], float] = {}
for (_a, _b), _cost in ocr_distance_map.items():
    _OCR_COST_MAP[(_a.lower(), _b.lower())] = _cost

# Shared instance — instantiated once, reused for every scorer call.
_OCR_WL = WeightedLevenshtein(substitution_costs=_OCR_COST_MAP)

# Diese Liste gleicht visuelle Täuschungen aus, die aus mehreren Zeichen bestehen (z. B. "rn" → "m"),
# weil die verwendete Distanz-Methode nur einzelne Zeichen vergleichen kann.

_OCR_MULTI_CONFUSABLES: tuple[tuple[str, str], ...] = (
    ("rn", "m"),
    ("vv", "w"),
    ("cl", "d"),
    ("nn", "m"),
)


def _ocr_normalize(text: str) -> str:
    """Collapse multi-char visual confusables to their single-char equivalents."""
    result = text.lower()
    for src, tgt in _OCR_MULTI_CONFUSABLES:
        result = result.replace(src, tgt)
    return result


def _ocr_similarity(a: str, b: str) -> float:
    """OCR-weighted similarity in [0, 1]: 1 − (weighted_distance / max_len)."""
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    dist = _OCR_WL.distance(a, b)
    return max(0.0, 1.0 - dist / max(len(a), len(b)))


def _render_label_to_image(label: str):
    """Render domain label onto a white PIL image for Tesseract OCR."""
    font_size = 40
    font = None
    for path in _OCR_FONT_PATHS:
        try:
            font = ImageFont.truetype(path, font_size)
            break
        except (IOError, OSError):
            pass
    if font is None:
        try:
            font = ImageFont.load_default(size=font_size)
        except TypeError:
            font = ImageFont.load_default()

    dummy = Image.new("RGB", (1, 1))
    draw = ImageDraw.Draw(dummy)
    bbox = draw.textbbox((0, 0), label, font=font)
    padding = 10
    w = max(bbox[2] - bbox[0] + 2 * padding, 1)
    h = max(bbox[3] - bbox[1] + 2 * padding, 1)

    img = Image.new("RGB", (w, h), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((padding, padding), label, fill=(0, 0, 0), font=font)
    return img


@lru_cache(maxsize=1024)
def _ocr_read_label(label: str) -> str:
    """Render label as an image and run Tesseract OCR on it.

    Returns lowercase alphanumeric text, or empty string if OCR is
    unavailable or fails (fail-closed — never raises).
    Cached per unique label so each label is rendered at most once.
    """
    if not _OCR_ENGINE_AVAILABLE:
        return ""
    try:
        img = _render_label_to_image(label)
        text = _pytesseract.image_to_string(img, config=_TESSERACT_CONFIG)
        return re.sub(r"[^a-z0-9]", "", text.lower())
    except Exception:
        return ""
