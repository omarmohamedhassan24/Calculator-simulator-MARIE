"""Run / Step / Pause / Reset + speed slider."""

import customtkinter as ctk


class ControlsPanel(ctk.CTkFrame):
    def __init__(self, master, on_run, on_pause, on_step, on_reset, on_speed) -> None:
        super().__init__(master, corner_radius=10)

        title = ctk.CTkLabel(self, text="Execution Controls", font=ctk.CTkFont(size=15, weight="bold"))
        title.grid(row=0, column=0, columnspan=4, padx=10, pady=(8, 4), sticky="w")

        ctk.CTkButton(self, text="▶ Run",   command=on_run,   width=84).grid(row=1, column=0, padx=6, pady=6)
        ctk.CTkButton(self, text="⏩ Step",  command=on_step,  width=84).grid(row=1, column=1, padx=6, pady=6)
        ctk.CTkButton(self, text="⏸ Pause", command=on_pause, width=84).grid(row=1, column=2, padx=6, pady=6)
        ctk.CTkButton(
            self, text="↺ Reset", command=on_reset, width=84,
            fg_color="#a04040", hover_color="#c05050",
        ).grid(row=1, column=3, padx=6, pady=6)

        speed_lbl = ctk.CTkLabel(self, text="Speed (ms / instruction):", font=ctk.CTkFont(size=12))
        speed_lbl.grid(row=2, column=0, columnspan=2, padx=10, pady=(8, 0), sticky="w")

        self._speed_value = ctk.CTkLabel(self, text="600", font=ctk.CTkFont(family="Consolas", size=12))
        self._speed_value.grid(row=2, column=3, padx=10, pady=(8, 0), sticky="e")

        slider = ctk.CTkSlider(self, from_=0, to=2000, number_of_steps=200, command=self._on_slider)
        slider.set(600)
        slider.grid(row=3, column=0, columnspan=4, padx=10, pady=(0, 10), sticky="ew")

        self._on_speed = on_speed
        self.grid_columnconfigure((0, 1, 2, 3), weight=1)

    def _on_slider(self, value: float) -> None:
        v = int(value)
        self._speed_value.configure(text=str(v))
        self._on_speed(v)
