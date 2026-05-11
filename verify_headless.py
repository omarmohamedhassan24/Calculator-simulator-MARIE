"""Run the calculator.mas program headlessly through the MARIE simulator
and verify every operation produces the expected result.

Run with:  python verify_headless.py
"""

from pathlib import Path

from marie.assembler import assemble, load_into_memory
from marie.cpu import CPU
from marie.io_bus import IOBus
from marie.memory import Memory


CASES = [
    # (label, choice, args, expected)
    ("ADD  5 + 3",        1, [5, 3],  8),
    ("ADD  -5 + 3",       1, [-5, 3], -2),
    ("SUB  10 - 7",       2, [10, 7], 3),
    ("SUB  7 - 10",       2, [7, 10], -3),
    ("MUL  4 * 6",        3, [4, 6],  24),
    ("MUL  4 * 0",        3, [4, 0],  0),
    ("DIV  20 / 4",       4, [20, 4], 5),
    ("DIV  17 / 5",       4, [17, 5], 3),
    ("ABS  -7",           5, [-7],    7),
    ("ABS  0",            5, [0],     0),
    ("POW  2 ^ 5",        6, [2, 5],  32),
    ("POW  3 ^ 0",        6, [3, 0],  1),
    ("SQRT 25",           7, [25],    5),
    ("SQRT 10",           7, [10],    3),
    ("SQRT 0",            7, [0],     0),
]


def run_one(case_label: str, choice: int, args: list, expected: int) -> bool:
    src = Path("programs/calculator.mas").read_text()
    prog = assemble(src)

    mem = Memory()
    load_into_memory(prog, mem)

    io = IOBus()
    io.push_input(choice)
    for a in args:
        io.push_input(a)

    cpu = CPU(mem, io)
    cpu.set_pc(prog.base_address)

    # Run instructions until we get an OUTPUT or hit a hard cap.
    max_steps = 200_000
    steps = 0
    while steps < max_steps and not cpu.halted:
        cpu.step()
        steps += 1
        out = io.get_output_nowait()
        if out is not None:
            ok = out == expected
            print(f"[{'OK ' if ok else 'FAIL'}] {case_label:18s}  got {out:>5}  expected {expected:>5}  ({steps} steps)")
            return ok

    print(f"[FAIL] {case_label:18s}  no output (steps={steps}, halted={cpu.halted})")
    return False


def main() -> int:
    failures = 0
    for label, choice, args, expected in CASES:
        if not run_one(label, choice, args, expected):
            failures += 1
    print()
    if failures:
        print(f"{failures} / {len(CASES)} test(s) failed")
        return 1
    print(f"All {len(CASES)} tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
