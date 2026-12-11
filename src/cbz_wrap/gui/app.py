"""Tkinter interface for cbz-wrap."""

import queue
import threading
import tkinter as tk
import zipfile
from tkinter import filedialog, messagebox, ttk

from .controller import compile_chapters, read_archive

ARCHIVE_TYPES = [
    ("Comic archives", "*.cbz *.cba *.zip"),
    ("All files", "*.*"),
]


class ReadTab(ttk.Frame):
    """Archive picker and tree view."""

    def __init__(self, master):
        super().__init__(master, padding=10)
        self.archive_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Choose an archive to view.")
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

        tree_frame = ttk.Frame(self)
        tree_frame.pack(fill="both", expand=True, pady=(10, 6))

        self.tree = ttk.Treeview(tree_frame, show="tree")
        scrollbar = ttk.Scrollbar(
            tree_frame, orient="vertical", command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        ttk.Label(self, textvariable=self.status_var).pack(fill="x")

    def _browse(self):
        filename = filedialog.askopenfilename(
            parent=self, title="Open archive", filetypes=ARCHIVE_TYPES
        )
        if filename:
            self.archive_var.set(filename)
            self._load()

    def _load(self):
        try:
            files, tree = read_archive(self.archive_var.get())
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            self.status_var.set("Could not read archive.")
            messagebox.showerror("cbz-wrap", str(exc), parent=self)
            return

        self.tree.delete(*self.tree.get_children())
        self._insert_tree("", tree)
        self.status_var.set(f"{len(files)} file(s) in archive.")

    def _insert_tree(self, parent, tree):
        for name, children in sorted(tree.items()):
            item = self.tree.insert(parent, "end", text=name, open=True)
            if children:
                self._insert_tree(item, children)


class CompileTab(ttk.Frame):
    """Chapter list, output picker, and compile controls."""

    def __init__(self, master):
        super().__init__(master, padding=10)
        self.output_var = tk.StringVar()
        self.simplify_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(
            value="Add chapters and choose an output archive."
        )
        self._queue = queue.Queue()
        self._build()

    def _build(self):
        output_form = ttk.Frame(self)
        output_form.pack(fill="x")

        ttk.Label(output_form, text="Output:").pack(side="left")
        ttk.Entry(output_form, textvariable=self.output_var).pack(
            side="left", fill="x", expand=True, padx=(6, 6)
        )
        ttk.Button(
            output_form, text="Save as...", command=self._browse_output
        ).pack(side="left")

        chapters_frame = ttk.Frame(self)
        chapters_frame.pack(fill="both", expand=True, pady=(10, 6))
        ttk.Label(chapters_frame, text="Chapters:").pack(anchor="w")

        list_frame = ttk.Frame(chapters_frame)
        list_frame.pack(fill="both", expand=True)

        self.chapter_list = tk.Listbox(list_frame, selectmode="extended")
        scrollbar = ttk.Scrollbar(
            list_frame, orient="vertical", command=self.chapter_list.yview
        )
        self.chapter_list.configure(yscrollcommand=scrollbar.set)
        self.chapter_list.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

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

        self.compile_button = ttk.Button(
            self, text="Compile", command=self._start_compile
        )
        self.compile_button.pack(anchor="w")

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
        existing = set(self.chapter_list.get(0, "end"))
        for filename in filenames:
            if filename not in existing:
                self.chapter_list.insert("end", filename)
                existing.add(filename)
        self._refresh_status()

    def _remove_selected(self):
        for index in reversed(self.chapter_list.curselection()):
            self.chapter_list.delete(index)
        self._refresh_status()

    def _clear_chapters(self):
        self.chapter_list.delete(0, "end")
        self._refresh_status()

    def _refresh_status(self):
        count = self.chapter_list.size()
        self.status_var.set(f"{count} chapter(s) selected.")

    def _start_compile(self):
        output = self.output_var.get()
        chapters = list(self.chapter_list.get(0, "end"))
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
        root.geometry("900x600")
        root.minsize(700, 450)

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=8)

        self.read_tab = ReadTab(self.notebook)
        self.compile_tab = CompileTab(self.notebook)
        self.notebook.add(self.read_tab, text="Read")
        self.notebook.add(self.compile_tab, text="Compile")


def main():
    root = tk.Tk()
    CbzWrapApp(root)
    root.mainloop()
