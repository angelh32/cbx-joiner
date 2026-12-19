import zipfile

import pytest

from cbz_wrap.gui.controller import (
    ValidationError,
    compile_chapters,
    read_archive,
)


def make_zip(path, entries):
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in entries:
            archive.writestr(name, data)


def test_read_archive_returns_files_and_tree(tmp_path):
    archive = tmp_path / "pages.cbz"
    make_zip(archive, [("sub/001.jpg", b"one"), ("002.jpg", b"two")])

    files, tree = read_archive(archive)

    assert files == ["sub/001.jpg", "002.jpg"]
    assert tree == {"sub": {"001.jpg": {}}, "002.jpg": {}}


def test_read_archive_requires_a_path():
    with pytest.raises(ValidationError, match="Choose an archive"):
        read_archive("")


def test_read_archive_rejects_missing_file(tmp_path):
    with pytest.raises(ValidationError, match="Archive not found"):
        read_archive(tmp_path / "missing.cbz")


def test_compile_chapters_creates_archive(tmp_path):
    chapter = tmp_path / "Series Ch.01.cbz"
    make_zip(chapter, [("Series Ch.01/Series Ch.01-Pg18.jpg", b"one")])
    output = tmp_path / "compiled.cbz"

    result = compile_chapters(output, [chapter], simplify=True)

    assert result == output
    with zipfile.ZipFile(output) as archive:
        assert archive.namelist() == ["01-chapter/018.jpg"]
        assert archive.read("01-chapter/018.jpg") == b"one"


def test_compile_chapters_requires_output():
    with pytest.raises(ValidationError, match="output archive"):
        compile_chapters("", [])


def test_compile_chapters_requires_chapters(tmp_path):
    with pytest.raises(ValidationError, match="at least one chapter"):
        compile_chapters(tmp_path / "out.cbz", [])


def test_compile_chapters_rejects_missing_chapter(tmp_path):
    missing = tmp_path / "missing.cbz"

    with pytest.raises(ValidationError, match="Chapter archive not found"):
        compile_chapters(tmp_path / "out.cbz", [missing])
