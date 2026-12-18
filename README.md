# scratch4kids

Windows computer vision apps.

## Paint4Kids

Turns a cartoon image into clean black-on-white edges, so it can be printed and colored.

### Run from source (macOS / Linux / Windows)

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/). It installs the right Python (3.12) and all dependencies by itself.

```
git clone https://github.com/liuch37/scratch4kids.git
cd scratch4kids
uv sync
uv run pytest
```

Without uv: `python -m venv .venv`, activate it, then `pip install -r requirements.txt -r requirements-dev.txt`.

### Run the app

```
uv run python -m paint4kids
```

You can also pass an image path: `uv run python -m paint4kids picture.png`.

### Updating dependencies

Edit `pyproject.toml`, then run:

```
uv lock
uv export --no-dev --no-hashes --no-emit-project -o requirements.txt
uv export --only-dev --no-hashes -o requirements-dev.txt
```
