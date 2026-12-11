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
