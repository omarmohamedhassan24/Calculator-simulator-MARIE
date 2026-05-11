"""Calculator UI: number pad + operations + display."""

from typing import Callable, List

import customtkinter as ctk

# Map operation -> (choice code in calculator.mas, expected operand count)
OPS = {
    "+":   (1, 2),
    "−":   (2, 2),
    "×":   (3, 2),
    "÷":   (4, 2),
    "|x|": (5, 1),
    "^":   (6, 2),
    "√":   (7, 1),
}


class CalculatorPanel(ctk.CTkFrame):
    def __init__(self, master, submit_inputs: Callable[[List[int]], None]) -> None:
        super().__init__(master, corner_radius=10)
        self._submit = submit_inputs

        self._operands: List[int] = []
        self._pending_op: str | None = None
        self._entry_text = "0"
        self._awaiting_result = False

        title = ctk.CTkLabel(self, text="Calculator", font=ctk.CTkFont(size=16, weight="bold"))
        title.grid(row=0, column=0, columnspan=4, padx=10, pady=(10, 4), sticky="w")

        self._status = ctk.CTkLabel(
            self, text="ready",
            font=ctk.CTkFont(family="Consolas", size=11),
            text_color=("gray35", "gray60"),
        )
        self._status.grid(row=1, column=0, columnspan=4, padx=12, pady=(0, 2), sticky="w")

        self._display = ctk.CTkLabel(
            self,
            text="0",
            font=ctk.CTkFont(family="Consolas", size=28, weight="bold"),
            anchor="e",
            fg_color=("gray85", "#0f0f0f"),
            corner_radius=8,
            height=56,
        )
        self._display.grid(row=2, column=0, columnspan=4, padx=10, pady=(0, 8), sticky="ew")

        # Layout:
        #   C   ±   ⌫   ÷
        #   7   8   9   ×
        #   4   5   6   −
        #   1   2   3   +
        #   |x| 0   √   =
        #   ^   <-- spans below as a wide button
        layout = [
            [("C", "clear"),  ("±", "negate"), ("⌫", "back"), ("÷", "op")],
            [("7", "digit"),  ("8", "digit"),  ("9", "digit"), ("×", "op")],
            [("4", "digit"),  ("5", "digit"),  ("6", "digit"), ("−", "op")],
            [("1", "digit"),  ("2", "digit"),  ("3", "digit"), ("+", "op")],
            [("|x|", "op"),   ("0", "digit"),  ("√", "op"),    ("=", "equals")],
            [("^", "op-wide")],
        ]

        for r, row in enumerate(layout, start=3):
            if len(row) == 1 and row[0][1] == "op-wide":
                label, kind = row[0]
                ctk.CTkButton(
                    self, text=label, height=44,
                    command=lambda l=label: self._handle_op(l),
                    fg_color="#cc7a00", hover_color="#e08a10",
                ).grid(row=r, column=0, columnspan=4, padx=4, pady=4, sticky="ew")
                continue
            for c, (label, kind) in enumerate(row):
                btn = self._make_button(label, kind)
                btn.grid(row=r, column=c, padx=4, pady=4, sticky="ew")

        for c in range(4):
            self.grid_columnconfigure(c, weight=1)
        for r in range(3, 9):
            self.grid_rowconfigure(r, weight=1)

    # -------- button factory --------
    def _make_button(self, label: str, kind: str) -> ctk.CTkButton:
        if kind == "digit":
            return ctk.CTkButton(self, text=label, height=44, command=lambda: self._handle_digit(label))
        if kind == "op":
            return ctk.CTkButton(self, text=label, height=44,
                                 fg_color="#cc7a00", hover_color="#e08a10",
                                 command=lambda: self._handle_op(label))
        if kind == "equals":
            return ctk.CTkButton(self, text=label, height=44,
                                 fg_color="#2e7d32", hover_color="#388e3c",
                                 command=self._handle_equals)
        if kind == "clear":
            return ctk.CTkButton(self, text=label, height=44,
                                 fg_color="#a04040", hover_color="#c05050",
                                 command=self._handle_clear)
        if kind == "negate":
            return ctk.CTkButton(self, text=label, height=44, command=self._handle_negate)
        if kind == "back":
            return ctk.CTkButton(self, text=label, height=44, command=self._handle_back)
        return ctk.CTkButton(self, text=label, height=44)

    # -------- input handlers --------
    def _handle_digit(self, d: str) -> None:
        if self._awaiting_result:
            return
        if self._entry_text == "0":
            self._entry_text = d
        elif self._entry_text == "-0":
            self._entry_text = "-" + d
        else:
            self._entry_text += d
        self._refresh_display()

    def _handle_negate(self) -> None:
        if self._awaiting_result:
            return
        if self._entry_text.startswith("-"):
            self._entry_text = self._entry_text[1:] or "0"
        else:
            self._entry_text = "-" + self._entry_text
        self._refresh_display()

    def _handle_back(self) -> None:
        if self._awaiting_result:
            return
        if len(self._entry_text) > 1 and not (len(self._entry_text) == 2 and self._entry_text.startswith("-")):
            self._entry_text = self._entry_text[:-1]
        else:
            self._entry_text = "0"
        self._refresh_display()

    def _handle_op(self, label: str) -> None:
        if self._awaiting_result:
            return
        choice, arity = OPS[label]
        try:
            value = int(self._entry_text)
        except ValueError:
            value = 0

        if arity == 1:
            # Unary: submit immediately.
            if label == "÷" and False:
                pass
            self._set_status(f"running {label} on {value} …")
            self._submit([choice, value])
            self._operands = []
            self._pending_op = None
            self._awaiting_result = True
            return

        # Binary: stash first operand, wait for second number, then "=".
        self._operands = [value]
        self._pending_op = label
        self._entry_text = "0"
        self._set_status(f"{value} {label} _ ?")
        self._refresh_display()

    def _handle_equals(self) -> None:
        if self._awaiting_result or self._pending_op is None or not self._operands:
            return
        try:
            value = int(self._entry_text)
        except ValueError:
            value = 0
        choice, arity = OPS[self._pending_op]
        if arity != 2:
            return
        x = self._operands[0]
        y = value
        if self._pending_op == "÷" and y == 0:
            self._display.configure(text="Err: ÷0")
            self._set_status("division by zero — press C to clear")
            self._operands = []
            self._pending_op = None
            self._awaiting_result = False
            return
        self._set_status(f"running {x} {self._pending_op} {y} …")
        self._submit([choice, x, y])
        self._awaiting_result = True

    def _handle_clear(self) -> None:
        self._operands = []
        self._pending_op = None
        self._entry_text = "0"
        self._awaiting_result = False
        self._set_status("ready")
        self._refresh_display()

    # -------- result delivery --------
    def deliver_result(self, value: int) -> None:
        self._entry_text = str(value)
        self._operands = []
        self._pending_op = None
        self._awaiting_result = False
        self._set_status(f"= {value}")
        self._refresh_display()

    # -------- helpers --------
    def _refresh_display(self) -> None:
        self._display.configure(text=self._entry_text)

    def _set_status(self, text: str) -> None:
        self._status.configure(text=text)
