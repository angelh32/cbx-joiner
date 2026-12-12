import zipfile

import pytest

tk = pytest.importorskip("tkinter")

from cbz_wrap.gui.app import CbzWrapApp


def test_app_has_read_and_compile_tabs():
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"Tk is unavailable: {exc}")

    root.withdraw()
    try:
        app = CbzWrapApp(root)
        root.update_idletasks()

        assert app.notebook.index("end") == 2
        assert app.notebook.tab(0, "text") == "Read"
        assert app.notebook.tab(1, "text") == "Compile"
        assert app.read_tab.tree is not None
        assert app.compile_tab.chapter_list is not None
    finally:
        root.destroy()


def test_compile_list_shows_file_names_and_keeps_full_paths(tmp_path, monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"Tk is unavailable: {exc}")

    root.withdraw()
    try:
        app = CbzWrapApp(root)
        chapters = [
            str(tmp_path / "Series Ch.01.cbz"),
            str(tmp_path / "Series Ch.02.cbz"),
        ]
        monkeypatch.setattr(
            "cbz_wrap.gui.app.filedialog.askopenfilenames",
            lambda **kwargs: chapters,
        )

        app.compile_tab._add_chapters()

        assert list(app.compile_tab.chapter_list.get(0, "end")) == [
            "Series Ch.01.cbz",
            "Series Ch.02.cbz",
        ]
        assert app.compile_tab.chapter_paths == chapters
        assert app.compile_tab.status_var.get() == "2 chapter(s) selected."

        app.compile_tab.chapter_list.selection_set(0)
        app.compile_tab._remove_selected()

        assert app.compile_tab.chapter_paths == chapters[1:]
        assert list(app.compile_tab.chapter_list.get(0, "end")) == [
            "Series Ch.02.cbz"
        ]
    finally:
        root.destroy()


def test_read_tab_previews_selected_image(tmp_path):
    pytest.importorskip("PIL")
    from PIL import Image

    archive = tmp_path / "sample.cbz"
    image_path = tmp_path / "page.png"
    Image.new("RGB", (640, 960), "red").save(image_path)
    with zipfile.ZipFile(archive, "w") as source:
        source.write(image_path, "ch/001.png")
        source.writestr("ch/002.txt", b"notes")

    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"Tk is unavailable: {exc}")

    root.withdraw()
    try:
        app = CbzWrapApp(root)
        read_tab = app.read_tab
        read_tab.archive_var.set(str(archive))
        read_tab._load()
        root.update_idletasks()

        image_item = next(
            item
            for item, entry in read_tab._item_paths.items()
            if entry == "ch/001.png"
        )
        text_item = next(
            item
            for item, entry in read_tab._item_paths.items()
            if entry == "ch/002.txt"
        )

        read_tab.tree.selection_set(image_item)
        read_tab._on_select()

        assert read_tab._preview_photo is not None
        assert read_tab._preview_photo.width() <= 320
        assert read_tab._preview_photo.height() <= 480
        assert "001.png · 640×960" in read_tab.preview_info_var.get()

        read_tab.tree.selection_set(text_item)
        read_tab._on_select()

        assert read_tab._preview_photo is None
        assert read_tab.preview_label.cget("text") == "Select an image file."
    finally:
        root.destroy()
