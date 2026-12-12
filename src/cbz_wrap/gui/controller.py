"""GUI-independent operations used by the Tkinter front end."""

from pathlib import Path

from ..read_zip import add_files_from_chapters, load_archive


class ValidationError(ValueError):
    """Raised when GUI input is invalid."""


def read_archive(path):
    """Return ``(file_names, tree)`` for an archive, or raise ValidationError."""
    if not path:
        raise ValidationError("Choose an archive to read.")

    archive_path = Path(path)
    if not archive_path.is_file():
        raise ValidationError(f"Archive not found: {archive_path}")

    return load_archive(archive_path)


def compile_chapters(output, chapters, simplify=False):
    """Validate GUI input and compile chapters into ``output``."""
    if not output:
        raise ValidationError("Choose an output archive.")

    chapter_paths = [Path(chapter) for chapter in chapters]
    if not chapter_paths:
        raise ValidationError("Add at least one chapter archive.")

    for chapter_path in chapter_paths:
        if not chapter_path.is_file():
            raise ValidationError(f"Chapter archive not found: {chapter_path}")

    return add_files_from_chapters(
        Path(output), chapter_paths, simplify=simplify
    )
