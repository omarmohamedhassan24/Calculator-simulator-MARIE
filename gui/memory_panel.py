"""Simplified memory view: shows only the cells used by the loaded program
(instructions + data), labeled with their symbol name when one exists.

Renders as a scrollable table with columns:
    [Addr]  [Symbol]  [Hex]  [Decoded / Decimal]
The current PC row is highlighted green; the current MAR row is amber.
"""

import customtkinter as ctk
import tkinter as tk

from marie.isa import decode

ROW_H = 22
HEADER_BG = "#2b2b2b"
ROW_BG = "#1e1e1e"
ROW_BG_ALT = "#242424"
PC_BG = "#2e7d32"
MAR_BG = "#b58400"
FG = "#e0e0e0"
FG_HEADER = "#9aa0a6"
FG_SYMBOL = "#80c0ff"

COL_X = {
    "addr":   12,
    "symbol": 80,
    "hex":    200,
    "value":  290,
}
CANVAS_W = 460


class MemoryPanel(ctk.CTkFrame):
    def __init__(self, master, memory, program=None) -> None:
        super().__init__(master, corner_radius=10)
        self._memory = memory
        self._program = program
        self._pc = 0
        self._mar = 0

        # Build symbol table reverse map: address -> label
        self._addr_to_symbol: dict[int, str] = {}
        if program is not None:
            for label, addr in program.symbols.items():
                self._addr_to_symbol[addr] = label

        # The list of addresses we display: every address that the assembler
        # touched. Sorted so program instructions appear before data.
        self._addresses: list[int] = sorted(program.image.keys()) if program else []

        title = ctk.CTkLabel(self, text="Memory (used cells)", font=ctk.CTkFont(size=15, weight="bold"))
        title.pack(padx=10, pady=(8, 4), anchor="w")

        legend = ctk.CTkLabel(
            self,
            text="green = PC   ·   amber = MAR",
            font=ctk.CTkFont(size=11),
            text_color=("gray35", "gray60"),
        )
        legend.pack(padx=12, pady=(0, 4), anchor="w")

        canvas_frame = ctk.CTkFrame(self, fg_color="transparent")
        canvas_frame.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        # Header (fixed, not part of scrolling canvas)
        header = tk.Canvas(canvas_frame, height=ROW_H, bg=HEADER_BG, highlightthickness=0, width=CANVAS_W)
        header.grid(row=0, column=0, sticky="ew")
        for key, text in (("addr", "Addr"), ("symbol", "Symbol"), ("hex", "Hex"), ("value", "Decoded")):
            header.create_text(COL_X[key], ROW_H / 2, text=text, fill=FG_HEADER, font=("Consolas", 11, "bold"), anchor="w")

        self._canvas = tk.Canvas(
            canvas_frame,
            bg=ROW_BG,
            highlightthickness=0,
            width=CANVAS_W,
            height=420,
        )
        self._canvas.grid(row=1, column=0, sticky="nsew")

        self._vbar = tk.Scrollbar(canvas_frame, orient="vertical", command=self._canvas.yview)
        self._vbar.grid(row=1, column=1, sticky="ns")
        self._canvas.configure(yscrollcommand=self._vbar.set)

        canvas_frame.grid_columnconfigure(0, weight=1)
        canvas_frame.grid_rowconfigure(1, weight=1)

        self._canvas.bind("<MouseWheel>", lambda e: self._canvas.yview_scroll(-int(e.delta / 60), "units"))
        self._canvas.bind("<Button-4>", lambda e: self._canvas.yview_scroll(-3, "units"))
        self._canvas.bind("<Button-5>", lambda e: self._canvas.yview_scroll(3, "units"))

        # Per-row item ids: address -> dict of canvas item ids we update
        self._row_items: dict[int, dict] = {}
        self._draw_all_rows()

    # -------- drawing --------
    def _row_y(self, idx: int) -> int:
        return idx * ROW_H

    def _row_color(self, addr: int) -> str:
        if addr == self._pc:
            return PC_BG
        if addr == self._mar:
            return MAR_BG
        # Subtle banding for readability
        idx = self._addresses.index(addr) if addr in self._addresses else 0
        return ROW_BG_ALT if idx % 2 else ROW_BG

    def _decoded_text(self, addr: int) -> str:
        word = self._memory.read(addr)
        # If this address is part of the data section (label is X/Y/RESULT/...),
        # show as signed decimal instead of decoded instruction.
        if addr in self._addr_to_symbol:
            symbol = self._addr_to_symbol[addr]
            if self._is_data_label(symbol):
                signed = word - 0x10000 if word & 0x8000 else word
                return str(signed)
        # Otherwise decode as instruction
        ins = decode(word)
        return str(ins)

    def _is_data_label(self, label: str) -> bool:
        # Names that the calculator program uses for data, plus numeric constants
        data_labels = {
            "X", "Y", "RESULT", "CHOICE", "TEMP", "TEMP2", "INNER",
            "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN",
        }
        return label in data_labels

    def _draw_row(self, idx: int, addr: int) -> None:
        y = self._row_y(idx)
        color = self._row_color(addr)
        word = self._memory.read(addr)
        symbol = self._addr_to_symbol.get(addr, "")
        hex_text = f"0x{word:04X}"
        decoded = self._decoded_text(addr)

        if addr in self._row_items:
            r = self._row_items[addr]
            self._canvas.itemconfig(r["bg"], fill=color)
            self._canvas.itemconfig(r["hex"], text=hex_text)
            self._canvas.itemconfig(r["value"], text=decoded)
            return

        bg = self._canvas.create_rectangle(0, y, CANVAS_W, y + ROW_H, fill=color, outline="")
        addr_id = self._canvas.create_text(COL_X["addr"], y + ROW_H / 2,
                                           text=f"{addr:03X}", fill=FG, font=("Consolas", 11), anchor="w")
        sym_id = self._canvas.create_text(COL_X["symbol"], y + ROW_H / 2,
                                          text=symbol, fill=FG_SYMBOL, font=("Consolas", 11, "bold"), anchor="w")
        hex_id = self._canvas.create_text(COL_X["hex"], y + ROW_H / 2,
                                          text=hex_text, fill=FG, font=("Consolas", 11), anchor="w")
        val_id = self._canvas.create_text(COL_X["value"], y + ROW_H / 2,
                                          text=decoded, fill=FG, font=("Consolas", 11), anchor="w")
        self._row_items[addr] = {"bg": bg, "addr": addr_id, "sym": sym_id, "hex": hex_id, "value": val_id}

    def _draw_all_rows(self) -> None:
        self._canvas.delete("all")
        self._row_items.clear()
        for idx, addr in enumerate(self._addresses):
            self._draw_row(idx, addr)
        total_h = len(self._addresses) * ROW_H
        self._canvas.configure(scrollregion=(0, 0, CANVAS_W, total_h))

    def _refresh_color(self, addr: int) -> None:
        if addr in self._row_items:
            self._canvas.itemconfig(self._row_items[addr]["bg"], fill=self._row_color(addr))

    def _scroll_to(self, addr: int) -> None:
        if addr not in self._addresses:
            return
        idx = self._addresses.index(addr)
        y = idx * ROW_H
        total = len(self._addresses) * ROW_H
        if total == 0:
            return
        view_top, view_bottom = self._canvas.yview()
        cell_top = y / total
        cell_bottom = (y + ROW_H) / total
        if cell_top < view_top or cell_bottom > view_bottom:
            self._canvas.yview_moveto(max(0.0, cell_top - 0.1))

    # -------- public API --------
    def on_memory_write(self, addr: int, old: int, new: int) -> None:
        if addr in self._row_items:
            r = self._row_items[addr]
            word = self._memory.read(addr)
            self._canvas.itemconfig(r["hex"], text=f"0x{word:04X}")
            self._canvas.itemconfig(r["value"], text=self._decoded_text(addr))

    def set_pc(self, addr: int) -> None:
        prev = self._pc
        self._pc = addr & 0xFFF
        self._refresh_color(prev)
        self._refresh_color(self._pc)
        self._scroll_to(self._pc)

    def set_mar(self, addr: int) -> None:
        prev = self._mar
        self._mar = addr & 0xFFF
        self._refresh_color(prev)
        self._refresh_color(self._mar)

    def refresh_all(self) -> None:
        for addr in self._addresses:
            if addr in self._row_items:
                r = self._row_items[addr]
                word = self._memory.read(addr)
                self._canvas.itemconfig(r["hex"], text=f"0x{word:04X}")
                self._canvas.itemconfig(r["value"], text=self._decoded_text(addr))
                self._canvas.itemconfig(r["bg"], fill=self._row_color(addr))
