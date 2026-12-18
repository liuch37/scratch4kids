import numpy as np
from PIL import Image, ImageDraw

from paint4kids import core


def cartoon(w=600, h=400):
    img = Image.new("RGB", (w, h), (120, 200, 255))
    d = ImageDraw.Draw(img)
    d.ellipse((150, 80, 450, 340), fill=(255, 220, 0))
    d.ellipse((230, 160, 270, 200), fill=(30, 30, 30))
    d.ellipse((330, 160, 370, 200), fill=(30, 30, 30))
    d.arc((230, 220, 370, 300), 20, 160, fill=(200, 0, 0), width=8)
    return img


def dark_ratio(img):
    return float((np.asarray(img) < 128).mean())


def test_edges_black_on_white():
    out = core.compute_edges(cartoon())
    a = np.asarray(out)
    assert out.mode == "L" and out.size == (600, 400)
    assert a.min() < 30 and a.max() > 225
    assert 0.005 < dark_ratio(out) < 0.2


def test_thickness_increases_ink():
    img = cartoon()
    ratios = [dark_ratio(core.compute_edges(img, 5, t)) for t in (1, 5, 10)]
    assert ratios[0] < ratios[1] < ratios[2]


def test_detail_increases_ink():
    rng = np.random.default_rng(0)
    noisy = Image.fromarray(
        np.clip(np.asarray(cartoon()).astype(int) + rng.integers(-18, 18, (400, 600, 3)), 0, 255).astype("uint8")
    )
    lo = dark_ratio(core.compute_edges(noisy, 1, 3))
    hi = dark_ratio(core.compute_edges(noisy, 10, 3))
    assert hi >= lo


def test_look_is_resolution_independent():
    small = cartoon(600, 400)
    big = small.resize((1800, 1200), Image.LANCZOS)
    a = dark_ratio(core.compute_edges(small, 5, 5))
    b = dark_ratio(core.compute_edges(big, 5, 5))
    assert abs(a - b) < 0.02


def test_plan_original_scale():
    p = core.plan_output((600, 400), core.ORIGINAL, scale=2.5)
    assert p.image_size == (1500, 1000) and p.page_size is None
    assert core.plan_output((600, 400), core.ORIGINAL, scale=0.5).image_size == (300, 200)


def test_plan_a4_landscape_auto_and_fit():
    p = core.plan_output((600, 400), "A4")
    assert p.page_size == (3508, 2480)
    w, h = p.image_size
    assert w <= 3508 - 2 * 118 and h <= 2480 - 2 * 118
    assert abs(w / h - 1.5) < 0.01


def test_plan_letter_portrait_forced():
    p = core.plan_output((600, 400), "Letter", "Portrait")
    assert p.page_size == (2550, 3300)


def test_pdf_with_original_uses_a4():
    p = core.plan_output((600, 400), core.ORIGINAL, scale=3, force_paper=True)
    assert p.page_size == (3508, 2480)


def test_render_and_save_all_formats(tmp_path):
    src = cartoon()
    plan = core.plan_output(src.size, "A4")
    out = core.render_output(src, plan, 5, 5)
    assert out.size == plan.page_size
    for ext in ("png", "jpg", "pdf"):
        p = tmp_path / f"o.{ext}"
        core.save_image(out, str(p))
        assert p.stat().st_size > 0
    assert round(Image.open(tmp_path / "o.png").info["dpi"][0]) == 300


def test_load_transparent_png_flattens_to_white(tmp_path):
    p = tmp_path / "t.png"
    Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(p)
    assert core.load_image(str(p)).getpixel((5, 5)) == (255, 255, 255)


def test_finds_edge_between_colors_of_equal_brightness():
    img = Image.new("RGB", (400, 400), (150, 215, 255))  # light blue
    ImageDraw.Draw(img).ellipse((100, 100, 300, 300), fill=(255, 200, 60))  # yellow, same gray
    assert dark_ratio(core.compute_edges(img, 5, 4)) > 0.003


def test_soft_photo_output_matches_preview_at_any_size():
    """Regression: a soft-edged photo saved at A4 size came out blank."""
    from tests.photo_fixture import photo

    src = photo()
    preview = core.compute_edges(core.fit_preview_source(src), 5, 4)
    for paper, scale in (("A4", 1), ("Letter", 1), (core.ORIGINAL, 3), (core.ORIGINAL, 0.5)):
        plan = core.plan_output(src.size, paper, scale=scale)
        out = core.render_output(src, plan, 5, 4)
        assert abs(dark_ratio(out) - dark_ratio(preview)) < 0.01, (paper, scale)
        assert dark_ratio(out) > 0.005


def test_scale_on_paper_shrinks_and_caps_at_full_page():
    full = core.plan_output((600, 400), "A4")
    half = core.plan_output((600, 400), "A4", scale=0.5)
    big = core.plan_output((600, 400), "Letter", scale=3)
    assert half.page_size == full.page_size
    assert abs(half.image_size[0] - full.image_size[0] / 2) <= 1
    assert abs(half.image_size[1] - full.image_size[1] / 2) <= 1
    assert big.image_size == core.plan_output((600, 400), "Letter").image_size


def test_half_scale_page_is_centered_with_white_border():
    src = cartoon()
    plan = core.plan_output(src.size, "A4", scale=0.5)
    page = np.asarray(core.render_output(src, plan, 5, 5))
    ys, xs = np.nonzero(page < 128)
    pw, ph = plan.page_size
    assert abs((xs.min() + xs.max()) / 2 - pw / 2) < pw * 0.05
    assert abs((ys.min() + ys.max()) / 2 - ph / 2) < ph * 0.05
    assert xs.min() > pw * 0.2 and ys.min() > ph * 0.2


def test_printed_line_width_same_at_any_paper_scale():
    def line_px(scale):
        plan = core.plan_output((600, 400), "A4", scale=scale)
        img = Image.new("RGB", (600, 400), "white")
        ImageDraw.Draw(img).rectangle((0, 0, 299, 399), fill="black")  # one vertical edge
        row = np.asarray(core.render_output(img, plan, 5, 6))[plan.page_size[1] // 2]
        return int((row < 128).sum())

    full, half = line_px(1), line_px(0.5)
    assert abs(full - half) <= 0.15 * full  # without line_ref, half would be ~50% thinner


def test_version_matches_pyproject():
    import tomllib
    from pathlib import Path

    import paint4kids

    data = tomllib.loads((Path(__file__).parent.parent / "pyproject.toml").read_text())
    assert data["project"]["version"] == paint4kids.__version__
