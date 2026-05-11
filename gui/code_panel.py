"""Assembly source viewer with current-line highlight."""

import customtkinter as ctk
import tkinter as tk


class CodePanel(ctk.CTkFrame):
    def __init__(self, master, source_lines, addr_to_line) -> None:
        super().__init__(master, corner_radius=10)
        self._source_lines = source_lines
        self._addr_to_line = addr_to_line  # {address: 1-based line number}
        self._current_line: int | None = None

        title = ctk.CTkLabel(self, text="Assembly Source", font=ctk.CTkFont(size=15, weight="bold"))
        title.pack(padx=10, pady=(8, 4), anchor="w")

        self._text = ctk.CTkTextbox(
            self,
            font=ctk.CTkFont(family="Consolas", size=12),
            wrap="none",
            activate_scrollbars=True,
        )
        self._text.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        for i, line in enumerate(self._source_lines, start=1):
            self._text.insert("end", f"{i:>3}  {line}\n")
        self._text.configure(state="disabled")

        # Tag for current-line highlight on the underlying tk.Text widget.
        inner: tk.Text = self._text._textbox  # CTkTextbox wraps a real Text
        inner.tag_configure("current", background="#3a5a40", foreground="#ffffff")

    def highlight_pc(self, pc: int) -> None:
        line = self._addr_to_line.get(pc & 0xFFF)
        if line is None or line == self._current_line:
            return
        inner: tk.Text = self._text._textbox
        if self._current_line is not None:
            inner.tag_remove("current", f"{self._current_line}.0", f"{self._current_line}.end")
        inner.tag_add("current", f"{line}.0", f"{line}.end")
        inner.see(f"{line}.0")
        self._current_line = line
