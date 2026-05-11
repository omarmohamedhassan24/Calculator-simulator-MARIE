"""MARIE CPU: registers, fetch-decode-execute, run loop.

Threading model (kept simple):
    - One background thread runs `_loop()`.
    - `_running` (a threading.Event) gates execution: set = run, clear = pause.
    - `_stopped` (a plain bool) tells the thread to exit.
    - `step_once()` is only called while paused, so it can call `step()`
      directly on the GUI thread without racing the worker.
"""

# Standard-library threading primitives. Java equivalents:
#   threading.Thread   ~ java.lang.Thread
#   threading.Event    ~ a one-shot CountDownLatch / a boolean condition var
import threading
# `time.sleep(seconds)` ~ Thread.sleep((long)(seconds * 1000)) in Java.
import time
# Type hints. Optional[X] = "X or None". Callable[[Args], Ret] = function type.
from typing import Callable, List, Optional

# Relative import (the leading dot means "from THIS package, marie/").
# Java equivalent: `import com.proj.marie.isa.*` from a sibling package.
from .isa import SKIPCOND_LT, SKIPCOND_EQ, SKIPCOND_GT, decode
from .memory import Memory
from .io_bus import IOBus


# Bit-width masks. Python ints are unbounded, so we mask explicitly to
# emulate Java's fixed-width integer overflow.
WORD_MASK = 0xFFFF  # 16-bit data word
ADDR_MASK = 0xFFF   # 12-bit address
SIGN_BIT  = 0x8000  # high bit of a 16-bit two's-complement word

# Type alias for a "step listener" — a function taking a CPU and returning None.
# Java equivalent: @FunctionalInterface interface StepListener { void accept(CPU cpu); }
# The string "CPU" (forward reference) is needed because the class is defined below.
StepListener = Callable[["CPU"], None]


def to_signed(word: int) -> int:
    """Interpret a 16-bit word as a signed integer."""
    # Truncate to 16 bits, then sign-extend.
    word &= WORD_MASK
    # Ternary expression: `A if cond else B`. Java equivalent: `cond ? A : B`.
    # If the sign bit is set, subtract 2^16 to turn 0xFFFF into -1, etc.
    return word - 0x10000 if word & SIGN_BIT else word


def to_word(value: int) -> int:
    """Truncate any int down to a 16-bit word."""
    # Same as Java's `(value & 0xFFFF)` — keeps only the low 16 bits.
    return value & WORD_MASK


