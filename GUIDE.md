# MARIE Simulator — Beginner's Guide

> A complete walkthrough of how this project works, written from scratch.
> If you read this front-to-back, you should be able to explain every part of the simulator and trace any program by hand.

---

## Table of Contents

1. [What is MARIE?](#1-what-is-marie)
2. [The Hardware: Memory and Registers](#2-the-hardware-memory-and-registers)
3. [What an Instruction Looks Like (the 16-bit word)](#3-what-an-instruction-looks-like-the-16-bit-word)
4. [The Fetch–Decode–Execute Cycle](#4-the-fetchdecodeexecute-cycle)
5. [The Instruction Set — Every Opcode With a Trace](#5-the-instruction-set--every-opcode-with-a-trace)
6. [The Assembler: Turning Code Into Numbers](#6-the-assembler-turning-code-into-numbers)
7. [The Calculator Program](#7-the-calculator-program)
8. [End-to-End Trace: Computing `2 + 3`](#8-end-to-end-trace-computing-2--3)
9. [The GUI — What You're Looking At](#9-the-gui--what-youre-looking-at)
10. [How to Trace a Program in the GUI (Demo Recipe)](#10-how-to-trace-a-program-in-the-gui-demo-recipe)
11. [Quick Reference Cheat Sheet](#11-quick-reference-cheat-sheet)

---

## 1. What is MARIE?

**MARIE** stands for **Machine Architecture that is Really Intuitive and Easy**. It's a *pretend* computer designed for teaching — it has only **10 instructions**, **one** working register, and **4096** memory cells. Real CPUs (Intel x86, ARM, etc.) have hundreds of instructions and dozens of registers, but the *fundamental ideas* are the same.

A useful mental model:

> **MARIE is a hand-calculator that follows a numbered list of instructions, one at a time, very fast.**

This project (`comparchAASTProject`) is a **software simulator** of MARIE, written in Python. It pretends to be a MARIE computer:

- A **CPU** (`marie/cpu.py`) — keeps the registers and runs instructions
- A **memory** (`marie/memory.py`) — 4096 numbered boxes
- An **assembler** (`marie/assembler.py`) — turns human-readable code into numbers
- A **GUI** (`gui/`) — lets you watch all of this happen live

The example program (`programs/calculator.mas`) is a 7-operation calculator (Add, Subtract, Multiply, Divide, Absolute Value, Power, Square Root) written entirely in MARIE assembly.

---

## 2. The Hardware: Memory and Registers

### Memory

MARIE's memory is **4096 boxes**, numbered `0x000` through `0xFFF` (that's 0 to 4095 in hex). Each box holds **one 16-bit number** (0 to 65535, or -32768 to +32767 if you treat the top bit as a sign).

```
Address  Contents (16 bits)
-------  ------------------
0x000    0000 0000 0000 0000
0x001    0000 0000 0000 0000
...
0x100    0001 0001 0000 0001     <-- this might be an instruction
0x101    0011 0001 0000 0011     <-- ...or some data
...
0xFFF    0000 0000 0000 0000
```

A box can hold *either* an instruction *or* a piece of data — MARIE doesn't care. The CPU only knows that "the box at the address PC is pointing to should be treated as an instruction right now". This is called a **stored-program** or **von Neumann** architecture.

In this project, programs are loaded starting at address `0x100` by convention. Addresses below `0x100` are typically unused.

### Registers

Registers are **special storage slots inside the CPU**. They're tiny (only 5 of them in MARIE), but they're *fast* — the CPU reads/writes them on every single instruction.

| Register | Size    | Full Name              | What it's for                                                         |
| -------- | ------- | ---------------------- | --------------------------------------------------------------------- |
| **AC**   | 16-bit  | Accumulator            | The "screen of the calculator" — every result lands here              |
| **PC**   | 12-bit  | Program Counter        | A bookmark: the address of the **next** instruction to execute        |
| **IR**   | 16-bit  | Instruction Register   | Holds the instruction the CPU is **currently** executing              |
| **MAR**  | 12-bit  | Memory Address Register | "Which memory box am I about to touch?"                              |
| **MBR**  | 16-bit  | Memory Buffer Register | The value travelling **between** the CPU and memory (in either direction) |

In code these are plain Python attributes on the `CPU` class (`marie/cpu.py:40-44`):

```python
self.AC = 0
self.PC = 0
self.IR = 0
self.MAR = 0
self.MBR = 0
```

Why are PC and MAR only 12 bits? Because they hold **addresses**, and there are only 4096 = 2¹² addresses, so 12 bits is enough. AC, IR, and MBR hold full 16-bit values.

#### Why MAR and MBR, when memory is "right there"?

In a real CPU, memory is physically separate from the CPU and connected via wires (a "bus"). To talk to memory you have to:

1. Put the address you want on the address wires → that's **MAR**.
2. Either send a value out on the data wires (write) or read a value coming back (read) → that's **MBR**.

The simulator models this faithfully — every memory access goes through MAR and MBR. You'll see this in the traces below.

---

## 3. What an Instruction Looks Like (the 16-bit word)

Every MARIE instruction is **16 bits**, split into two parts:

```
 bit:  15  14  13  12 | 11 10  9  8  7  6  5  4  3  2  1  0
       +---------------+---------------------------------------+
       |    OPCODE     |              ADDRESS / OPERAND        |
       |   (4 bits)    |                (12 bits)              |
       +---------------+---------------------------------------+
```

- The **top 4 bits** identify the instruction (the **opcode**) — values 0x0 through 0xF (16 possibilities; MARIE uses 10 of them).
- The **bottom 12 bits** are the **operand** — usually a memory address.

### Worked Example

Suppose memory cell `0x100` contains the number `0x3102`. In binary that's:

```
0x3102 = 0011 | 0001 0000 0010
         ^^^^   ^^^^^^^^^^^^^^
         opcode = 0x3 (ADD)
                operand = 0x102 (a memory address)
```

So `0x3102` means: **"ADD the contents of memory[0x102] to AC"**.

### Signed Numbers (Two's Complement)

When MARIE treats a 16-bit value as a signed integer, it uses **two's complement**: if bit 15 is 1, the value is negative. The conversion (`marie/cpu.py:26-28`) is:

```python
def to_signed(word: int) -> int:
    word &= 0xFFFF
    return word - 0x10000 if word & 0x8000 else word
```

Examples:

| Hex      | Unsigned | Signed   |
| -------- | -------- | -------- |
| `0x0005` | 5        | +5       |
| `0x7FFF` | 32767    | +32767   |
| `0x8000` | 32768    | -32768   |
| `0xFFFF` | 65535    | -1       |

This is important for `ADD`, `SUBT`, and `SKIPCOND` — they all treat AC as a signed value.

---

## 4. The Fetch–Decode–Execute Cycle

This is the **single most important idea** in computer architecture. The CPU does the same three things over and over, forever (or until HALT):

```
  ┌───────────────────────┐
  │   FETCH                │   1. Read the instruction at memory[PC]
  │   ─────                │   2. Put it in IR
  │                       │   3. Bump PC by 1 (so next time, fetch the next one)
  └──────────┬────────────┘
             │
  ┌──────────▼────────────┐
  │   DECODE              │   Look at the top 4 bits of IR.
  │   ──────              │   That tells us which instruction it is.
  └──────────┬────────────┘
             │
  ┌──────────▼────────────┐
  │   EXECUTE             │   Actually do the instruction:
  │   ───────             │   read/write memory, update AC, jump, etc.
  └──────────┬────────────┘
             │
             └─── back to FETCH ───┐
                                   │
                                   ▼
                              (repeat forever
                              or until HALT)
```

In code, **one full cycle = one call to `step()`** (`marie/cpu.py:140-211`). Here's the structure (slightly simplified):

```python
def step(self):
    # ---------- FETCH ----------
    self.MAR = self.PC                # "I want to read the cell at PC"
    word = self.memory.read(self.MAR) # actually read it
    self.MBR = word                   # the value comes in via MBR
    self.IR  = word                   # and we copy it to IR
    self.PC  = self.PC + 1            # advance the bookmark

    # ---------- DECODE ----------
    ins  = decode(self.IR)            # split into opcode + address
    op   = ins.mnemonic               # "LOAD", "ADD", "JUMP", ...
    addr = ins.address                # the 12-bit operand

    # ---------- EXECUTE ----------
    if op == "LOAD":
        self.MAR = addr
        self.MBR = self.memory.read(addr)
        self.AC  = self.MBR
    elif op == "ADD":
        ...
    elif op == "JUMP":
        self.PC = addr                # overwrites the +1 we did in fetch
    ...
```

### Two crucial details

1. **PC is incremented during FETCH, before EXECUTE runs.** So when a `JUMP` runs, it overwrites the already-incremented PC. Same for `SKIPCOND`.
2. **Memory accesses always go MAR → MBR.** Even though we *could* "just read directly", the simulator goes through these registers because that's how real hardware works — and it makes the GUI animation meaningful.

---

## 5. The Instruction Set — Every Opcode With a Trace

There are **10 instructions** (`marie/isa.py:9-20`):

| Mnemonic | Opcode | Has operand? | Quick description                               |
| -------- | ------ | ------------ | ----------------------------------------------- |
| LOAD     | `0x1`  | address      | AC ← memory[addr]                               |
| STORE    | `0x2`  | address      | memory[addr] ← AC                               |
| ADD      | `0x3`  | address      | AC ← AC + memory[addr]                          |
| SUBT     | `0x4`  | address      | AC ← AC − memory[addr]                          |
| INPUT    | `0x5`  | (none)       | AC ← next value from input queue                |
| OUTPUT   | `0x6`  | (none)       | output queue ← AC                               |
| HALT     | `0x7`  | (none)       | Stop the CPU                                    |
| SKIPCOND | `0x8`  | condition    | Skip the next instruction if a condition holds  |
| JUMP     | `0x9`  | address      | PC ← addr                                       |
| CLEAR    | `0xA`  | (none)       | AC ← 0                                          |

For each one below I give:
- The full machine-code pattern
- A plain-English description
- A worked trace showing how every register changes

I assume in every trace that the program is at `PC = 0x100` and the operand (where applicable) refers to address `0x102`. I show the **starting state**, then **after FETCH**, then **after EXECUTE**.

---

### LOAD (opcode 0x1) — Copy from memory into AC

**Word format:** `0x1xxx` where `xxx` is the source address.
**Effect:** `AC ← memory[addr]`

**Example assembly:**
```
        ORG 100
        LOAD X       / memory[0x100] = 0x1102
        HALT         / memory[0x101] = 0x7000
X,      DEC 5        / memory[0x102] = 0x0005
```

**Trace** (starting with AC = 0):

| Step              | PC    | MAR   | MBR     | IR      | AC      | Notes                                  |
| ----------------- | ----- | ----- | ------- | ------- | ------- | -------------------------------------- |
| start             | 0x100 | 0x000 | 0x0000  | 0x0000  | 0x0000  | about to execute LOAD X                |
| after FETCH       | 0x101 | 0x100 | 0x1102  | 0x1102  | 0x0000  | IR holds the LOAD instruction          |
| after EXECUTE (1) | 0x101 | 0x102 | 0x1102  | 0x1102  | 0x0000  | MAR ← 0x102 (the address of X)         |
| after EXECUTE (2) | 0x101 | 0x102 | 0x0005  | 0x1102  | 0x0000  | MBR ← memory[0x102] = 5                |
| after EXECUTE (3) | 0x101 | 0x102 | 0x0005  | 0x1102  | 0x0005  | AC ← MBR = 5                           |

---

### STORE (opcode 0x2) — Copy from AC into memory

**Word format:** `0x2xxx`.
**Effect:** `memory[addr] ← AC`

**Example assembly:**
```
        STORE Y      / 0x2103 — save AC into Y
Y,      DEC 0        / memory[0x103] starts at 0
```

**Trace** (starting with AC = 5, PC = 0x100, memory[0x103] = 0):

| Step              | PC    | MAR   | MBR     | IR      | AC      | memory[0x103] |
| ----------------- | ----- | ----- | ------- | ------- | ------- | ------------- |
| start             | 0x100 | 0x000 | 0x0000  | 0x0000  | 0x0005  | 0x0000        |
| after FETCH       | 0x101 | 0x100 | 0x2103  | 0x2103  | 0x0005  | 0x0000        |
| after EXECUTE     | 0x101 | 0x103 | 0x0005  | 0x2103  | 0x0005  | **0x0005**    |

Notice that AC is **unchanged** — STORE only writes outwards.

---

### ADD (opcode 0x3) — Add memory contents to AC

**Word format:** `0x3xxx`.
**Effect:** `AC ← AC + memory[addr]` (signed arithmetic)

**Example assembly:**
```
        ADD X        / 0x3102 — AC = AC + memory[X]
```

**Trace** (starting with AC = 5, memory[0x102] = 10):

| Step              | PC    | MAR   | MBR     | IR      | AC          | Notes               |
| ----------------- | ----- | ----- | ------- | ------- | ----------- | ------------------- |
| start             | 0x100 | 0x000 | 0x0000  | 0x0000  | 0x0005 (=5) | memory[0x102] = 10  |
| after FETCH       | 0x101 | 0x100 | 0x3102  | 0x3102  | 0x0005      |                     |
| after EXECUTE (1) | 0x101 | 0x102 | 0x3102  | 0x3102  | 0x0005      | MAR ← 0x102         |
| after EXECUTE (2) | 0x101 | 0x102 | 0x000A  | 0x3102  | 0x0005      | MBR ← memory[0x102] |
| after EXECUTE (3) | 0x101 | 0x102 | 0x000A  | 0x3102  | **0x000F**  | AC = 5 + 10 = 15    |

---

### SUBT (opcode 0x4) — Subtract memory from AC

**Word format:** `0x4xxx`.
**Effect:** `AC ← AC − memory[addr]` (signed arithmetic)

Identical pattern to ADD. With AC = 15 and memory[0x102] = 10:

| Step          | PC    | MAR   | MBR     | IR      | AC                |
| ------------- | ----- | ----- | ------- | ------- | ----------------- |
| start         | 0x100 | 0x000 | 0x0000  | 0x0000  | 0x000F (=15)      |
| after FETCH   | 0x101 | 0x100 | 0x4102  | 0x4102  | 0x000F            |
| after EXECUTE | 0x101 | 0x102 | 0x000A  | 0x4102  | **0x0005** (=5)   |

If the result would go negative, MARIE wraps using two's complement. E.g. `5 - 10 = -5` → AC becomes `0xFFFB`.

---

### INPUT (opcode 0x5) — Read a value into AC

**Word format:** `0x5000` (operand ignored).
**Effect:** `AC ← <next value pushed by the user>`

In this simulator, INPUT **blocks** until the user clicks a button on the calculator panel. When you press a digit/operation, a number gets queued in `io_bus.input_q`, and INPUT pops it.

**Trace** (you press `5` on the calculator, then the CPU executes INPUT):

| Step          | PC    | MAR   | MBR     | IR      | AC          | Notes                       |
| ------------- | ----- | ----- | ------- | ------- | ----------- | --------------------------- |
| start         | 0x100 | 0x000 | 0x0000  | 0x0000  | 0x0000      | input queue: [5]            |
| after FETCH   | 0x101 | 0x100 | 0x5000  | 0x5000  | 0x0000      |                             |
| after EXECUTE | 0x101 | 0x100 | 0x5000  | 0x5000  | **0x0005**  | AC ← 5 (queue now empty)    |

In the GUI: while INPUT is waiting, the CPU is *paused* until you click something. The Step button won't advance through it until input arrives.

---

### OUTPUT (opcode 0x6) — Write AC to the output

**Word format:** `0x6000`.
**Effect:** `output_queue.push(AC)` — the calculator panel picks it up and shows it.

| Step          | PC    | MAR   | MBR     | IR      | AC          | Notes                       |
| ------------- | ----- | ----- | ------- | ------- | ----------- | --------------------------- |
| start         | 0x100 | 0x000 | 0x0000  | 0x0000  | 0x000F (=15)|                             |
| after FETCH   | 0x101 | 0x100 | 0x6000  | 0x6000  | 0x000F      |                             |
| after EXECUTE | 0x101 | 0x100 | 0x6000  | 0x6000  | 0x000F      | output queue: [15]; calc shows 15 |

AC is unchanged.

---

### HALT (opcode 0x7) — Stop the CPU

**Word format:** `0x7000`.
**Effect:** Sets `halted = True`. The CPU's run loop stops calling `step()`.

| Step          | PC    | IR      | AC      | Notes              |
| ------------- | ----- | ------- | ------- | ------------------ |
| start         | 0x100 | 0x0000  | 0x000F  |                    |
| after FETCH   | 0x101 | 0x7000  | 0x000F  |                    |
| after EXECUTE | 0x101 | 0x7000  | 0x000F  | CPU is now halted  |

To restart, click **Reset** then **Run**.

---

### SKIPCOND (opcode 0x8) — Conditionally skip the next instruction

This is the only "if" in MARIE. It looks at AC and decides whether to skip the **next** instruction.

**Word format:** `0x8XXX` where the operand encodes the condition. **Only the top 2 bits of the operand matter** (`marie/cpu.py:193`):

| Operand   | Condition           | Skip next instruction if... |
| --------- | ------------------- | --------------------------- |
| `0x000`   | SKIPCOND_LT         | AC < 0                      |
| `0x400`   | SKIPCOND_EQ         | AC = 0                      |
| `0x800`   | SKIPCOND_GT         | AC > 0                      |

"Skip the next instruction" means: PC is incremented by **one extra** (so PC becomes PC+2 instead of PC+1).

**Example: `if AC == 0: jump to ZERO_HANDLER`**

```
        SKIPCOND 400     / 0x8400 — skip next if AC == 0
        JUMP NORMAL      / 0x9xxx — runs only if AC != 0
        JUMP ZERO_HANDLER/ 0x9xxx — runs only if AC == 0 (because JUMP NORMAL was skipped)
```

Wait — that's backwards from how you might read it. Read it carefully:

- If AC == 0, SKIPCOND skips the **JUMP NORMAL** line, so we land on **JUMP ZERO_HANDLER**.
- If AC != 0, SKIPCOND does nothing, so we execute **JUMP NORMAL**.

This pattern (`SKIPCOND` immediately followed by two `JUMP`s) is *everywhere* in `calculator.mas` — read it as a tiny if/else.

**Trace** (AC = 0, so skip happens):

| Step          | PC    | IR     | AC     | Notes                                   |
| ------------- | ----- | ------ | ------ | --------------------------------------- |
| start         | 0x100 | 0x0000 | 0x0000 |                                         |
| after FETCH   | 0x101 | 0x8400 | 0x0000 | SKIPCOND 400                            |
| after EXECUTE | **0x102** | 0x8400 | 0x0000 | AC==0 → skip → PC bumped one extra     |

Compare with AC = 5 (skip does NOT happen):

| Step          | PC    | IR     | AC     | Notes                                  |
| ------------- | ----- | ------ | ------ | -------------------------------------- |
| start         | 0x100 | 0x0000 | 0x0005 |                                        |
| after FETCH   | 0x101 | 0x8400 | 0x0005 |                                        |
| after EXECUTE | **0x101** | 0x8400 | 0x0005 | condition false → no skip             |

---

### JUMP (opcode 0x9) — Unconditional branch

**Word format:** `0x9xxx`.
**Effect:** `PC ← addr`. (Overwrites the PC+1 from FETCH.)

| Step          | PC        | IR     | Notes                |
| ------------- | --------- | ------ | -------------------- |
| start         | 0x100     | 0x0000 |                      |
| after FETCH   | 0x101     | 0x9200 | JUMP 200             |
| after EXECUTE | **0x200** | 0x9200 | next fetch from 0x200|

Used for loops (`JUMP LOOP_START`) and to return to the menu (`JUMP START`).

---

### CLEAR (opcode 0xA) — Zero out AC

**Word format:** `0xA000`.
**Effect:** `AC ← 0`.

| Step          | PC    | IR     | AC          |
| ------------- | ----- | ------ | ----------- |
| start         | 0x100 | 0x0000 | 0xABCD      |
| after FETCH   | 0x101 | 0xA000 | 0xABCD      |
| after EXECUTE | 0x101 | 0xA000 | **0x0000**  |

Common pattern: `CLEAR; SUBT X` → AC = -X (for absolute value).

---

## 6. The Assembler: Turning Code Into Numbers

The CPU only understands **numbers**. But humans can't write `0x3102` and remember that it means "ADD memory[0x102]". So we write **assembly**, like:

```
        ADD X
```

…and a program called the **assembler** turns it into the number `0x3102`. In this project that's `marie/assembler.py`.

### Source File Syntax

A `.mas` file (like `programs/calculator.mas`) has these elements:

| Syntax              | Meaning                                                   |
| ------------------- | --------------------------------------------------------- |
| `/ comment`         | Comment (everything after `/` is ignored). `;` also works.|
| `ORG 100`           | "From here on, code goes at address 0x100" (hex)          |
| `LABEL,`            | Names the current address. Use it like `LOAD LABEL` later.|
| `MNEMONIC OPERAND`  | An instruction (e.g. `LOAD X`, `JUMP START`, `HALT`)      |
| `LABEL, DEC 42`     | Reserves one cell, fills it with **decimal** 42           |
| `LABEL, HEX FF`     | Reserves one cell, fills it with **hex** 0xFF             |

### Two-Pass Assembly

The assembler reads the source **twice**:

**Pass 1 — Build the symbol table.** Walk through every line, count how many memory cells it would take, and remember the address of each label.

For example, with this input:
```
        ORG 100
START,  LOAD X
        ADD X
        HALT
X,      DEC 5
```

Pass 1 produces this **symbol table**:

| Label  | Address |
| ------ | ------- |
| START  | 0x100   |
| X      | 0x103   |

**Pass 2 — Emit machine code.** Walk through again, this time turning each line into a 16-bit number. When you see `LOAD X`, look up `X` in the symbol table → `0x103` → emit `0x1103`.

Final memory:

| Address | Value    | Decoded            |
| ------- | -------- | ------------------ |
| 0x100   | `0x1103` | LOAD X             |
| 0x101   | `0x3103` | ADD X              |
| 0x102   | `0x7000` | HALT               |
| 0x103   | `0x0005` | DEC 5 (data)       |

### Why two passes?

Because of **forward references**: `JUMP DONE` might appear *before* the line `DONE, HALT`. Pass 1 records all label addresses first, so Pass 2 can resolve any reference no matter where the label is defined.

---

## 7. The Calculator Program

`programs/calculator.mas` is a menu-driven calculator. The flow:

```
START ─► read CHOICE ─► dispatch chain ─► OP_xxx ─► output ─► JUMP START
                                                                    │
                                                              (loop forever)
```

The **dispatch chain** is a clever pattern. Look at lines 31-35:

```
CHK_ADD, LOAD CHOICE
        SUBT ONE
        SKIPCOND 400
        JUMP CHK_SUB
        JUMP OP_ADD
```

In English: "Load the choice. Subtract 1. If AC is now zero (meaning choice was 1), skip ahead — meaning we don't go to CHK_SUB, we go to OP_ADD instead. Otherwise, jump to CHK_SUB and try again with code 2."

Each operation block follows the same pattern:

1. Read operand(s) with INPUT, store in `X` and `Y`.
2. Compute the result, store in `RESULT`.
3. Output the result.
4. Jump back to `START`.

### Why the algorithms look the way they do

MARIE has **only `ADD` and `SUBT`** for arithmetic. There is no MUL, no DIV, no SQRT — so we have to **build** them ourselves out of repeated additions and subtractions.

| Operation | How it's done                                                       | Where                  |
| --------- | ------------------------------------------------------------------- | ---------------------- |
| Add       | One `ADD` instruction.                                              | lines 82-89            |
| Subtract  | One `SUBT` instruction.                                             | lines 94-101           |
| Multiply  | Loop: `RESULT += X` exactly `Y` times.                              | lines 106-124          |
| Divide    | Loop: subtract Y from X repeatedly, count subtractions.             | lines 129-147          |
| Abs value | If `X < 0`, do `CLEAR; SUBT X` to negate.                           | lines 152-162          |
| Power     | Nested loops: outer counts down `Y`, inner does multiplication.     | lines 168-199          |
| Sqrt      | Increment a candidate while `(candidate+1)² ≤ X`. Squaring uses an inner repeated-addition loop. | lines 206-238 |

### Annotated Multiply Loop

Here are lines 106-124 with what each line does:

```
OP_MUL, INPUT              / read X (the multiplicand)
        STORE X
        INPUT              / read Y (the multiplier)
        STORE Y
        CLEAR              / AC = 0
        STORE RESULT       / RESULT = 0
MUL_LP, LOAD Y             /---- top of loop ----
        SKIPCOND 800       / if Y > 0, skip the JUMP MUL_DN below (i.e. continue looping)
        JUMP MUL_DN        / otherwise (Y == 0), exit the loop
        LOAD RESULT        / RESULT = RESULT + X
        ADD X
        STORE RESULT
        LOAD Y             / Y = Y - 1
        SUBT ONE
        STORE Y
        JUMP MUL_LP        / go back to top of loop
MUL_DN, LOAD RESULT        / loop done; output RESULT
        OUTPUT
        JUMP START         / go back to menu
```

If you understand this loop, you understand 80% of the program — divide, power, and sqrt all use the same shape (`SKIPCOND`/`JUMP`/`JUMP` for the loop test, then update, then `JUMP back`).

---

## 8. End-to-End Trace: Computing `2 + 3`

Let's walk through what happens when you press **2 + 3 =** on the calculator.

### What the calculator panel sends to the CPU

When you click these buttons, the calculator panel translates them into a sequence of numbers in the input queue. For "2 + 3 =":

```
input_q = [1, 2, 3]
          │  │  │
          │  │  └── Y operand
          │  └───── X operand
          └──────── choice code: 1 = ADD
```

(The actual UI translates "2 + 3 =" into the choice/X/Y triple before pushing.)

### What the CPU does

We start at `START` (address 0x100). Below is an abbreviated trace — only the *interesting* register changes are shown.

| #   | Instruction       | After this instruction… (key changes)                          |
| --- | ----------------- | -------------------------------------------------------------- |
| 1   | `INPUT`           | AC = 1 (the choice code)                                       |
| 2   | `STORE CHOICE`    | memory[CHOICE] = 1                                             |
| 3   | `LOAD CHOICE`     | AC = 1                                                         |
| 4   | `SKIPCOND 400`    | AC ≠ 0, no skip                                                |
| 5   | `JUMP CHK_ADD`    | PC = CHK_ADD                                                   |
| 6   | `LOAD CHOICE`     | AC = 1                                                         |
| 7   | `SUBT ONE`        | AC = 1 - 1 = 0                                                 |
| 8   | `SKIPCOND 400`    | AC == 0, **skip**: PC bumped past `JUMP CHK_SUB`               |
| 9   | `JUMP OP_ADD`     | PC = OP_ADD — we've dispatched to the ADD handler              |
| 10  | `INPUT`           | AC = 2                                                         |
| 11  | `STORE X`         | memory[X] = 2                                                  |
| 12  | `INPUT`           | AC = 3                                                         |
| 13  | `STORE Y`         | memory[Y] = 3                                                  |
| 14  | `LOAD X`          | AC = 2                                                         |
| 15  | `ADD Y`           | AC = 2 + 3 = **5**                                             |
| 16  | `OUTPUT`          | output_q gets 5; calculator displays "5"                       |
| 17  | `JUMP START`      | PC = START — ready for the next operation                      |

That's it — addition takes about 17 instructions. The calculator panel reads the value from the output queue and updates its display.

For multiply or divide, you'd see *many more* steps because of the loop iterations.

---

## 9. The GUI — What You're Looking At

The GUI is built with **CustomTkinter** (a modern theme on top of Python's built-in Tkinter). It's defined in `gui/app.py`.

### Window Layout

```
+--------------------+--------------------------+--------------------------+
|                    |                          |                          |
|                    |     CPU Panel            |                          |
|   Calculator       |   AC  : 0x000F  (15)     |                          |
|   Panel            |   PC  : 0x100            |                          |
|                    |   IR  : 0x3102           |     Memory Panel         |
|   [display]        |   MAR : 0x102            |                          |
|   [ status ]       |   MBR : 0x000A           |   Addr | Sym  | Hex      |
|                    |                          |   ---- | ---- | -------- |
|   7 8 9 ÷          +--------------------------+   100  |START | 0x5000   |
|   4 5 6 ×          |                          |   101  |      | 0x2103   |
|   1 2 3 -          |     Code Panel           |   102  | X    | 0x0002   |
|   0 . ± +          |  100: START, INPUT       |   103  | Y    | 0x0003   |
|       =  C         |  101:        STORE...    |   ...                    |
|                    |  102:        LOAD CH...  |                          |
+--------------------+                          |                          |
| Controls Panel     |  (current line is        |                          |
|  ▶ Run   ⏩ Step    |   highlighted in green)  |                          |
|  ⏸ Pause  ↺ Reset  |                          |                          |
|  Speed: ▬▬▬▬○      |                          |                          |
+--------------------+--------------------------+--------------------------+
```

### Per-Panel Walkthrough

#### Calculator Panel (left, top)
A normal-looking calculator. Buttons 0–9, +, −, ×, ÷, |x|, ^, √, =, C (clear), ± (negate), ⌫ (backspace). When you click a button, the panel:
1. Updates its own display.
2. When you press an operator and `=`, it pushes the right sequence of numbers (`[choice_code, X, Y]`) into the **input queue**.
3. Polls the **output queue** for results from the CPU and shows them.

#### Controls Panel (left, bottom)
- **▶ Run** — start/resume the CPU. It runs continuously, pacing itself by the speed slider.
- **⏩ Step** — execute exactly one instruction (one full fetch-decode-execute), then pause.
- **⏸ Pause** — stop running. The CPU sits waiting.
- **↺ Reset** — reload the program, zero all registers, set PC back to 0x100.
- **Speed slider** — milliseconds between instructions, 0 to 2000. Use ~1000 ms when you want to *see* what's happening; 0 ms for fast execution.

#### CPU Panel (middle, top)
Shows all 5 registers, each with its **hex value** and **signed decimal interpretation**. Whenever a register changes, the row briefly **flashes yellow** for ~180 ms, then fades back. This is your visual indicator that "the CPU just touched this register".

Watch the yellow flashes when you click **Step** — they tell the story of one instruction.

#### Code Panel (middle, bottom)
The original `.mas` source code, with line numbers. The line corresponding to the **current PC** is highlighted **green**. The panel auto-scrolls so the current line stays visible.

This is *the* most important thing to watch when learning — you can see "the CPU is right here, about to execute *this* line".

#### Memory Panel (right, full height)
A scrollable table showing every memory cell that's actually used (instructions and data). Columns:

| Column   | Meaning                                                       |
| -------- | ------------------------------------------------------------- |
| Addr     | Hex address (`100`, `101`, …)                                 |
| Sym      | Label name if any (e.g. `START`, `X`, `RESULT`)               |
| Hex      | The 16-bit value stored there                                 |
| Decoded  | If it looks like an instruction, the disassembly (e.g. `LOAD X`) |

Highlighting:
- **Green row** — the cell PC currently points at (the next instruction to fetch).
- **Amber row** — the cell MAR currently points at (the operand the current instruction is touching).
- Alternating gray rows for readability.

### Threading model (briefly)

The CPU runs on a **background thread** so the GUI stays responsive (`gui/app.py` starts the thread in `start_thread()`). The CPU thread fires "register changed" callbacks; the main (GUI) thread polls these callbacks ~30 times a second and redraws the panels. You don't need to worry about this — it's why the simulator stays smooth even at 0 ms speed.

---

## 10. How to Trace a Program in the GUI (Demo Recipe)

This is what to do during a demo / viva to walk through a program convincingly.

### Setup

```bash
pip install -r requirements.txt
python main.py
```

The window opens with the calculator program already loaded.

### Step-by-step demo

1. **Click ⏸ Pause** immediately. The CPU stops; nothing should happen on its own from now on.
2. **Click ↺ Reset.** PC goes to `0x100`, all other registers to 0, memory is reloaded fresh.
3. **Drag the speed slider** to about 1000 ms — slow enough to see what changes.
4. **Click ⏩ Step once.** Observe:
   - In the **CPU Panel**: PC flashes (now `0x101`), MAR flashes (now `0x100`), MBR/IR flash with the instruction word. AC may flash too (e.g. for LOAD).
   - In the **Code Panel**: the green highlight moved to the next line.
   - In the **Memory Panel**: the green-highlighted row moved.
   - The first instruction is `INPUT` — so AC will only get a value once you press a calculator button.
5. **The CPU is waiting on INPUT.** Click `1` then `=` on the calculator (this queues choice code `1`).
6. **Click ⏩ Step** repeatedly — you'll see the dispatch chain run: it loads CHOICE, subtracts 1, finds AC == 0, takes the SKIPCOND branch, and jumps to `OP_ADD`.
7. **OP_ADD's first instruction is INPUT again** — now click `2`, then `+`, then `3`, then `=`. (The calculator panel queues the operands.)
8. **Keep clicking Step** — you'll see `STORE X`, `INPUT`, `STORE Y`, `LOAD X`, `ADD Y`, `OUTPUT`. After OUTPUT, the calculator display shows `5`.
9. **Click ▶ Run** to let it loop back to the menu by itself.

### What to point at when explaining

| You're explaining…              | Show this                                                  |
| ------------------------------- | ---------------------------------------------------------- |
| "Fetch reads the instruction"   | Watch MAR → MBR → IR all flash on the same Step click      |
| "PC always advances by 1"       | Watch PC tick from `0x100` to `0x101` to `0x102` …         |
| "JUMP changes PC"               | After a JUMP step, PC jumps to a different number entirely |
| "SKIPCOND skips one"            | After a SKIPCOND step where condition is true, PC went up by 2 instead of 1 |
| "LOAD copies memory → AC"       | Watch MAR → MBR → AC light up in that order                |
| "STORE copies AC → memory"      | Watch the memory panel: a memory row's hex value changes   |
| "ADD uses signed arithmetic"    | Look at the AC's decimal column — it can go negative       |

---

## 11. Quick Reference Cheat Sheet

### All 10 Opcodes

| Mnem.    | Hex   | Operand    | Meaning                                              |
| -------- | ----- | ---------- | ---------------------------------------------------- |
| LOAD     | `0x1` | address    | AC ← M[addr]                                         |
| STORE    | `0x2` | address    | M[addr] ← AC                                         |
| ADD      | `0x3` | address    | AC ← AC + M[addr]                                    |
| SUBT     | `0x4` | address    | AC ← AC − M[addr]                                    |
| INPUT    | `0x5` | —          | AC ← next user input                                 |
| OUTPUT   | `0x6` | —          | display ← AC                                         |
| HALT     | `0x7` | —          | stop CPU                                             |
| SKIPCOND | `0x8` | 000/400/800 | skip next if AC <0 / =0 / >0                       |
| JUMP     | `0x9` | address    | PC ← addr                                            |
| CLEAR    | `0xA` | —          | AC ← 0                                               |

### All 5 Registers

| Name | Size    | Purpose                              |
| ---- | ------- | ------------------------------------ |
| AC   | 16 bits | Accumulator (result of arithmetic)   |
| PC   | 12 bits | Address of next instruction          |
| IR   | 16 bits | Current instruction being executed   |
| MAR  | 12 bits | Address being accessed in memory     |
| MBR  | 16 bits | Value travelling to/from memory      |

### SKIPCOND Conditions

| Operand  | Skip next instruction if… |
| -------- | ------------------------- |
| `000`    | AC < 0                    |
| `400`    | AC = 0                    |
| `800`    | AC > 0                    |

### Memory Layout (this project)

| Range               | Used for                                            |
| ------------------- | --------------------------------------------------- |
| `0x000` – `0x0FF`   | Unused                                              |
| `0x100` – `0x1xx`   | Instructions (the program)                          |
| `0x1xx` – end       | Data (X, Y, RESULT, CHOICE, TEMP, constants ONE…SEVEN) |
| up to `0xFFF`       | Available but unused                                |

### Useful File Map

| File                      | What's in it                                          |
| ------------------------- | ----------------------------------------------------- |
| `main.py`                 | Entry point — just calls `gui.app.main()`             |
| `marie/cpu.py`            | Registers, fetch-decode-execute, run loop             |
| `marie/isa.py`            | Opcode constants, decode/encode helpers               |
| `marie/memory.py`         | 4096-cell memory model                                |
| `marie/assembler.py`      | Two-pass assembler                                    |
| `marie/io_bus.py`         | Input/output queues                                   |
| `gui/app.py`              | Main window, panel layout, threading                  |
| `gui/cpu_panel.py`        | Register display                                      |
| `gui/memory_panel.py`     | Memory table with PC/MAR highlighting                 |
| `gui/code_panel.py`       | Source code display with green PC highlight           |
| `gui/calculator_panel.py` | Calculator buttons + display                          |
| `gui/controls_panel.py`   | Run/Step/Pause/Reset + speed slider                   |
| `programs/calculator.mas` | The assembly program being simulated                  |

---

**That's everything.** If you can:
- name all 5 registers and what they do,
- explain the fetch-decode-execute cycle,
- trace a `LOAD`/`ADD`/`STORE` sequence by hand,
- read a `SKIPCOND` + `JUMP` + `JUMP` block as if/else,
- and demo the GUI by clicking Step and pointing out what flashes,

…you understand this project. Good luck with the course!
