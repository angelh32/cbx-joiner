# cbz-wrap

A small Python package with a command-line interface, a Tkinter GUI, and a pytest test suite.

## Layout

```
.
├── AGENTS.md                 # Instructions for coding agents
├── README.md                 # This file
├── pyproject.toml            # Project, build, console script, and pytest config
├── src/
│   └── cbz_wrap/
│       ├── __init__.py       # Package marker
│       ├── __main__.py       # Enables `python -m cbz_wrap`
│       ├── main.py           # CLI entry point
│       ├── path_tools.py     # Path helpers
│       ├── read_zip.py       # Reading, creating, and compiling archives
│       └── gui/
│           ├── __init__.py
│           ├── __main__.py   # Enables `python -m cbz_wrap.gui`
│           ├── app.py        # Tkinter window and tabs
│           └── controller.py # GUI-independent validation and operations
├── test/                     # pytest suite
└── test-data/                # Sample CBZ fixtures
```

## Setup

Create and activate a virtual environment, then install the package in editable mode:

```sh
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -e ".[dev,gui]"
```

Activating the venv puts the `cbz-wrap` command on your `PATH`. If you prefer not to activate it, call `venv/bin/cbz-wrap ...` from the project directory instead. Re-run `pip install -e .` after changing `pyproject.toml`.

## Run the tests

With the venv activated:

```sh
python -m pytest
```

Or without activating it:

```sh
venv/bin/python -m pytest
```

## Use the CLI

With the venv activated, use `cbz-wrap` from any directory. Without activating, use `venv/bin/cbz-wrap` from the project directory. `python -m cbz_wrap` works either way.

List the files in one archive as a tree with `-r` (this ignores `-o`, `-f` and `-s`):

```sh
cbz-wrap -r "test-data/Sample Series/Series Ch.01.0.cbz"
```

Example tree output:

```text
Series Ch.25.0.cbz
└── Series 25
    ├── Series-25-Pg1.jpg
    ├── Series-25-Pg2.jpg
    └── ...
```

Compile several chapters into one archive with `-o` and `-f`:

```sh
cbz-wrap -o compiled.cbz \
  -f "test-data/Sample Series/Series Ch.25.0.cbz" \
     "test-data/Sample Series/Series Ch.25.1.cbz"
```

`-f` takes space-separated file paths. `.cba`, `.cbz`, and `.zip` are all ZIP containers and work the same way.

Add `-s`/`--simplify` to rename chapters and pages while compiling. For example, `Series Ch.01/Series Ch.01-Pg18.jpg` becomes `01-chapter/018.jpg`:

```sh
cbz-wrap -s -o compiled.cbz \
  -f "test-data/Sample Series/Series Ch.25.0.cbz" \
     "test-data/Sample Series/Series Ch.25.1.cbz"
```

Simplified chapter folders use the chapter number with a `-chapter` suffix, and
decimals are preserved — for example, `Series Ch.25.0` becomes
`25.0-chapter`.

During compilation only image files are copied (jpg/jpeg, png, webp, gif, bmp,
tif/tiff, avif). Nested folders from each chapter are flattened into one folder
named after that chapter's archive. If two images end up with the same name,
the later one gets `_2`, `_3`, and so on.

Running with no arguments prints the help text. Relative paths are resolved against the current working directory.

## GUI

The GUI uses Tkinter, which is part of the standard library but requires a Python
build that includes Tk. Check your interpreter with:

```sh
python -c "import tkinter; print(tkinter.TkVersion)"
```

If that reports `No module named '_tkinter'`, install a Python distribution with
Tk support (for example the python.org installer or Homebrew's `python-tk`) and
recreate the venv.

Launch the GUI with the venv activated:

```sh
cbz-wrap-gui
# or
python -m cbz_wrap.gui
```

The **Read** tab opens an archive, displays its contents as a tree, and shows a
preview of the selected image on the right (up to 320×480). The **Compile** tab
lets you add chapter archives, choose an output file, optionally enable
simplified names, and compile them into one archive. You can also drag
CBZ/CBA/ZIP files from Finder or Explorer onto the chapter list.
