"""MARIE Instruction Set Architecture.

Each instruction is one 16-bit word, split as:
    [4-bit opcode][12-bit address operand]

Address-less instructions (INPUT, OUTPUT, HALT, CLEAR) ignore the operand.
"""

# `from X import Y` is Python's equivalent of `import X.Y;` in Java.
# `Tuple[str, int]` is a generic type hint meaning "a 2-element tuple holding
# (str, int)" — Java equivalent: a Pair<String, Integer> or a record(String, int).
from typing import Tuple


# A plain `dict` is Python's HashMap. Curly braces here are a dict *literal*
# (NOT a Java-style block), much like `Map.of("LOAD", 0x1, ...)`.
# This table maps each MARIE mnemonic to its 4-bit opcode (the high nibble of
# the 16-bit instruction word).
OPCODES = {
    "LOAD":     0x1,   # AC <- M[addr]                  (load word from memory)
    "STORE":    0x2,   # M[addr] <- AC                  (store AC into memory)
    "ADD":      0x3,   # AC <- AC + M[addr]             (signed add)
    "SUBT":     0x4,   # AC <- AC - M[addr]             (signed subtract)
    "INPUT":    0x5,   # AC <- (number from user)
    "OUTPUT":   0x6,   # (display AC)
    "HALT":     0x7,   # stop the CPU
    "SKIPCOND": 0x8,   # skip next instruction if condition holds
    "JUMP":     0x9,   # PC <- addr                     (unconditional jump)
    "CLEAR":    0xA,   # AC <- 0
}

# Dict comprehension: build the reverse map (opcode -> mnemonic).
# The Java equivalent would be:
#   OPCODES.entrySet().stream()
#          .collect(Collectors.toMap(Map.Entry::getValue, Map.Entry::getKey));
MNEMONICS = {opcode: name for name, opcode in OPCODES.items()}

# `set` literals use curly braces with values only (no `:`). This is
# equivalent to Java's Set.of("INPUT", "OUTPUT", "HALT", "CLEAR").
# These mnemonics ignore the 12-bit operand field.
NO_OPERAND = {"INPUT", "OUTPUT", "HALT", "CLEAR"}

# Assembler-only directives (not real opcodes — they tell the assembler how
# to lay out the program in memory or store data).
DIRECTIVES = {"ORG", "DEC", "HEX"}

# SKIPCOND condition codes live in the operand field (top 2 bits).
# Hex literals like 0x000 are exactly the same as Java's 0x000.
SKIPCOND_LT = 0x000  # skip if AC <  0
SKIPCOND_EQ = 0x400  # skip if AC == 0
SKIPCOND_GT = 0x800  # skip if AC >  0


def decode(word: int) -> Tuple[str, int]:
    """Split a 16-bit word into (mnemonic, address)."""
    # Mask off everything above bit 15 (16-bit word). Same as Java's
    # `word &= 0xFFFF`. Python ints have unlimited precision, so we have to
    # mask explicitly — Java's 32-bit `int` would overflow naturally.
    word &= 0xFFFF
    # Top 4 bits = opcode. `>> 12` is the same right-shift as Java.
    # The extra `& 0xF` defends against accidental high bits from a wider int.
    opcode = (word >> 12) & 0xF
    # Bottom 12 bits = address operand.
    address = word & 0xFFF
    # `dict.get(key, default)` is exactly `Map.getOrDefault(key, default)` in Java.
    # The fallback string only fires for invalid opcodes (won't happen for
    # valid MARIE programs, but keeps the function total).
    # f"..." is an f-string — Python's String.format / templated literal:
    #   f"???({opcode:X})"  ==  String.format("???(%X)", opcode)
    mnemonic = MNEMONICS.get(opcode, f"???({opcode:X})")
    # Returning multiple values with a comma builds a tuple — like Java's
    # `Map.entry(mnemonic, address)` or a Pair. Callers usually unpack:
    #     mnem, addr = decode(word)
    return mnemonic, address


def encode(mnemonic: str, address: int = 0) -> int:
    """Build a 16-bit word from a mnemonic and an optional address."""
    # `address: int = 0` is a default parameter value. Java equivalent:
    # method overloading or `int address` with a sibling encode(mnemonic) overload.
    # `not in` is the negation of Python's `in` operator (Map.containsKey).
    if mnemonic not in OPCODES:
        # `raise` is Python's `throw`. ValueError is roughly IllegalArgumentException.
        raise ValueError(f"Unknown mnemonic: {mnemonic}")
    # Pack opcode into high 4 bits, address into low 12 bits.
    # Equivalent to Java: ((OPCODES.get(mnemonic) & 0xF) << 12) | (address & 0xFFF)
    return ((OPCODES[mnemonic] & 0xF) << 12) | (address & 0xFFF)
