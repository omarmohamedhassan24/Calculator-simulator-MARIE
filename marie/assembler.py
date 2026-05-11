"""Two-pass MARIE assembler.

Source format (matches the standard MARIE.jar simulator):
    / line comment
    ORG 100              ; set base address (hex)
    LABEL,  INSTR OPND   ; label is optional, ends with ','
    X,      DEC 5        ; data: signed decimal
    H,      HEX FF       ; data: hex literal
"""

# `dataclass` is a decorator that auto-generates __init__/__repr__/__eq__ from
# the class fields — like a Java record (or Lombok @Data POJO).
# `field(default_factory=...)` is how you specify a per-instance default for
# a mutable container. (If you wrote `dict = {}` directly, ALL instances would
# share ONE dict — Python's classic mutable-default trap. Java doesn't have
# this issue because field initializers run on every constructor call.)
from dataclasses import dataclass, field
from typing import Dict, List

# Relative import from the same `marie` package.
from .isa import OPCODES, NO_OPERAND, DIRECTIVES


class AssemblerError(Exception):
    """Custom exception class (Java: extends RuntimeException) carrying the
    failing source line number alongside the message."""
    def __init__(self, line_no: int, message: str):
        # `super().__init__(...)` ~ `super(message)` in Java's exception hierarchy.
        super().__init__(f"line {line_no}: {message}")
        # Extra field on the exception so callers can read the line number
        # programmatically. Java equivalent: a `private final int lineNo;`
        # plus a getter.
        self.line_no = line_no


# `@dataclass` generates the constructor, __repr__, __eq__ for us.
# Java equivalent (roughly):
#   public record AssembledProgram(
#       Map<Integer, Integer> image,
#       Map<String, Integer> symbols,
#       Map<Integer, Integer> lineToAddr,
#       Map<Integer, Integer> addrToLine,
#       List<String> sourceLines,
#       int baseAddress
#   ) {}
@dataclass
class AssembledProgram:
    image: Dict[int, int] = field(default_factory=dict)         # address -> 16-bit word
    symbols: Dict[str, int] = field(default_factory=dict)       # label -> address
    line_to_addr: Dict[int, int] = field(default_factory=dict)  # source line -> address
    addr_to_line: Dict[int, int] = field(default_factory=dict)  # address -> source line
    source_lines: List[str] = field(default_factory=list)       # raw source by line
    base_address: int = 0                                       # first ORG (or 0)


def _strip_comment(line: str) -> str:
    """Drop everything after a '/' or ';' marker, then trim trailing whitespace."""
    # MARIE uses '/' for comments. Also tolerate ';' for friendliness.
    for marker in ("/", ";"):
        # `str.find(s)` returns the index of the first match, or -1 if absent.
        # Java equivalent: `String.indexOf(s)` (same -1 sentinel).
        i = line.find(marker)
        if i != -1:
            # `line[:i]` is a slice — substring(0, i) in Java.
            line = line[:i]
    # `rstrip()` is `String.stripTrailing()` in Java 11+.
    return line.rstrip()


def _parse_int_or_fail(operand: str, base: int, line_no: int, error_msg: str) -> int:
    """Parse operand as int in `base`. Raise AssemblerError(error_msg) if invalid."""
    # `try / except` ~ `try / catch`. Without the try, a bad input crashes the
    # whole assembler instead of producing a friendly "line N: invalid X" error.
    try:
        # `int(text, base)` parses with the given radix. Java equivalent:
        # `Integer.parseInt(operand.strip(), base)`. ValueError on failure.
        return int(operand.strip(), base)
    except ValueError:
        # Re-throw as our own exception type so callers can catch one class.
        raise AssemblerError(line_no, error_msg)


