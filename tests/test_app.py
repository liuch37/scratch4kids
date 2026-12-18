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
