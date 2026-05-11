# MARIE Calculator Simulator

A desktop application that simulates the MARIE (Machine Architecture that is Really Intuitive and Easy) computer running a 7-operation calculator program written in MARIE assembly.

Unlike the typical project that just shows MARIE assembly side-by-side with a high-level language, **this app actually executes the assembly on a software-implemented MARIE CPU**, with live visualization of:

- All five MARIE registers (AC, PC, IR, MAR, MBR)
- The full 4096-cell main memory (highlighted in real time as the CPU touches cells)
- The assembly source code (current line lights up as the program counter moves)
- The fetch–decode–execute cycle, step by step

A standard calculator UI on the left lets the user perform Add, Subtract, Multiply, Divide, Absolute, Power, and Square Root — every result you see is the actual output of the simulated CPU.

## Running

```
pip install -r requirements.txt
python main.py
```

Tested on Python 3.10+ with `customtkinter==5.2.2`.

## Project Layout

```
.
├── main.py                       Entry point
├── requirements.txt
├── programs/
│   └── calculator.mas            7-operation MARIE assembly program
├── marie/                        Pure simulator (no GUI dependency)
│   ├── isa.py                    Opcode table & decoder
│   ├── memory.py                 4096 × 16-bit memory with change events
│   ├── cpu.py                    Registers + fetch/decode/execute + run loop
│   ├── assembler.py              Two-pass assembler for .mas source
│   └── io_bus.py                 Thread-safe input/output queues
├── gui/                          CustomTkinter UI
│   ├── app.py                    Main window
│   ├── calculator_panel.py
│   ├── cpu_panel.py
│   ├── memory_panel.py
│   ├── code_panel.py
│   └── controls_panel.py
└── verify_headless.py            Test script: runs all 7 ops without GUI
```

## How it Works

1. **`programs/calculator.mas`** is a menu-driven MARIE program. It reads a *choice* code (1–7), branches to the corresponding routine, reads operands, performs the math using only `LOAD`, `STORE`, `ADD`, `SUBT`, `SKIPCOND`, `JUMP`, `INPUT`, `OUTPUT`, `CLEAR`, and `HALT`, then loops back to the menu.

2. **`marie/assembler.py`** is a two-pass assembler. Pass 1 builds a symbol table from labels and resolves the `ORG` directive. Pass 2 emits each instruction as a 16-bit word: `(opcode << 12) | address`.

3. **`marie/cpu.py`** runs the classical fetch–decode–execute cycle. `step()` performs exactly one instruction: `MAR ← PC`, `IR ← M[MAR]`, `PC ← PC + 1`, decode opcode, execute. The CPU runs on a worker thread so the GUI stays responsive; thread synchronisation uses `threading.Event`s for run/step/stop.

4. **`marie/io_bus.py`** is the bridge between the CPU thread and the GUI thread. The CPU's `INPUT` instruction blocks on a `queue.Queue` until the calculator panel pushes a value; `OUTPUT` puts the AC contents on the output queue, which the GUI polls.

5. **`gui/app.py`** wires everything together. CPU events are routed back to the Tkinter main thread using `app.after(0, ...)` for safe widget updates.

## Operations & Algorithms

| Op   | Choice | MARIE algorithm                                        |
|------|--------|--------------------------------------------------------|
| Add  | 1      | `ADD` instruction                                      |
| Sub  | 2      | `SUBT` instruction                                     |
| Mul  | 3      | repeated addition (`while y > 0: result += x; y--`)    |
| Div  | 4      | repeated subtraction (count how many y's fit in x)     |
| Abs  | 5      | conditional negate via `CLEAR; SUBT X`                 |
| Pow  | 6      | nested loops (multiplication repeated y times)         |
| Sqrt | 7      | iterative: increment `r` while `(r+1)² ≤ x`            |

## Verification

Without the GUI:

```
python verify_headless.py
```

Runs every operation through the actual assembled MARIE program and asserts the output matches the expected value:

```
[OK ] ADD  5 + 3          got     8  expected     8  (16 steps)
[OK ] SUB  10 - 7         got     3  expected     3  (20 steps)
[OK ] MUL  4 * 6          got    24  expected    24  (82 steps)
[OK ] DIV  20 / 4         got     5  expected     5  (78 steps)
[OK ] ABS  -7             got     7  expected     7  (34 steps)
[OK ] POW  2 ^ 5          got    32  expected    32  (205 steps)
[OK ] SQRT 25             got     5  expected     5  (332 steps)
... (15 cases total)
All 15 tests passed.
```

## Controls

| Button        | Effect                                                          |
|---------------|-----------------------------------------------------------------|
| ▶ Run         | CPU executes continuously (delay between instructions = slider) |
| ⏩ Step        | Pause then execute exactly one instruction                      |
| ⏸ Pause       | Stop continuous execution                                       |
| ↺ Reset       | Reload program, zero registers, set PC to base address          |
| Speed slider  | 0 ms (run free) → 1000 ms (1 instruction/sec, easy to follow)   |

Use Step at 0 ms to single-step through every instruction. Drop speed to ~500 ms while running an operation to watch the registers and the source line move in sync.