def assemble(source: str) -> AssembledProgram:
    # Build a blank program object using the dataclass's auto-constructor.
    program = AssembledProgram()
    # `splitlines()` splits on any newline (\n, \r\n, \r). Java equivalent:
    # `source.split("\\R")` (regex for "any line break") or similar.
    program.source_lines = source.splitlines()

    # ---------- Pass 1: collect labels, remember each line's address ----------
    pc = 0                # current address as we walk the source
    base_set = False      # have we recorded the first ORG yet?
    # `parsed` holds rows for pass 2: (line_no, address, mnemonic, operand).
    parsed: List[tuple] = []

    # `enumerate(seq, start=1)` yields (index, value) pairs starting from 1.
    # Java equivalent: a `for (int i = 1; i <= source.size(); i++)` loop.
    for line_no, raw in enumerate(program.source_lines, start=1):
        # Drop comments, then strip surrounding whitespace.
        text = _strip_comment(raw).strip()
        # Skip blank lines.
        if not text:
            continue

        # Optional "LABEL," prefix.
        # `str.partition(sep)` always returns a 3-tuple: (before, sep, after).
        # If the separator is absent, before = whole string, sep = "", after = "".
        # Java equivalent: a manual `indexOf` + `substring` pair, or splitting once.
        label_part, sep, rest = text.partition(",")
        if sep:
            # We had a comma => `label_part` is the label.
            label = label_part.strip().upper()
            # Validate: label must be alphanumeric (underscores allowed).
            # `replace("_", "")` strips underscores so we can check `isalnum()`.
            # Java equivalent: `label.replace("_","").chars().allMatch(Character::isLetterOrDigit)`.
            if not label.replace("_", "").isalnum():
                raise AssemblerError(line_no, f"invalid label '{label}'")
            text = rest.strip()
            if not text:
                raise AssemblerError(line_no, "label must be followed by an instruction on the same line")
        else:
            # No comma => no label on this line.
            label = None

        # Split mnemonic and operand on the FIRST whitespace run.
        # `split(None, 1)` splits on whitespace, max 2 pieces. Java equivalent:
        # `text.split("\\s+", 2)`.
        parts = text.split(None, 1)
        mnemonic = parts[0].upper()
        # Conditional expression: take parts[1] if it exists, else None.
        # Java: parts.length > 1 ? parts[1].strip() : null
        operand = parts[1].strip() if len(parts) > 1 else None

        # ORG sets the program counter; it does not emit a word.
        if mnemonic == "ORG":
            if operand is None:
                raise AssemblerError(line_no, "ORG requires an address")
            pc = _parse_int_or_fail(operand, 16, line_no, f"ORG: invalid hex address '{operand}'")
            # Record the very first ORG as the program's base address.
            if not base_set:
                program.base_address = pc
                base_set = True
            continue

        # Validate the mnemonic against the union of real opcodes + directives.
        # `mnemonic not in S` ~ `!s.contains(mnemonic)` — Set.contains in Java.
        if mnemonic not in OPCODES and mnemonic not in DIRECTIVES:
            raise AssemblerError(line_no, f"unknown mnemonic '{mnemonic}'")

        if label:
            # Reject duplicate labels (would silently overwrite the first one).
            if label in program.symbols:
                raise AssemblerError(line_no, f"duplicate label '{label}'")
            # Java: program.symbols.put(label, pc);
            program.symbols[label] = pc

        # Remember this line's address for pass 2.
        # Tuples are immutable lists; appending one is `list.add(...)` in Java.
        parsed.append((line_no, pc, mnemonic, operand))
        # Two-way mapping so the GUI can highlight source <-> address.
        program.line_to_addr[line_no] = pc
        program.addr_to_line[pc] = line_no
        # Each instruction occupies one word.
        pc += 1

    # ---------- Pass 2: emit one 16-bit word per parsed line ----------
    # All labels are known now, so forward references resolve cleanly.
    # Tuple unpacking again: split each (line_no, addr, mnemonic, operand) row.
    for line_no, addr, mnemonic, operand in parsed:

        # Data directives: DEC and HEX differ only in base + wording.
        if mnemonic in ("DEC", "HEX"):
            if operand is None:
                raise AssemblerError(line_no, f"{mnemonic} requires a value")
            # Ternary expressions (`A if cond else B`) for the differing parts.
            base = 10 if mnemonic == "DEC" else 16
            kind = "decimal" if mnemonic == "DEC" else "hex"
            value = _parse_int_or_fail(operand, base, line_no,
                                       f"{mnemonic}: invalid {kind} '{operand}'")
            # Truncate to 16 bits and store at this address.
            program.image[addr] = value & 0xFFFF
            continue

        # Look up the 4-bit opcode for the mnemonic.
        opcode = OPCODES[mnemonic]

        # Address-less instructions: only the opcode matters.
        # `(opcode << 12)` puts the 4 bits in the high nibble; the low 12 bits
        # are zero. Final & 0xFFFF defends against any wider int.
        if mnemonic in NO_OPERAND:
            program.image[addr] = (opcode << 12) & 0xFFFF
            continue

        # Every remaining instruction (LOAD/STORE/ADD/SUBT/SKIPCOND/JUMP) needs an operand.
        if operand is None:
            raise AssemblerError(line_no, f"{mnemonic} requires an operand")

        # SKIPCOND: operand is a literal hex condition code (000 / 400 / 800).
        if mnemonic == "SKIPCOND":
            cond = _parse_int_or_fail(operand, 16, line_no,
                                      f"SKIPCOND: invalid condition '{operand}'")
            # Pack: [opcode << 12] | [cond & 0xFFF].
            program.image[addr] = ((opcode << 12) | (cond & 0xFFF)) & 0xFFFF
            continue

        # LOAD / STORE / ADD / SUBT / JUMP — operand is a label OR a hex address.
        target = operand.strip().upper()
        # Try the symbol table first. `in` ~ Java's `Map.containsKey`.
        if target in program.symbols:
            address = program.symbols[target]
        else:
            # Fall back to literal hex address. `int(s, 16)` parses base 16.
            try:
                address = int(target, 16)
            except ValueError:
                # Not a known label and not valid hex => error.
                raise AssemblerError(line_no, f"undefined symbol '{operand}'")
        # Pack opcode + 12-bit address into one 16-bit word.
        program.image[addr] = ((opcode << 12) | (address & 0xFFF)) & 0xFFFF

    return program


def load_into_memory(program: AssembledProgram, memory) -> None:
    """Apply the assembled image to a Memory instance without firing listeners."""
    # `dict.items()` yields (key, value) pairs. Java equivalent:
    # `for (var entry : image.entrySet()) { ... entry.getKey() ... entry.getValue() ... }`.
    for addr, word in program.image.items():
        # We poke the underlying list directly to bypass the listener machinery
        # (used during reset; a flood of GUI updates would lag the UI).
        memory._cells[addr] = word & 0xFFFF
