"""Main window: lays out all panels and wires CPU events to the GUI."""

from pathlib import Path
from typing import List

import customtkinter as ctk

from marie.assembler import assemble, load_into_memory
from marie.cpu import CPU
from marie.io_bus import IOBus
from marie.memory import Memory

from .calculator_panel import CalculatorPanel
from .code_panel import CodePanel
from .controls_panel import ControlsPanel
from .cpu_panel import CPUPanel
from .memory_panel import MemoryPanel


PROGRAM_PATH = Path(__file__).resolve().parent.parent / "programs" / "calculator.mas"


class App(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("MARIE Calculator Simulator")
        self.geometry("1500x900")
        self.minsize(1200, 720)

        # ----- core simulator -----
        source = PROGRAM_PATH.read_text(encoding="utf-8")
        self._program = assemble(source)
        self._memory = Memory()
        load_into_memory(self._program, self._memory)
        self._io = IOBus()
        self._cpu = CPU(self._memory, self._io)
        self._cpu.set_pc(self._program.base_address)
        self._cpu.set_speed(600)

        # ----- panels -----
        self._calc = CalculatorPanel(self, submit_inputs=self._submit_inputs)
        self._cpu_panel = CPUPanel(self)
        self._mem_panel = MemoryPanel(self, self._memory, self._program)
        self._code_panel = CodePanel(self, self._program.source_lines, self._program.addr_to_line)
        self._controls = ControlsPanel(
            self,
            on_run=self._on_run,
            on_pause=self._on_pause,
            on_step=self._on_step,
            on_reset=self._on_reset,
            on_speed=self._cpu.set_speed,
        )

        # Layout: left column = calculator + controls. Right = CPU/Memory on top, code below.
        self._calc.grid(row=0, column=0, padx=(10, 5), pady=(10, 5), sticky="nsew")
        self._controls.grid(row=1, column=0, padx=(10, 5), pady=(0, 10), sticky="nsew")
        self._cpu_panel.grid(row=0, column=1, padx=5, pady=(10, 5), sticky="nsew")
        self._mem_panel.grid(row=0, column=2, rowspan=2, padx=(5, 10), pady=10, sticky="nsew")
        self._code_panel.grid(row=1, column=1, padx=5, pady=(0, 10), sticky="nsew")

        self.grid_columnconfigure(0, weight=0, minsize=320)
        self.grid_columnconfigure(1, weight=1)
        self.grid_columnconfigure(2, weight=2)
        self.grid_rowconfigure(0, weight=2)
        self.grid_rowconfigure(1, weight=3)

        # ----- wire events -----
        # The CPU fires on_step after every instruction (from the CPU thread).
        # We just flag "something changed"; the periodic refresh on the main
        # thread snapshots all registers at once. This avoids flooding Tk's
        # after-queue when the CPU runs at zero delay.
        self._cpu_dirty = False
        self._dirty_mem: set[int] = set()
        self._cpu.on_step(self._on_cpu_step)
        self._memory.subscribe(self._on_mem_write)

        # Initial render
        for r in ("AC", "PC", "IR", "MAR", "MBR"):
            self._cpu_panel.update_register(r, getattr(self._cpu, r))
        self._mem_panel.set_pc(self._cpu.PC)
        self._code_panel.highlight_pc(self._cpu.PC)

        # ----- start CPU thread + periodic refresh + output poller -----
        self._cpu.start_thread()
        self._cpu.run()
        self.after(33, self._refresh_panels)   # ~30 fps GUI refresh
        self.after(20, self._poll_output)

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # -------- event handlers (called from CPU thread) --------
    def _on_cpu_step(self, cpu) -> None:
        # Just flag "dirty"; the periodic refresh picks it up on the main thread.
        self._cpu_dirty = True

    def _on_mem_write(self, addr: int, old: int, new: int) -> None:
        self._dirty_mem.add(addr)

    # -------- periodic refresh (main thread) --------
    def _refresh_panels(self) -> None:
        if self._cpu_dirty:
            self._cpu_dirty = False
            cpu = self._cpu
            for r in ("AC", "PC", "IR", "MAR", "MBR"):
                self._cpu_panel.update_register(r, getattr(cpu, r))
            self._mem_panel.set_pc(cpu.PC)
            self._mem_panel.set_mar(cpu.MAR)
            self._code_panel.highlight_pc(cpu.PC)

        if self._dirty_mem:
            dirty = self._dirty_mem
            self._dirty_mem = set()
            # Cap how many cells we redraw per tick so a flood can't stall the UI.
            for addr in list(dirty)[:200]:
                self._mem_panel.on_memory_write(addr, 0, 0)

        self.after(33, self._refresh_panels)

    def _poll_output(self) -> None:
        out = self._io.get_output_nowait()
        if out is not None:
            self._calc.deliver_result(out)
        self.after(20, self._poll_output)

    # -------- control callbacks --------
    def _on_run(self) -> None:
        self._cpu.run()

    def _on_pause(self) -> None:
        self._cpu.pause()

    def _on_step(self) -> None:
        self._cpu.pause()
        self._cpu.step_once()

    def _on_reset(self) -> None:
        self._cpu.pause()
        self._memory.clear()
        load_into_memory(self._program, self._memory)
        self._mem_panel.refresh_all()
        self._cpu.reset(self._program.base_address)
        self._mem_panel.set_pc(self._cpu.PC)
        self._code_panel.highlight_pc(self._cpu.PC)
        self._calc._handle_clear()
        self._cpu.run()

    # -------- input pipeline --------
    def _submit_inputs(self, values: List[int]) -> None:
        for v in values:
            self._io.push_input(v)

    # -------- shutdown --------
    def _on_close(self) -> None:
        self._cpu.stop_thread()
        self.destroy()


def main() -> None:
    app = App()
    app.mainloop()
