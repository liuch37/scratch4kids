# scratch4kids

Windows computer vision apps.

# Paint4Kids

<img src="assets/paint4kids.png" width="96" align="right" alt="Paint4Kids icon">

Paint4Kids turns a cartoon picture into a clean **coloring page**: black outlines on a white background, ready to print on A4 or US Letter paper, cut out and color in.

- Side-by-side view of the original and the coloring page, updated live
- **Detail** and **Line thickness** sliders (1 to 10)
- Print-ready output for A4 or Letter at 300 DPI, or any pixel size
- Saves as PNG, JPG or PDF
- Opens JPG, PNG, BMP, GIF, TIFF, WEBP and iPhone HEIC pictures
- One `.exe` file for Windows, no install needed

---

## Contents

- [For users: get and use the app](#for-users-get-and-use-the-app)
  - [Download (Windows)](#download-windows)
  - [How to use](#how-to-use)
  - [Settings explained](#settings-explained)
  - [Tips and troubleshooting](#tips-and-troubleshooting)
- [For developers](#for-developers)
  - [Set up and run from source](#set-up-and-run-from-source)
  - [Project layout](#project-layout)
  - [How it works](#how-it-works)
  - [Tests](#tests)
  - [Build the Windows exe (GitHub Actions)](#build-the-windows-exe-github-actions)
  - [Release a new version](#release-a-new-version)
  - [Build locally](#build-locally)
  - [Update dependencies](#update-dependencies)
- [License](#license)

---

## For users: get and use the app

### Download (Windows)

1. Go to the [**Releases** page](https://github.com/liuch37/scratch4kids/releases/latest).
2. Under **Assets**, click **`Paint4Kids.exe`** to download it.
3. Move it somewhere easy to find, for example the Desktop.
4. Double-click **Paint4Kids.exe**.

**The first time you run it**, Windows may show a blue box saying *"Windows protected your PC"*. This appears because the app is not signed with a paid certificate. Click **More info**, then **Run anyway**. Windows remembers this choice.

The app takes a few seconds to open. It unpacks itself each time it starts.

To update, download the new `Paint4Kids.exe` from the Releases page and replace the old one.

### How to use

The steps are numbered in the app's left panel.

1. **Open picture.** Click the blue button, or drag a picture file onto the window.
2. **Adjust the lines.** Move the **Detail** and **Line thickness** sliders. The right side shows the coloring page as you go. Click **Reset** to go back to the starting values.
3. **Choose the size.**
   - **A4** or **Letter**: the picture is fitted onto the page. Use **Scale** to make it smaller on the page (see below).
   - **Original size**: the picture keeps its own size in pixels, times **Scale**.
4. **Save.** Choose **PNG**, **JPG** or **PDF**, then click the green **Save picture** button. The app can open the folder for you afterwards.

Then print the file. In the print dialog, choose **"Actual size"** or **100%** rather than "Fit", so the margins stay as planned.

### Settings explained

| Setting | What it does |
|---|---|
| **Detail** (1 to 10) | 1 keeps only the main outlines. 10 draws many small lines. Start at 5. |
| **Line thickness** (1 to 10) | 1 is thin, 10 is bold. Bolder lines are easier for kids to color inside and to cut along. |
| **A4 / Letter / Original size** | The paper the picture is prepared for. |
| **Page direction** | For A4 or Letter. **Auto** picks portrait for tall pictures and landscape for wide ones. |
| **Scale**, on A4 or Letter | 1 fills the page (10 mm margins). 0.5 makes the drawing half as big, centered. Values above 1 count as 1, so nothing runs off the paper. Lines keep the same printed thickness at any scale. |
| **Scale**, on Original size | Multiplies the picture's pixel size. 2 is twice as big, 0.5 half as big. There is no maximum, but the app warns above 100 megapixels. |
| **PNG / JPG / PDF** | PNG gives the sharpest lines and is recommended. JPG makes smaller files. A PDF is always one page; with **Original size** it is fitted to A4. |

The text under the size options shows how big the picture will be: centimetres on paper, or pixels for Original size.

### Tips and troubleshooting

- **Best pictures:** cartoons and drawings with clear outlines and flat colors. Real photos work too, but give rougher lines, because shading and texture do not have clear edges.
- **Too many small lines or dots:** lower **Detail**.
- **Outlines have gaps:** raise **Detail** or **Line thickness**.
- **Small details such as eyes fill in black** when the picture is small on the page: lower **Line thickness**.
- **"Sorry, I could not open that picture":** the file may be damaged or an unusual type. Open it in another program and save it as JPG or PNG.
- **The app does not open:** see the "Windows protected your PC" note above. Some antivirus programs check new `.exe` files for a while first; wait a moment and try again.

---

## For developers

### Set up and run from source

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/). uv installs the pinned Python (3.12, from `.python-version`) and the exact dependency versions in `uv.lock`. It works the same on macOS, Windows and Linux.

```bash
git clone https://github.com/liuch37/scratch4kids.git
cd scratch4kids
uv sync                          # create .venv with everything
uv run python -m paint4kids      # start the app
```

You can also open a picture straight away:

```bash
uv run python -m paint4kids path/to/picture.png
```

Without uv:

```bash
python3.12 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
python -m paint4kids
```

### Project layout

```
paint4kids/
  core.py          image processing: load, edge detection, page sizing, saving (no GUI)
  app.py           CustomTkinter window, live preview, save dialog, --selftest
  __init__.py      __version__
  __main__.py      `python -m paint4kids`
run_paint4kids.py  entry point for PyInstaller
paint4kids.spec    PyInstaller build recipe (one-file, windowed, with icon)
assets/            app icon (.png, .ico)
scripts/
  make_icon.py     redraws the icon
tests/             pytest tests (core logic, GUI, self-test)
.github/workflows/
  build-windows.yml  builds, tests and releases Paint4Kids.exe
pyproject.toml     project metadata and dependencies
uv.lock            exact pinned versions (uv)
requirements*.txt  the same pins exported for pip
```

### How it works

The processing is in `paint4kids/core.py`. The GUI calls it but contains no image logic.

1. **Load.** Pillow opens the file, applies phone rotation (EXIF), and flattens transparency onto white. HEIC support comes from `pillow-heif`.
2. **Detect edges at a fixed working size.** The picture is resized to 1000 px on its long side (`DETECT_LONG_SIDE`). It is converted to Lab color, lightly blurred, and run through Canny edge detection on each Lab channel. Using Lab finds borders between colors of similar brightness, such as yellow on light blue. **Detail** sets the Canny thresholds. Small gaps are closed so outlines can be cut along, and specks are removed; lower Detail removes more of them.
3. **Draw at the output size.** The line map is resized to the output size, then thickened by **Line thickness**. On paper, thickness is measured against the full-page size, so lines print equally thick at any Scale. A slight blur smooths the line edges.
4. **Invert and place.** Lines become black on white. For A4 or Letter, the drawing is centered on a 300 DPI white page with 10 mm margins.

Detection always runs at the same working size, so the preview and the saved file look the same at any output size. Both use `compute_edges`; the preview just draws smaller.

The GUI runs the preview on a background thread, 100 ms after the last slider change, so the window never freezes. Saving also runs in the background. Drag-and-drop uses `tkinterdnd2`.

### Tests

```bash
uv run pytest
```

- `tests/test_core.py` covers edge output, the Detail and Thickness effects, preview/output consistency on a soft photo-like image, page sizing and scale, printed line width, saving all formats, transparency, and that the version in `pyproject.toml` matches `paint4kids/__init__.py`.
- `tests/test_app.py` checks the GUI controls are actually visible on screen, the info text, and the full `--selftest`. These tests skip when there is no display.

The built app also has a self-test, which CI runs against the real `.exe`:

```bash
uv run python -m paint4kids --selftest out-folder
```

It starts the window, makes a preview, checks drag-and-drop loaded, and saves every paper and format combination. It writes `OK <version>`, or the error, to `out-folder/selftest.txt` and exits 0 on success.

### Build the Windows exe (GitHub Actions)

A Windows `.exe` can't be built on a Mac: PyInstaller only builds for the system it runs on. `.github/workflows/build-windows.yml` builds it on a GitHub-hosted Windows machine.

| Trigger | What happens |
|---|---|
| Push to `main`, pull request, or **Run workflow** button | Install from `uv.lock`, run the tests, build `Paint4Kids.exe`, run its self-test, upload it as the **Paint4Kids-windows** artifact |
| Push a tag `v*`, for example `v0.2.0` | All of the above, plus check that the tag matches the app version, then publish a **GitHub Release** with `Paint4Kids.exe` attached |

To get a test build without releasing, open the repo's **Actions** tab, open the latest **Build Windows exe** run, and download **Paint4Kids-windows** under *Artifacts*. It downloads as a zip containing the exe. Artifacts expire after 90 days; Releases don't.

### Release a new version

1. Set the same new version in **both** `pyproject.toml` (`version = "0.2.0"`) and `paint4kids/__init__.py` (`__version__ = "0.2.0"`). A test fails if they differ.
2. Refresh the lock file and run the tests:
   ```bash
   uv lock
   uv run pytest
   ```
3. Commit, tag and push:
   ```bash
   git commit -am "Release 0.2.0"
   git tag v0.2.0
   git push origin main v0.2.0
   ```
4. Wait for the **Build Windows exe** run to finish. The release appears at <https://github.com/liuch37/scratch4kids/releases> with `Paint4Kids.exe`.

If the tag and version differ, the build stops before publishing. To fix it, delete the tag (`git tag -d v0.2.0 && git push origin :refs/tags/v0.2.0`), correct the version, and tag again.

### Build locally

```bash
uv run pyinstaller paint4kids.spec --noconfirm
```

The result goes to `dist/`: `Paint4Kids.exe` on Windows, or a `Paint4Kids` binary on macOS, which is useful for checking that the bundle works. Check it with:

```bash
dist/Paint4Kids --selftest /tmp/p4k-selftest && cat /tmp/p4k-selftest/selftest.txt
```

To change the icon, edit `scripts/make_icon.py` and run `uv run python scripts/make_icon.py`.

### Update dependencies

Dependencies are declared in `pyproject.toml`. Development tools (pytest, PyInstaller) are in the `dev` group. After changing them:

```bash
uv lock                 # or `uv lock --upgrade` to move to newer versions
uv sync
uv run pytest
uv export --no-dev --no-hashes --no-emit-project -o requirements.txt
uv export --only-dev --no-hashes -o requirements-dev.txt
```

Commit `pyproject.toml`, `uv.lock` and both requirements files together. CI installs with `uv sync --locked`, which fails if `uv.lock` doesn't match `pyproject.toml`.

---

## License

[Apache License 2.0](LICENSE)
