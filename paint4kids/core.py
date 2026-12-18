"""Image processing for Paint4Kids: edge extraction, sizing and saving.

No GUI code lives here so it can be tested on its own.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image, ImageOps

try:  # optional: iPhone HEIC photos
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:  # pragma: no cover
    pass

PRINT_DPI = 300
MARGIN_MM = 10
# Page sizes in millimetres (portrait).
PAPERS_MM = {"A4": (210.0, 297.0), "Letter": (215.9, 279.4)}
ORIGINAL = "Original size"
WARN_MEGAPIXELS = 100

OPEN_EXTENSIONS = (
    ".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tif", ".tiff", ".webp", ".heic", ".heif",
)


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------
def load_image(path: str) -> Image.Image:
    """Open any common image, fix phone rotation, flatten transparency on white."""
    img = Image.open(path)
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        bg.alpha_composite(rgba)
        return bg.convert("RGB")
    return img.convert("RGB")


# --------------------------------------------------------------------------
# Edge extraction
# --------------------------------------------------------------------------
def _odd(n: int) -> int:
    return n if n % 2 == 1 else n + 1


DETECT_LONG_SIDE = 1000  # edges are always detected at this size


def compute_edges(
    img: Image.Image,
    detail: int = 5,
    thickness: int = 4,
    out_size: tuple[int, int] | None = None,
    line_ref: int | None = None,
) -> Image.Image:
    """Return black edges on a white background (mode "L").

    Detection always runs at a fixed working size, so the result does not
    depend on the picture's resolution (what you see in the preview is what
    you get in the saved file). The line map is then scaled to out_size
    (default: the input size) and thickened there, which keeps lines sharp.

    detail    1 (only the main outlines) .. 10 (lots of fine lines)
    thickness 1 (thin) .. 10 (bold)
    line_ref  long side (px) that line thickness is measured against;
              defaults to the output's long side
    """
    detail = int(min(10, max(1, detail)))
    thickness = int(min(10, max(1, thickness)))
    out_w, out_h = out_size or img.size

    # --- detect at the working size -----------------------------------
    f = DETECT_LONG_SIDE / max(img.size)
    work = img.convert("RGB")
    if abs(f - 1) > 1e-6:
        work = work.resize(
            (max(1, round(img.width * f)), max(1, round(img.height * f))),
            Image.LANCZOS if f < 1 else Image.BICUBIC,
        )
    # Work in Lab color so boundaries between colors of equal brightness
    # (e.g. yellow face on a light blue sky) are found too.
    lab = cv2.cvtColor(np.asarray(work), cv2.COLOR_RGB2LAB)
    h, w = lab.shape[:2]
    unit = max(h, w) / 800.0

    # Smooth out texture and noise, keep real outlines.
    blurred = cv2.GaussianBlur(lab, (0, 0), max(0.6, 0.9 * unit))

    high = 210 - (detail - 1) * 17  # 210 .. 57
    edges = np.zeros((h, w), np.uint8)
    for c in range(3):
        # Lab a/b channels span a smaller range than L, so be more sensitive there.
        t = high if c == 0 else high * 0.6
        edges |= cv2.Canny(np.ascontiguousarray(blurred[:, :, c]), t * 0.4, t)

    # Join tiny gaps so outlines are closed and easy to cut around.
    k = _odd(max(3, int(round(2 * unit))))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)

    # Drop specks (more are dropped at low detail).
    min_area = (55 - detail * 4) * unit * unit
    n, labels, stats, _ = cv2.connectedComponentsWithStats(edges, connectivity=8)
    if n > 1:
        keep = np.zeros(n, dtype=bool)
        keep[1:] = stats[1:, cv2.CC_STAT_AREA] >= min_area
        edges = np.where(keep[labels], 255, 0).astype(np.uint8)

    # --- scale the line map to the output size ------------------------
    if (out_w, out_h) != (w, h):
        edges = cv2.resize(edges, (out_w, out_h), interpolation=cv2.INTER_CUBIC)
        edges = np.where(edges > 90, 255, 0).astype(np.uint8)

    # --- thickness, relative to the output's long side ------------------
    ounit = (line_ref or max(out_w, out_h)) / 800.0
    width = max(1, int(round(ounit * (0.8 + (thickness - 1) * 0.95))))
    if width > 1:
        kd = _odd(width)
        edges = cv2.dilate(edges, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kd, kd)))

    # Soft edges look nicer on screen and in print.
    edges = cv2.GaussianBlur(edges, (0, 0), max(0.5, 0.35 * ounit))
    return Image.fromarray(255 - edges, mode="L")


# --------------------------------------------------------------------------
# Output sizing
# --------------------------------------------------------------------------
@dataclass
class OutputPlan:
    image_size: tuple[int, int]  # edge image size in pixels
    page_size: tuple[int, int] | None  # full page in pixels, or None (no page)
    megapixels: float
    line_ref: int | None = None  # long side for line thickness (full-page size on paper)


def _page_px(paper: str, landscape: bool) -> tuple[int, int]:
    wmm, hmm = PAPERS_MM[paper]
    if landscape:
        wmm, hmm = hmm, wmm
    return round(wmm / 25.4 * PRINT_DPI), round(hmm / 25.4 * PRINT_DPI)


def plan_output(
    src_size: tuple[int, int],
    paper: str,
    orientation: str = "Auto",
    scale: float = 1.0,
    force_paper: bool = False,
) -> OutputPlan:
    """Work out output pixel sizes.

    paper == ORIGINAL: image is src size * scale and there is no page
    (unless force_paper, used for PDF, which fits onto A4).
    On a page, scale is the share of the printable area: 1 fills it,
    0.5 is half as big, centered. Values above 1 are treated as 1 so the
    picture never runs off the paper.
    """
    sw, sh = src_size
    if paper == ORIGINAL and not force_paper:
        w = max(1, round(sw * scale))
        h = max(1, round(sh * scale))
        return OutputPlan((w, h), None, w * h / 1e6)

    if paper == ORIGINAL:
        paper = "A4"
    if orientation == "Landscape":
        landscape = True
    elif orientation == "Portrait":
        landscape = False
    else:
        landscape = sw > sh
    pw, ph = _page_px(paper, landscape)
    margin = round(MARGIN_MM / 25.4 * PRINT_DPI)
    aw, ah = pw - 2 * margin, ph - 2 * margin
    fit = min(aw / sw, ah / sh)
    f = fit * min(1.0, scale)
    w, h = max(1, round(sw * f)), max(1, round(sh * f))
    # Lines keep the same printed width at any scale.
    return OutputPlan((w, h), (pw, ph), w * h / 1e6, line_ref=round(max(sw, sh) * fit))


def render_output(src: Image.Image, plan: OutputPlan, detail: int, thickness: int) -> Image.Image:
    """Build the final image: detect edges, then draw them at the output size."""
    edges = compute_edges(src, detail, thickness, out_size=plan.image_size, line_ref=plan.line_ref)
    if plan.page_size is None:
        return edges
    page = Image.new("L", plan.page_size, 255)
    page.paste(edges, ((plan.page_size[0] - edges.width) // 2, (plan.page_size[1] - edges.height) // 2))
    return page


def save_image(img: Image.Image, path: str) -> None:
    ext = os.path.splitext(path)[1].lower()
    dpi = (PRINT_DPI, PRINT_DPI)
    if ext == ".pdf":
        img.convert("RGB").save(path, "PDF", resolution=PRINT_DPI)
    elif ext in (".jpg", ".jpeg"):
        img.convert("RGB").save(path, "JPEG", quality=95, dpi=dpi)
    else:
        img.save(path, "PNG", dpi=dpi)


def too_big(plan: OutputPlan) -> bool:
    return plan.megapixels > WARN_MEGAPIXELS


def fit_preview_source(img: Image.Image, long_side: int = 1000) -> Image.Image:
    """Downscaled copy used for the live preview."""
    f = long_side / max(img.size)
    if f >= 1:
        return img.copy()
    return img.resize((max(1, math.floor(img.width * f)), max(1, math.floor(img.height * f))), Image.LANCZOS)
