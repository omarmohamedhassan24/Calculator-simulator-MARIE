"""MARIE main memory: 4096 words, each 16 bits wide."""

# Callable[[ParamTypes...], ReturnType] is a type hint describing a function.
# Java equivalent: a @FunctionalInterface, e.g. TriConsumer<Integer, Integer, Integer>
# (three int params, no return).
from typing import Callable, List

# Module-level constants. Python doesn't have `final` — UPPERCASE is just a
# convention meaning "treat me as a constant".
MEMORY_SIZE = 4096
WORD_MASK = 0xFFFF  # 16-bit word mask (same as Java: 0xFFFF)
ADDR_MASK = 0xFFF   # 12-bit address mask

# A type alias. Below, `WriteListener` is used as a typedef for the callback
# signature `(address, old_value, new_value) -> void`. Compare to Java:
#   interface WriteListener { void accept(int addr, int old, int neu); }
WriteListener = Callable[[int, int, int], None]


class Memory:
    # `__init__` is the constructor (a "dunder" method — double-underscore).
    # `self` is Python's `this`; it's an explicit first parameter on every method.
    # `-> None` says the constructor returns nothing (Java: `void`).
    def __init__(self) -> None:
        # `[0] * MEMORY_SIZE` builds a list of 4096 zeros. Java equivalent:
        # `int[] cells = new int[MEMORY_SIZE];` (which Java auto-zeros).
        # The leading underscore in `_cells` is a Python convention for
        # "package-private/private" (not enforced by the language).
        self._cells: List[int] = [0] * MEMORY_SIZE
        # An empty list to hold registered listeners. Java: `new ArrayList<WriteListener>()`.
        self._listeners: List[WriteListener] = []

    def read(self, addr: int) -> int:
        # Mask the address to 12 bits before indexing — defends against any
        # caller passing a too-wide value (Python ints aren't capped at 32 bits).
        # `[i]` indexing is identical to Java array access.
        return self._cells[addr & ADDR_MASK]

    def write(self, addr: int, value: int) -> None:
        # Truncate inputs to their valid widths.
        addr = addr & ADDR_MASK
        new = value & WORD_MASK
        # Capture old value so we can compare and notify only on real changes.
        old = self._cells[addr]
        # Plain index-assignment, same as Java: cells[addr] = new;
        self._cells[addr] = new
        # Only fire listeners if the value actually changed (avoids redundant
        # GUI repaints when writes are no-ops).
        if old != new:
            # `for x in collection` iterates like Java's enhanced for-loop.
            for listener in self._listeners:
                # Calling a callback by name — same as Java's
                # `listener.accept(addr, old, new)` on a functional interface.
                listener(addr, old, new)

    def load_image(self, image: List[int], base: int = 0) -> None:
        # `base: int = 0` is a default argument (call as `load_image(img)` for base=0).
        # Bulk-load words from a list. Used by reset; intentionally does NOT
        # fire listeners (avoids a flood of GUI updates on a full reload).
        # `enumerate(image)` yields (index, value) pairs — like Java's
        # `for (int i = 0; i < image.size(); i++) { var word = image.get(i); ... }`.
        for i, word in enumerate(image):
            # Wrap-around just in case base+i goes past 4095.
            self._cells[(base + i) & ADDR_MASK] = word & WORD_MASK

    def clear(self) -> None:
        # Replace the whole list with a fresh zeroed one. Equivalent to
        # `Arrays.fill(cells, 0)` followed by reusing the array, but this
        # rebinds `_cells` to a brand-new list — the old one is GC'd.
        self._cells = [0] * MEMORY_SIZE

    def subscribe(self, listener: WriteListener) -> None:
        # Observer pattern. Java equivalent:
        # `addPropertyChangeListener(PropertyChangeListener l)`.
        self._listeners.append(listener)

    def snapshot(self) -> List[int]:
        # `list(self._cells)` makes a shallow copy. Returning the internal list
        # would let callers mutate our state — Java equivalent of returning a
        # `Collections.unmodifiableList(cells)` or `new ArrayList<>(cells)`.
        return list(self._cells)
