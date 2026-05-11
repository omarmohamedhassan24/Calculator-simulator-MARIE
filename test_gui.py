"""End-to-end GUI test: schedule simulated clicks via Tk's after(), let the
real mainloop run, capture results, then quit. Run:  python test_gui.py
"""

from gui.app import App


SCRIPT = [
    # (delay_ms, action_name, *args)
    (50,   "speed",  0),
    (100,  "type",   "5"),
    (110,  "type",   "7"),
    (120,  "op",     "+"),
    (130,  "type",   "3"),
    (140,  "equals"),
    (1500, "expect", "57 + 3", "60"),
    (1600, "clear"),
    (1650, "type",   "2"),
    (1660, "type",   "5"),
    (1670, "op",     "√"),
    (5500, "expect", "sqrt(25)", "5"),
    (5600, "clear"),
    (5650, "type",   "2"),
    (5660, "op",     "^"),
    (5670, "type",   "5"),
    (5680, "equals"),
    (8000, "expect", "2^5", "32"),
    (8100, "quit"),
]


def main() -> None:
    app = App()
    results: list[tuple[str, str, str, bool]] = []

    def do(action, *args):
        if action == "speed":
            app._cpu.set_speed(args[0])
        elif action == "type":
            app._calc._handle_digit(args[0])
        elif action == "op":
            app._calc._handle_op(args[0])
        elif action == "equals":
            app._calc._handle_equals()
        elif action == "clear":
            app._calc._handle_clear()
        elif action == "expect":
            label, expected = args
            actual = app._calc._display.cget("text")
            ok = actual == expected
            results.append((label, expected, actual, ok))
            cpu = app._cpu
            qsize = app._io.input_q.qsize()
            print(
                f"[{'OK ' if ok else 'FAIL'}] {label:12s} expected {expected:>4}  got {actual:>4}  "
                f"PC=0x{cpu.PC:03X} AC={cpu.AC} halted={cpu.halted} "
                f"awaiting_input={cpu.is_waiting_for_input} input_q={qsize}"
            )
        elif action == "quit":
            print()
            failures = [r for r in results if not r[3]]
            if failures:
                print(f"{len(failures)} GUI test(s) failed.")
            else:
                print(f"All {len(results)} GUI tests passed.")
            app._cpu.stop_thread()
            app.destroy()

    for delay, action, *args in SCRIPT:
        app.after(delay, lambda a=action, ar=args: do(a, *ar))

    app.mainloop()


if __name__ == "__main__":
    main()
