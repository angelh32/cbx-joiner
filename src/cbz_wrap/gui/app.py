"""Tkinter interface for cbz-wrap."""

import io
import queue
import threading
import tkinter as tk
import zipfile
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..read_zip import IMAGE_EXTENSIONS
from .controller import compile_chapters, read_archive

try:
    from PIL import Image, ImageOps, ImageTk, UnidentifiedImageError
except ImportError:  # previews are optional without Pillow
    Image = None
    ImageOps = None
    ImageTk = None
    UnidentifiedImageError = OSError

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except ImportError:  # GUI still works without drag and drop
    DND_FILES = None
    TkinterDnD = None

ARCHIVE_TYPES = [
    ("Comic archives", "*.cbz *.cba *.zip"),
    ("All files", "*.*"),
]
ARCHIVE_SUFFIXES = {".cba", ".cbz", ".zip"}
PREVIEW_MAX_SIZE = (320, 480)
PREVIEW_PLACEHOLDER = "Select an image"


class ReadTab(ttk.Frame):
    """Archive picker and tree view."""

    def __init__(self, master):
        super().__init__(master, padding=10)
        self.archive_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Choose an archive to view.")
        self.preview_info_var = tk.StringVar(value="")
        self._archive_path = None
        self._item_paths = {}
        self._preview_photo = None
        self._build()

    def _build(self):
        form = ttk.Frame(self)
        form.pack(fill="x")

        ttk.Label(form, text="Archive:").pack(side="left")
        ttk.Entry(form, textvariable=self.archive_var).pack(
            side="left", fill="x", expand=True, padx=(6, 6)
        )
        ttk.Button(form, text="Browse...", command=self._browse).pack(side="left")
        ttk.Button(form, text="Load", command=self._load).pack(
            side="left", padx=(6, 0)
        )

        content = ttk.Panedwindow(self, orient="horizontal")
        content.pack(fill="both", expand=True, pady=(10, 6))

        tree_frame = ttk.Frame(content)
        self.tree = ttk.Treeview(tree_frame, show="tree")
        scrollbar = ttk.Scrollbar(
            tree_frame, orient="vertical", command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        content.add(tree_frame, weight=3)

        preview_frame = ttk.LabelFrame(
            content, text="Preview", padding=8, width=340, height=480
        )
        preview_frame.pack_propagate(False)
        self.preview_label = ttk.Label(
            preview_frame,
            text=PREVIEW_PLACEHOLDER,
            anchor="center",
            justify="center",
        )
        self.preview_label.pack(fill="both", expand=True)
        ttk.Label(
            preview_frame, textvariable=self.preview_info_var, anchor="center"
        ).pack(fill="x", pady=(6, 0))
        content.add(preview_frame, weight=0)

        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        ttk.Label(self, textvariable=self.status_var).pack(fill="x")

    def _browse(self):
        filename = filedialog.askopenfilename(
            parent=self, title="Open archive", filetypes=ARCHIVE_TYPES
        )
        if filename:
            self.archive_var.set(filename)
            self._load()

    def _load(self):
        self._clear_preview()
        self._archive_path = None
        self._item_paths.clear()
        try:
            files, tree = read_archive(self.archive_var.get())
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            self.status_var.set("Could not read archive.")
            messagebox.showerror("cbz-wrap", str(exc), parent=self)
            return

        self._archive_path = Path(self.archive_var.get())
        self.tree.delete(*self.tree.get_children())
        self._insert_tree("", tree)
        self.status_var.set(f"{len(files)} file(s) in archive.")

    def _insert_tree(self, parent, tree, prefix=""):
        for name, children in sorted(tree.items()):
            entry = f"{prefix}/{name}" if prefix else name
            item = self.tree.insert(parent, "end", text=name, open=True)
            self._item_paths[item] = entry
            if children:
                self._insert_tree(item, children, entry)

    def _on_select(self, event=None):
        selection = self.tree.selection()
        if not selection:
            self._clear_preview()
            return

        entry = self._item_paths.get(selection[0])
        if not entry or Path(entry).suffix.lower() not in IMAGE_EXTENSIONS:
            self._clear_preview("Select an image file.")
            return

        self._show_preview(entry)

    def _show_preview(self, entry):
        if self._archive_path is None or Image is None:
            self._clear_preview("Preview unavailable.")
            return

        try:
            with zipfile.ZipFile(self._archive_path) as archive:
                data = archive.read(entry)
            image = Image.open(io.BytesIO(data))
            image = ImageOps.exif_transpose(image)
            original_size = image.size
            image.thumbnail(self._preview_bounds(), Image.Resampling.LANCZOS)
            if image.mode not in ("RGB", "RGBA"):
                image = image.convert("RGBA")
            photo = ImageTk.PhotoImage(image)
        except (
            UnidentifiedImageError,
            OSError,
            KeyError,
            RuntimeError,
            ValueError,
            zipfile.BadZipFile,
        ):
            self._clear_preview("Preview unavailable.")
            return

        self.preview_label.configure(image=photo, text="")
        self._preview_photo = photo
        self.preview_info_var.set(
            f"{Path(entry).name} · {original_size[0]}×{original_size[1]}"
        )

    def _preview_bounds(self):
        width, height = PREVIEW_MAX_SIZE
        label_width = self.preview_label.winfo_width()
        label_height = self.preview_label.winfo_height()
        if label_width > 1:
            width = min(width, label_width)
        if label_height > 1:
            height = min(height, label_height)
        return width, height

    def _clear_preview(self, message=PREVIEW_PLACEHOLDER):
        self.preview_label.configure(image="", text=message)
        self._preview_photo = None
        self.preview_info_var.set("")


class CompileTab(ttk.Frame):
    """Chapter list, output picker, and compile controls."""

    def __init__(self, master):
        super().__init__(master, padding=10)
        self.output_var = tk.StringVar()
        self.simplify_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(
            value="Add chapters and choose an output archive."
        )
        self.chapter_paths = []
        self._queue = queue.Queue()
        self._build()

    def _build(self):
        chapters_frame = ttk.Frame(self)
        chapters_frame.pack(fill="both", expand=True, pady=(10, 6))
        ttk.Label(
            chapters_frame, text="Chapters (drop files here):"
        ).pack(anchor="w")

        list_frame = ttk.Frame(chapters_frame)
        list_frame.pack(fill="both", expand=True)

        self.chapter_list = tk.Listbox(list_frame, selectmode="extended")
        scrollbar = ttk.Scrollbar(
            list_frame, orient="vertical", command=self.chapter_list.yview
        )
        self.chapter_list.configure(yscrollcommand=scrollbar.set)
        self.chapter_list.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        if DND_FILES is not None:
            try:
                self.chapter_list.drop_target_register(DND_FILES)
                self.chapter_list.dnd_bind("<<Drop>>", self._on_drop)
            except tk.TclError:
                pass

        buttons = ttk.Frame(chapters_frame)
        buttons.pack(fill="x", pady=(6, 0))
        ttk.Button(buttons, text="Add files...", command=self._add_chapters).pack(
            side="left"
        )
        ttk.Button(
            buttons, text="Remove selected", command=self._remove_selected
        ).pack(side="left", padx=(6, 0))
        ttk.Button(buttons, text="Clear", command=self._clear_chapters).pack(
            side="left", padx=(6, 0)
        )

        ttk.Checkbutton(
            self,
            text="Simplify chapter and page names",
            variable=self.simplify_var,
        ).pack(anchor="w", pady=(4, 6))

        output_row = ttk.Frame(self)
        output_row.pack(fill="x", pady=(0, 6))

        ttk.Label(output_row, text="Output:").pack(side="left")
        ttk.Entry(output_row, textvariable=self.output_var).pack(
            side="left", fill="x", expand=True, padx=(6, 6)
        )
        ttk.Button(
            output_row, text="Save as...", command=self._browse_output
        ).pack(side="left")
        self.compile_button = ttk.Button(
            output_row, text="Compile", command=self._start_compile
        )
        self.compile_button.pack(side="left", padx=(6, 0))

        ttk.Label(self, textvariable=self.status_var).pack(fill="x", pady=(6, 0))

    def _browse_output(self):
        filename = filedialog.asksaveasfilename(
            parent=self,
            title="Save compiled archive",
            defaultextension=".cbz",
            filetypes=ARCHIVE_TYPES,
        )
        if filename:
            self.output_var.set(filename)

    def _add_chapters(self):
        filenames = filedialog.askopenfilenames(
            parent=self, title="Add chapter archives", filetypes=ARCHIVE_TYPES
        )
        self._add_paths(filenames)

    def _on_drop(self, event):
        paths = self.tk.splitlist(event.data)
        archives = [
            path
            for path in paths
            if Path(path).suffix.lower() in ARCHIVE_SUFFIXES
        ]
        self._add_paths(archives)

    def _add_paths(self, filenames):
        existing = set(self.chapter_paths)
        for filename in filenames:
            path = Path(filename)
            key = str(path)
            if key not in existing:
                self.chapter_paths.append(key)
                self.chapter_list.insert("end", path.name)
                existing.add(key)
        self._refresh_status()

    def _remove_selected(self):
        for index in reversed(self.chapter_list.curselection()):
            self.chapter_list.delete(index)
            del self.chapter_paths[index]
        self._refresh_status()

    def _clear_chapters(self):
        self.chapter_list.delete(0, "end")
        self.chapter_paths.clear()
        self._refresh_status()

    def _refresh_status(self):
        count = len(self.chapter_paths)
        self.status_var.set(f"{count} chapter(s) selected.")

    def _start_compile(self):
        output = self.output_var.get()
        chapters = list(self.chapter_paths)
        simplify = self.simplify_var.get()

        self.compile_button.config(state="disabled")
        self.status_var.set("Compiling...")
        threading.Thread(
            target=self._compile_worker,
            args=(output, chapters, simplify),
            daemon=True,
        ).start()
        self.after(100, self._poll_compile)

    def _compile_worker(self, output, chapters, simplify):
        try:
            result = compile_chapters(output, chapters, simplify=simplify)
        except Exception as exc:
            self._queue.put(("error", exc))
        else:
            self._queue.put(("ok", result))

    def _poll_compile(self):
        try:
            status, payload = self._queue.get_nowait()
        except queue.Empty:
            self.after(100, self._poll_compile)
            return

        self.compile_button.config(state="normal")
        if status == "ok":
            self.status_var.set(f"Created {payload}")
            messagebox.showinfo("cbz-wrap", f"Created {payload}", parent=self)
        else:
            self.status_var.set("Compile failed.")
            messagebox.showerror("cbz-wrap", str(payload), parent=self)


class CbzWrapApp:
    """Main application window with Read and Compile tabs."""

    def __init__(self, root):
        self.root = root
        root.title("cbz-wrap")
        root.geometry("1000x700")
        root.minsize(700, 550)

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=8)

        self.read_tab = ReadTab(self.notebook)
        self.compile_tab = CompileTab(self.notebook)
        self.notebook.add(self.read_tab, text="Read")
        self.notebook.add(self.compile_tab, text="Compile")


def main():
    if TkinterDnD is not None:
        try:
            root = TkinterDnD.Tk()
        except (RuntimeError, tk.TclError):
            root = tk.Tk()
    else:
        root = tk.Tk()
    CbzWrapApp(root)
    root.mainloop()
