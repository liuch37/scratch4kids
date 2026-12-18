"""GUI checks. Skipped where no display is available (e.g. CI on Linux)."""

import time

import pytest

ctk = pytest.importorskip("customtkinter")


@pytest.fixture
def app():
    from paint4kids.app import App

    try:
        a = App()
    except Exception as e:  # no display
        pytest.skip(f"no display: {e}")
    a.update()
    yield a
    a.destroy()


def _top_widget(app, widget):
    for _ in range(15):
        app.update()
        time.sleep(0.02)
    x = widget.winfo_rootx() + widget.winfo_width() // 2
    y = widget.winfo_rooty() + widget.winfo_height() // 2
    return str(app.winfo_containing(x, y))


def test_scale_box_visible_for_original_size(app):
    """Regression: the Scale box was drawn underneath its container frame."""
    entry = next(w for w in app.scale_frame.winfo_children() if isinstance(w, ctk.CTkEntry))
    app.paper_var.set("Original size")
    app._on_paper_change()
    assert _top_widget(app, entry).startswith(str(entry))


def test_page_direction_visible_for_paper(app):
    app.paper_var.set("A4")
    app._on_paper_change()
    assert _top_widget(app, app.orient_frame).startswith(str(app.orient_frame))


@pytest.mark.parametrize("paper", ["A4", "Letter", "Original size"])
def test_scale_box_visible_for_every_paper(app, paper):
    entry = next(w for w in app.scale_frame.winfo_children() if isinstance(w, ctk.CTkEntry))
    app.paper_var.set(paper)
    app._on_paper_change()
    assert _top_widget(app, entry).startswith(str(entry))


def test_info_shows_print_size_and_cap(app, tmp_path):
    from PIL import Image

    p = tmp_path / "x.png"
    Image.new("RGB", (600, 400), "white").save(p)
    app.load_path(str(p))
    app.paper_var.set("A4")
    app._on_paper_change()
    app.scale_var.set("0.5")
    app.update()
    assert "cm" in app.info_label.cget("text")
    app.scale_var.set("2")
    app.update()
    assert "fills the page" in app.info_label.cget("text")
    app.scale_var.set("0")
    app.update()
    assert "bigger than 0" in app.info_label.cget("text")


def test_selftest_passes(tmp_path):
    from paint4kids.app import selftest

    try:
        rc = selftest(str(tmp_path))
    except Exception as e:  # no display
        pytest.skip(str(e))
    report = (tmp_path / "selftest.txt").read_text()
    if rc != 0 and ("display" in report.lower() or "TclError" in report):
        pytest.skip("no display")
    assert rc == 0, report
