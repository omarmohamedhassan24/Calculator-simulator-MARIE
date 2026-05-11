"""Live CPU register display."""

import customtkinter as ctk

REG_NAMES = ["AC", "PC", "IR", "MAR", "MBR"]
REG_DESC = {
    "AC":  "Accumulator",
    "PC":  "Program Counter",
    "IR":  "Instruction Register",
    "MAR": "Memory Address Reg",
    "MBR": "Memory Buffer Reg",
}


class CPUPanel(ctk.CTkFrame):
    def __init__(self, master) -> None:
        super().__init__(master, corner_radius=10)
        self._labels = {}

        title = ctk.CTkLabel(self, text="CPU Registers", font=ctk.CTkFont(size=16, weight="bold"))
        title.grid(row=0, column=0, columnspan=2, padx=10, pady=(10, 8), sticky="w")

        for i, name in enumerate(REG_NAMES, start=1):
            lbl = ctk.CTkLabel(
                self,
                text=name,
                font=ctk.CTkFont(size=14, weight="bold"),
                width=50,
                anchor="w",
            )
            lbl.grid(row=i, column=0, padx=(12, 6), pady=4, sticky="w")

            value = ctk.CTkLabel(
                self,
                text="0x0000  (0)",
                font=ctk.CTkFont(family="Consolas", size=14),
                fg_color=("gray85", "gray20"),
                corner_radius=6,
                width=170,
                anchor="w",
            )
            value.grid(row=i, column=1, padx=(0, 12), pady=4, sticky="ew")
            self._labels[name] = value

            desc = ctk.CTkLabel(self, text=REG_DESC[name], font=ctk.CTkFont(size=11), text_color=("gray35", "gray60"))
            desc.grid(row=i, column=2, padx=(0, 12), pady=4, sticky="w")

        self.grid_columnconfigure(1, weight=1)

    def update_register(self, name: str, value: int) -> None:
        if name not in self._labels:
            return
        signed = value - 0x10000 if (name not in ("PC", "MAR")) and (value & 0x8000) else value
        text = f"0x{value & 0xFFFF:04X}  ({signed})"
        widget = self._labels[name]
        widget.configure(text=text, fg_color=("#FFE9A8", "#5A4A1A"))
        # Briefly highlight, then revert.
        widget.after(180, lambda: widget.configure(fg_color=("gray85", "gray20")))