class CPU:
    def __init__(self, memory: Memory, io_bus: IOBus) -> None:
        # Store collaborators as instance fields. Java: `this.memory = memory;`.
        self.memory = memory
        self.io_bus = io_bus

        # Registers. Direct attribute access is fine — the GUI reads these.
        # In Java these would be `private int AC; ... public int getAC();`,
        # but Python's convention is plain public attributes for simple data.
        self.AC  = 0   # accumulator
        self.PC  = 0   # program counter
        self.IR  = 0   # instruction register
        self.MAR = 0   # memory address register
        self.MBR = 0   # memory buffer register

        # Plain Python bools — equivalent to Java `boolean halted = false;`.
        self.halted = False
        self._waiting_for_input = False
        self._delay_ms = 200

        # Listener list — observer pattern. Each callback runs after every step.
        # Java equivalent: `List<StepListener> listeners = new ArrayList<>();`
        self._listeners: List[StepListener] = []

        # Threading control.
        # `threading.Event` is a thread-safe boolean flag with .wait()/.set().
        # Java analogy: a re-settable CountDownLatch, or a Lock+Condition pair
        # used as a gate. .set() = open the gate, .clear() = close it,
        # .wait() = block until it's open.
        self._running = threading.Event()  # set = run, clear = pause
        self._stopped = False
        # `Optional[Thread]` says this can be None (Java: `Thread thread = null;`).
        self._thread: Optional[threading.Thread] = None

    # ---------- listener registration ----------
    def on_step(self, callback: StepListener) -> None:
        """Register a callback fired once after every executed instruction."""
        # `list.append(x)` ~ `list.add(x)` in Java.
        self._listeners.append(callback)

    def _notify(self) -> None:
        # Fan out a step event to every registered listener. The GUI uses
        # this to redraw the registers, memory highlight, and PC line.
        for cb in self._listeners:
            cb(self)

    # ---------- public state ----------
    # `@property` turns a method into a "computed attribute". Callers write
    # `cpu.is_waiting_for_input` (no parens) — like a Java getter without the
    # `get` prefix. Compare to Lombok's @Getter.
    @property
    def is_waiting_for_input(self) -> bool:
        return self._waiting_for_input

    def set_pc(self, addr: int) -> None:
        # Mask to 12 bits in case caller passed a wider value.
        self.PC = addr & ADDR_MASK
        # Tell listeners the CPU state changed (so the GUI repaints).
        self._notify()

    def set_speed(self, delay_ms: int) -> None:
        # `max(0, x)` clamps negative values to 0 (Java: Math.max(0, x)).
        # `int(...)` defends against being passed a float from a slider.
        self._delay_ms = max(0, int(delay_ms))

    def reset(self, start_pc: int = 0x100) -> None:
        # Default parameter: Java would overload, e.g.
        # `void reset() { reset(0x100); }`.
        # Close the gate so the worker thread parks while we reset state.
        self._running.clear()
        self.halted = False
        self._waiting_for_input = False
        self.io_bus.clear()
        # Wipe registers and jump PC to start.
        self.AC = 0
        self.IR = 0
        self.MAR = 0
        self.MBR = 0
        self.PC = start_pc & ADDR_MASK
        self._notify()

    # ---------- run-loop control ----------
    def start_thread(self) -> None:
        # `is not None` ~ `!= null` in Java. (Use `is`/`is not` for None checks.)
        # Don't start a second worker if one is already alive.
        if self._thread is not None and self._thread.is_alive():
            return
        self._stopped = False
        # `target=...` is a keyword argument — Java has no equivalent (you'd
        # pass a Runnable). `daemon=True` marks the thread as a daemon, so it
        # doesn't keep the JVM/Python process alive after main exits.
        self._thread = threading.Thread(target=self._loop, daemon=True)
        # Start the thread; it begins executing `_loop`. Same as Java's
        # `thread.start()`.
        self._thread.start()

    def stop_thread(self) -> None:
        # Signal "stop" to the worker.
        self._stopped = True
        # Open the gate so the worker wakes up and notices _stopped.
        # Without this, a paused worker would sit on .wait() forever.
        self._running.set()
        if self._thread is not None:
            # `join(timeout=0.5)` waits up to 500 ms for the thread to finish.
            # Java: `thread.join(500);`
            self._thread.join(timeout=0.5)

    def run(self) -> None:
        # Open the gate — the worker stops blocking and starts stepping.
        self._running.set()

    def pause(self) -> None:
        # Close the gate — the worker will block at the next loop iteration.
        self._running.clear()

    def step_once(self) -> None:
        """Execute exactly one instruction. Only valid while paused."""
        if not self.halted:
            # Safe to call directly because the worker is parked on
            # `_running.wait()` (we're paused). No race possible.
            self.step()

    def _loop(self) -> None:
        # The worker thread runs this loop until _stopped is set.
        # `while not X` ~ `while (!X)` in Java.
        while not self._stopped:
            # Block here while paused; wakes up when run() or stop_thread()
            # is called (both .set() the event).
            self._running.wait()
            # Re-check _stopped: stop_thread() also pokes the event.
            if self._stopped:
                return
            # If the program halted, idle the thread until it's reset.
            if self.halted:
                self._running.clear()
                # `continue` skips to the next loop iteration (same as Java).
                continue
            # Run one full fetch-decode-execute cycle.
            self.step()
            # `time.sleep(seconds)` takes a *float* (seconds). Convert ms -> s.
            if self._delay_ms > 0:
                time.sleep(self._delay_ms / 1000.0)

    # ---------- one full instruction ----------
    def step(self) -> None:
        # Guard: if we're halted, do nothing.
        if self.halted:
            return

        # ----- Fetch -----
        # MAR <- PC (the address we're about to read from).
        self.MAR = self.PC
        # Read the 16-bit word at that address.
        word = self.memory.read(self.MAR)
        # Both MBR (the buffer) and IR (the instruction register) get the word.
        self.MBR = word
        self.IR = word
        # Advance PC by 1, wrapping at 12 bits. Java: pc = (pc + 1) & 0xFFF;
        self.PC = (self.PC + 1) & ADDR_MASK

        # ----- Decode -----
        # `mnemonic, addr = decode(self.IR)` is *tuple unpacking*: split a
        # 2-tuple return into two named variables. Java would write:
        #   var d = decode(IR); String mnemonic = d.mnemonic; int addr = d.address;
        mnemonic, addr = decode(self.IR)

        # ----- Execute -----
        # Big if/elif chain dispatching on mnemonic. There's no native `switch`
        # for strings in older Python, but this reads the same way as Java.
        if mnemonic == "LOAD":
            # AC <- M[addr]. We also update MAR/MBR for visualization.
            self.MAR = addr
            self.MBR = self.memory.read(addr)
            self.AC = self.MBR

        elif mnemonic == "STORE":
            # M[addr] <- AC.
            self.MAR = addr
            self.MBR = self.AC
            self.memory.write(addr, self.AC)

        elif mnemonic == "ADD":
            # AC <- AC + M[addr], with signed semantics + 16-bit wrap-around.
            self.MAR = addr
            self.MBR = self.memory.read(addr)
            self.AC = to_word(to_signed(self.AC) + to_signed(self.MBR))

        elif mnemonic == "SUBT":
            # AC <- AC - M[addr], same signed/16-bit treatment as ADD.
            self.MAR = addr
            self.MBR = self.memory.read(addr)
            self.AC = to_word(to_signed(self.AC) - to_signed(self.MBR))

        elif mnemonic == "INPUT":
            # Block until the GUI provides a number, then load it into AC.
            self.AC = to_word(self._wait_for_input())

        elif mnemonic == "OUTPUT":
            # Push AC (interpreted as signed) into the output queue. The GUI
            # will pick it up via get_output_nowait().
            self.io_bus.output_q.put(to_signed(self.AC))

        elif mnemonic == "HALT":
            # Stop the CPU. _loop() will see this and idle the thread.
            self.halted = True

        elif mnemonic == "SKIPCOND":
            # Decide whether to skip the next instruction based on AC sign.
            ac = to_signed(self.AC)
            # Only the top 2 bits of the operand select the condition:
            #   000 = skip if AC < 0     400 = skip if AC == 0     800 = skip if AC > 0
            cond = addr & 0xC00
            # Backslash continues a logical line across multiple physical lines —
            # like a long Java `&&` chain. The whole expression is one boolean.
            if (cond == SKIPCOND_LT and ac <  0) or \
               (cond == SKIPCOND_EQ and ac == 0) or \
               (cond == SKIPCOND_GT and ac >  0):
                # Skip = bump PC by one extra. Wrap to 12 bits.
                self.PC = (self.PC + 1) & ADDR_MASK

        elif mnemonic == "JUMP":
            # PC <- addr. Unconditional branch.
            self.PC = addr & ADDR_MASK

        elif mnemonic == "CLEAR":
            # AC <- 0.
            self.AC = 0

        else:
            # Unknown opcode -> halt the CPU (defensive; real programs don't hit this).
            self.halted = True

        # Tell the GUI to redraw whatever it cares about.
        self._notify()

    # ---------- helpers ----------
    def _wait_for_input(self) -> int:
        """Block until the GUI delivers a number, or the CPU is shut down."""
        # Flag for the GUI: "I'm waiting on you to type a number."
        self._waiting_for_input = True
        # `try / finally` ensures _waiting_for_input is cleared no matter how
        # we exit (return, exception). Java equivalent: `try { ... } finally { ... }`.
        try:
            # Poll the input queue with a short timeout so we can check
            # _stopped periodically and exit cleanly during shutdown.
            while not self._stopped:
                try:
                    # `q.get(timeout=0.1)` blocks up to 100 ms then raises queue.Empty.
                    # Java: input_q.poll(100, TimeUnit.MILLISECONDS) returns null
                    # if nothing arrived; here it raises an exception instead.
                    return self.io_bus.input_q.get(timeout=0.1)
                except Exception:
                    # No input within the timeout — loop and check _stopped again.
                    continue
            return 0  # shutting down
        finally:
            self._waiting_for_input = False
