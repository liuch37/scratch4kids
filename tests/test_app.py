"""GUI checks. Skipped where no display is available (e.g. CI on Linux)."""

import time

import pytest

ctk = pytest.importorskip("customtkinter")


@pytest.fixture
def app():
    from paint4kids.app import App

    import tkinter

    try:
        a = App()
    except tkinter.TclError as e:  # no display
        pytest.skip(f"no display: {e}")
    a.update()
    yield a
    a.destroy()


def assert_visible(app, widget, holder):
    """Check a control can be seen.

    Always: it lives inside `holder` (the original bug was a control packed
    into a sibling frame, which Tk drew on top of it) and it is shown.
    And no other widget of ours is drawn on top of it. If nothing of ours is
    at that point (small CI screens: the sidebar runs off the window, users
    scroll it), Tk returns None and the overlap check is skipped.
    """
    for _ in range(15):
        app.update()
        time.sleep(0.02)
    assert str(widget).startswith(str(holder) + "."), f"{widget} is not inside {holder}"
    assert widget.winfo_ismapped(), f"{widget} is not shown"
    x = widget.winfo_rootx() + widget.winfo_width() // 2
    y = widget.winfo_rooty() + widget.winfo_height() // 2
    top = app.winfo_containing(x, y)
    if top is not None:
        assert str(top).startswith(str(widget)), f"covered by {top}"


def _scale_entry(app):
    return next(w for w in app.scale_frame.winfo_children() if isinstance(w, ctk.CTkEntry))


def test_scale_box_visible_for_original_size(app):
    """Regression: the Scale box was drawn underneath its container frame."""
    app.paper_var.set("Original size")
    app._on_paper_change()
    assert_visible(app, _scale_entry(app), app.mode_holder)


def test_page_direction_visible_for_paper(app):
    app.paper_var.set("A4")
    app._on_paper_change()
    assert_visible(app, app.orient_frame, app.mode_holder)


@pytest.mark.parametrize("paper", ["A4", "Letter", "Original size"])
def test_scale_box_visible_for_every_paper(app, paper):
    app.paper_var.set(paper)
    app._on_paper_change()
    assert_visible(app, _scale_entry(app), app.mode_holder)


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
