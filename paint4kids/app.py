"""Paint4Kids GUI (CustomTkinter)."""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import traceback
from pathlib import Path
from tkinter import PhotoImage, filedialog, messagebox

import customtkinter as ctk
from PIL import Image

from . import __version__, core

try:  # drag and drop is a nice-to-have
    from tkinterdnd2 import DND_FILES, TkinterDnD

    _DND_BASE = (ctk.CTk, TkinterDnD.DnDWrapper)
except Exception:  # pragma: no cover
    DND_FILES = None
    TkinterDnD = None
    _DND_BASE = (ctk.CTk,)

PREVIEW_LONG_SIDE = 1000
GREEN = "#2e9e5b"
GREEN_HOVER = "#25834a"
PANEL_BG = "#f2f4f7"


def resource_path(name: str) -> Path:
    """Path to a bundled file, both from source and inside the PyInstaller exe."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / "assets" / name


def open_folder_of(path: str) -> None:
    try:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])
    except Exception:
        pass


class App(*_DND_BASE):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        if TkinterDnD is not None:
            try:
                self.TkdndVersion = TkinterDnD._require(self)
            except Exception:
                self.TkdndVersion = None

        self.title(f"Paint4Kids {__version__}")
        self._set_icon()
        self.geometry("1200x740")
        self.minsize(1000, 640)

        self.src: Image.Image | None = None
        self.prev_src: Image.Image | None = None
        self.src_path: str | None = None
        self.edges_prev: Image.Image | None = None
        self._gen = 0
        self._debounce = None
        self._relayout_job = None
        self._ui_queue: queue.Queue = queue.Queue()
        self._busy = False

        self.f_title = ctk.CTkFont(size=26, weight="bold")
        self.f_head = ctk.CTkFont(size=17, weight="bold")
        self.f_body = ctk.CTkFont(size=15)
        self.f_small = ctk.CTkFont(size=13)
        self.f_big = ctk.CTkFont(size=19, weight="bold")

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_sidebar()
        self._build_main()
        self._update_output_info()
        self.after(50, self._poll_ui_queue)

        if DND_FILES is not None and getattr(self, "TkdndVersion", None):
            try:
                self.drop_target_register(DND_FILES)
                self.dnd_bind("<<Drop>>", self._on_drop)
            except Exception:
                pass

    def _set_icon(self) -> None:
        try:
            if sys.platform == "win32" and resource_path("paint4kids.ico").exists():
                self.iconbitmap(default=str(resource_path("paint4kids.ico")))
            elif resource_path("paint4kids.png").exists():
                self._icon = PhotoImage(file=str(resource_path("paint4kids.png")))
                self.iconphoto(True, self._icon)
        except Exception:
            pass

    # ------------------------------------------------------------------ UI
    def _build_sidebar(self) -> None:
        sb = ctk.CTkScrollableFrame(self, width=300, corner_radius=0, fg_color="white")
        sb.grid(row=0, column=0, sticky="nsw")
        self.sidebar = sb

        ctk.CTkLabel(sb, text="Paint4Kids", font=self.f_title, text_color="#1f5fbf").pack(
            anchor="w", padx=14, pady=(14, 0)
        )
        ctk.CTkLabel(sb, text="Turn a cartoon into a coloring page", font=self.f_small, text_color="#555").pack(
            anchor="w", padx=14, pady=(0, 12)
        )

        ctk.CTkButton(
            sb, text="1.  Open picture", font=self.f_big, height=52, command=self.open_dialog
        ).pack(fill="x", padx=14, pady=(0, 14))

        ctk.CTkLabel(sb, text="2.  Adjust the lines", font=self.f_head).pack(anchor="w", padx=14, pady=(4, 2))
        self.detail_var = ctk.IntVar(value=5)
        self.thick_var = ctk.IntVar(value=4)
        self._slider(sb, "Detail", "Fewer lines", "More lines", self.detail_var)
        self._slider(sb, "Line thickness", "Thin", "Bold", self.thick_var)
        ctk.CTkButton(
            sb, text="Reset", width=80, height=28, fg_color="#e3e7ee", text_color="#333", hover_color="#d3d9e3",
            command=self._reset,
        ).pack(anchor="e", padx=14, pady=(2, 10))

        ctk.CTkLabel(sb, text="3.  Choose the size", font=self.f_head).pack(anchor="w", padx=14, pady=(6, 2))
        self.paper_var = ctk.StringVar(value="A4")
        ctk.CTkSegmentedButton(
            sb, values=["A4", "Letter", core.ORIGINAL], variable=self.paper_var, font=self.f_body,
            command=lambda _v: self._on_paper_change(),
        ).pack(fill="x", padx=14, pady=(2, 6))

        # Holder for the options that change with the paper choice. The option
        # frames must be its children, otherwise Tk draws them underneath it.
        self.mode_holder = ctk.CTkFrame(sb, fg_color="transparent")
        self.mode_holder.pack(fill="x", padx=14)

        self.orient_frame = ctk.CTkFrame(self.mode_holder, fg_color="transparent")
        ctk.CTkLabel(self.orient_frame, text="Page direction", font=self.f_small).pack(anchor="w")
        self.orient_var = ctk.StringVar(value="Auto")
        ctk.CTkSegmentedButton(
            self.orient_frame, values=["Auto", "Portrait", "Landscape"], variable=self.orient_var, font=self.f_body,
            command=lambda _v: self._update_output_info(),
        ).pack(fill="x", pady=(0, 4))

        self.scale_frame = ctk.CTkFrame(self.mode_holder, fg_color="transparent")
        self.scale_hint = ctk.CTkLabel(self.scale_frame, text="", font=self.f_small)
        self.scale_hint.pack(anchor="w")
        self.scale_var = ctk.StringVar(value="1")
        self.scale_var.trace_add("write", lambda *_: self._update_output_info())
        ctk.CTkEntry(self.scale_frame, textvariable=self.scale_var, font=self.f_body, height=36).pack(fill="x")

        self.info_label = ctk.CTkLabel(
            sb, text="", font=self.f_small, text_color="#444", wraplength=260, justify="left"
        )
        self.info_label.pack(anchor="w", padx=14, pady=(2, 8))

        ctk.CTkLabel(sb, text="4.  Save", font=self.f_head).pack(anchor="w", padx=14, pady=(6, 2))
        self.fmt_var = ctk.StringVar(value="PNG")
        ctk.CTkSegmentedButton(
            sb, values=["PNG", "JPG", "PDF"], variable=self.fmt_var, font=self.f_body,
            command=lambda _v: self._update_output_info(),
        ).pack(fill="x", padx=14, pady=(2, 8))
        self.save_btn = ctk.CTkButton(
            sb, text="Save picture", font=self.f_big, height=56, fg_color=GREEN, hover_color=GREEN_HOVER,
            command=self.save_dialog, state="disabled",
        )
        self.save_btn.pack(fill="x", padx=14, pady=(0, 6))
        self.status = ctk.CTkLabel(sb, text="", font=self.f_small, text_color="#444", wraplength=260, justify="left")
        self.status.pack(anchor="w", padx=14, pady=(0, 14))

        self._on_paper_change()

    def _slider(self, parent, title, left, right, var) -> None:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(2, 4))
        head = ctk.CTkFrame(row, fg_color="transparent")
        head.pack(fill="x")
        ctk.CTkLabel(head, text=title, font=self.f_body).pack(side="left")
        val = ctk.CTkLabel(head, text=str(var.get()), font=self.f_head, text_color="#1f5fbf")
        val.pack(side="right")

        def changed(v):
            var.set(int(round(float(v))))
            val.configure(text=str(var.get()))
            self._schedule_preview()

        s = ctk.CTkSlider(row, from_=1, to=10, number_of_steps=9, command=changed)
        s.set(var.get())
        s.pack(fill="x", pady=(2, 0))
        hint = ctk.CTkFrame(row, fg_color="transparent")
        hint.pack(fill="x")
        ctk.CTkLabel(hint, text=left, font=self.f_small, text_color="#777").pack(side="left")
        ctk.CTkLabel(hint, text=right, font=self.f_small, text_color="#777").pack(side="right")
        var._slider, var._label = s, val  # type: ignore[attr-defined]

    def _build_main(self) -> None:
        self.main = ctk.CTkFrame(self, fg_color="#e9edf3", corner_radius=0)
        self.main.grid(row=0, column=1, sticky="nsew")
        self.main.grid_columnconfigure((0, 1), weight=1, uniform="panels")
        self.main.grid_rowconfigure(0, weight=1)

        self.panels = []
        for i, title in enumerate(("Original", "Coloring page")):
            frame = ctk.CTkFrame(self.main, fg_color=PANEL_BG, corner_radius=10)
            frame.grid(row=0, column=i, sticky="nsew", padx=(14, 7) if i == 0 else (7, 14), pady=14)
            frame.grid_propagate(False)
            frame.grid_rowconfigure(1, weight=1)
            frame.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(frame, text=title, font=self.f_head).grid(row=0, column=0, pady=(10, 4))
            lbl = ctk.CTkLabel(frame, text="", fg_color="transparent")
            lbl.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
            self.panels.append((frame, lbl))

        self.hint = ctk.CTkLabel(
            self.panels[0][1],
            text="Click  “Open picture”\nor drop an image here",
            font=self.f_big, text_color="#777",
        )
        self.hint.place(relx=0.5, rely=0.5, anchor="center")
        self.main.bind("<Configure>", lambda _e: self._schedule_relayout())

    # ---------------------------------------------------------- settings UI
    def _reset(self) -> None:
        for var, v in ((self.detail_var, 5), (self.thick_var, 4)):
            var.set(v)
            var._slider.set(v)  # type: ignore[attr-defined]
            var._label.configure(text=str(v))  # type: ignore[attr-defined]
        self._schedule_preview()

    def _on_paper_change(self) -> None:
        for f in (self.orient_frame, self.scale_frame):
            f.pack_forget()
        if self.paper_var.get() == core.ORIGINAL:
            self.scale_hint.configure(text="Scale (1 = same size, 2 = twice as big)")
        else:
            self.scale_hint.configure(text="Scale (1 = fill the page, 0.5 = half size)")
            self.orient_frame.pack(fill="x")
        self.scale_frame.pack(fill="x", pady=(0, 4))
        self._update_output_info()

    def _parse_scale(self) -> float | None:
        try:
            v = float(self.scale_var.get().strip().replace(",", "."))
        except ValueError:
            return None
        return v if v > 0 and v == v and v != float("inf") else None

    def _current_plan(self) -> core.OutputPlan | None:
        if self.src is None:
            return None
        fmt = self.fmt_var.get()
        paper = self.paper_var.get()
        scale = self._parse_scale()
        if scale is None:
            return None
        return core.plan_output(self.src.size, paper, self.orient_var.get(), scale, force_paper=(fmt == "PDF"))

    def _update_output_info(self) -> None:
        paper = self.paper_var.get()
        if self._parse_scale() is None:
            self.info_label.configure(text="Please type a number bigger than 0.", text_color="#c0392b")
            return
        if self.src is None:
            self.info_label.configure(text="", text_color="#444")
            return
        plan = self._current_plan()
        if plan is None:
            return
        w, h = plan.image_size
        if plan.page_size:
            pw, ph = plan.page_size
            name = "A4" if paper in ("A4", core.ORIGINAL) else paper
            kind = "landscape" if pw > ph else "portrait"
            cm = lambda px: px / core.PRINT_DPI * 2.54  # noqa: E731
            text = f"Prints on {name} paper ({kind}). Picture: {cm(w):.1f} × {cm(h):.1f} cm."
            if (self._parse_scale() or 1) > 1:
                text += " It already fills the page (1 is the biggest)."
            if self.fmt_var.get() == "PDF" and paper == core.ORIGINAL:
                text += " PDF is always fitted to A4."
        else:
            text = f"Saved picture size: {w} × {h} px."
        color = "#444"
        if core.too_big(plan):
            text += "\nThis is a very big picture and may be slow."
            color = "#b9770e"
        self.info_label.configure(text=text, text_color=color)

    # --------------------------------------------------------------- opening
    def open_dialog(self) -> None:
        exts = " ".join(f"*{e}" for e in core.OPEN_EXTENSIONS)
        path = filedialog.askopenfilename(
            title="Choose a picture",
            filetypes=[("Pictures", exts), ("All files", "*.*")],
        )
        if path:
            self.load_path(path)

    def _on_drop(self, event) -> None:
        try:
            files = self.tk.splitlist(event.data)
        except Exception:
            files = [event.data]
        if files:
            self.load_path(files[0])

    def load_path(self, path: str) -> None:
        try:
            img = core.load_image(path)
        except Exception:
            messagebox.showerror("Paint4Kids", "Sorry, I could not open that picture.\nPlease try a JPG, PNG or similar file.")
            return
        self.src = img
        self.src_path = path
        self.prev_src = core.fit_preview_source(img, PREVIEW_LONG_SIDE)
        self.edges_prev = None
        self.hint.place_forget()
        self.save_btn.configure(state="normal")
        self.status.configure(text=os.path.basename(path))
        self.title(f"Paint4Kids {__version__} - {os.path.basename(path)}")
        self._update_output_info()
        self._show_images()
        self._start_preview()

    # --------------------------------------------------------------- preview
    def _schedule_preview(self) -> None:
        if self.prev_src is None:
            return
        if self._debounce:
            self.after_cancel(self._debounce)
        self._debounce = self.after(100, self._start_preview)

    def _start_preview(self) -> None:
        self._debounce = None
        if self.prev_src is None:
            return
        self._gen += 1
        gen, src = self._gen, self.prev_src
        detail, thick = self.detail_var.get(), self.thick_var.get()

        def work() -> None:
            out = core.compute_edges(src, detail, thick)
            self._ui_queue.put(lambda: self._preview_done(gen, out))

        threading.Thread(target=work, daemon=True).start()

    def _preview_done(self, gen: int, out: Image.Image) -> None:
        if gen != self._gen:
            return
        self.edges_prev = out
        self._show_images()

    def _schedule_relayout(self) -> None:
        if self._relayout_job:
            self.after_cancel(self._relayout_job)
        self._relayout_job = self.after(60, self._show_images)

    def _show_images(self) -> None:
        self._relayout_job = None
        if self.prev_src is None:
            return
        frame, lbl = self.panels[0]
        self.update_idletasks()
        bw = max(50, lbl.winfo_width() - 4)
        bh = max(50, lbl.winfo_height() - 4)
        iw, ih = self.prev_src.size
        f = min(bw / iw, bh / ih)
        size = (max(1, int(iw * f)), max(1, int(ih * f)))  # identical for both panels
        k = self._get_window_scaling()
        px = (max(1, int(size[0] * k)), max(1, int(size[1] * k)))

        for (_frame, label), img in zip(self.panels, (self.prev_src, self.edges_prev)):
            if img is None:
                label.configure(image=None, text="Working...", font=self.f_body)
                continue
            shown = img.convert("RGB").resize(px, Image.LANCZOS)
            ci = ctk.CTkImage(light_image=shown, dark_image=shown, size=size)
            label.configure(image=ci, text="")
            label._ci = ci  # keep a reference

    # ---------------------------------------------------------------- saving
    def save_dialog(self) -> None:
        if self.src is None or self._busy:
            return
        plan = self._current_plan()
        if plan is None:
            messagebox.showwarning("Paint4Kids", "Please type a scale number bigger than 0.")
            return
        fmt = self.fmt_var.get()
        ext = {"PNG": ".png", "JPG": ".jpg", "PDF": ".pdf"}[fmt]
        stem = os.path.splitext(os.path.basename(self.src_path or "picture"))[0]
        path = filedialog.asksaveasfilename(
            title="Save picture",
            defaultextension=ext,
            initialfile=f"{stem}_coloring{ext}",
            initialdir=os.path.dirname(self.src_path) if self.src_path else None,
            filetypes=[("PNG", "*.png"), ("JPG", "*.jpg *.jpeg"), ("PDF", "*.pdf")]
            if fmt == "PNG" else
            [("JPG", "*.jpg *.jpeg"), ("PNG", "*.png"), ("PDF", "*.pdf")]
            if fmt == "JPG" else
            [("PDF", "*.pdf"), ("PNG", "*.png"), ("JPG", "*.jpg *.jpeg")],
        )
        if not path:
            return
        pext = os.path.splitext(path)[1].lower()
        if pext not in (".png", ".jpg", ".jpeg", ".pdf"):
            path += ext
            pext = ext
        # The file type in the name wins, so the plan must match it.
        plan = core.plan_output(
            self.src.size, self.paper_var.get(), self.orient_var.get(), self._parse_scale(),
            force_paper=(pext == ".pdf"),
        )
        if core.too_big(plan) and not messagebox.askokcancel(
            "Paint4Kids",
            f"This picture will be very big ({plan.megapixels:.0f} megapixels) and may take a long time or fail.\n\nContinue?",
        ):
            return

        self._busy = True
        self.save_btn.configure(state="disabled", text="Saving...")
        self.status.configure(text="Saving, please wait...")
        src, detail, thick = self.src, self.detail_var.get(), self.thick_var.get()

        def work() -> None:
            try:
                out = core.render_output(src, plan, detail, thick)
                core.save_image(out, path)
                self._ui_queue.put(lambda: self._save_done(path, None))
            except Exception as e:  # noqa: BLE001
                err = e
                self._ui_queue.put(lambda: self._save_done(path, err))

        threading.Thread(target=work, daemon=True).start()

    def _save_done(self, path: str, err: Exception | None) -> None:
        self._busy = False
        self.save_btn.configure(state="normal", text="Save picture")
        if err is not None:
            self.status.configure(text="Could not save.")
            messagebox.showerror("Paint4Kids", f"Sorry, the picture could not be saved.\n\n{err}")
            return
        self.status.configure(text=f"Saved: {os.path.basename(path)}")
        if messagebox.askyesno("Paint4Kids", "Saved!\n\nShow the file in its folder?"):
            open_folder_of(path)

    # ------------------------------------------------------------- plumbing
    def _poll_ui_queue(self) -> None:
        try:
            while True:
                self._ui_queue.get_nowait()()
        except queue.Empty:
            pass
        self.after(40, self._poll_ui_queue)


def selftest(out_dir: str) -> int:
    """Check the packaged app works: GUI starts, every format saves.

    Writes selftest.txt into out_dir ("OK" or the error), because a windowed
    exe has no console to print to. Used by the GitHub Actions build.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    report = out / "selftest.txt"
    try:
        import numpy as np

        rng = np.random.default_rng(0)
        src_path = out / "input.jpg"
        Image.fromarray(rng.integers(0, 255, (300, 400, 3), dtype=np.uint8)).save(src_path)

        app = App()
        app.update()
        app.load_path(str(src_path))
        for _ in range(100):
            app.update()
            if app.edges_prev is not None:
                break
            app.after(30)
        assert app.edges_prev is not None, "preview was not produced"
        dnd = bool(getattr(app, "TkdndVersion", None))
        app.destroy()
        assert dnd, "drag and drop (tkdnd) did not load"

        src = core.load_image(str(src_path))
        for paper in ("A4", "Letter", core.ORIGINAL):
            for ext in (".png", ".jpg", ".pdf"):
                plan = core.plan_output(src.size, paper, scale=0.5, force_paper=(ext == ".pdf"))
                f = out / f"out_{paper.split()[0]}{ext}"
                core.save_image(core.render_output(src, plan, 5, 4), str(f))
                assert f.stat().st_size > 0, f
        report.write_text(f"OK {__version__}\n")
        return 0
    except Exception:
        report.write_text("FAIL\n" + traceback.format_exc())
        return 1


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--selftest"]:
        sys.exit(selftest(argv[1] if len(argv) > 1 else "selftest-out"))
    app = App()
    if argv and os.path.isfile(argv[0]):
        app.after(200, lambda: app.load_path(argv[0]))
    app.mainloop()
