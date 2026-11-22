from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from masm.isa import (
    ARGUMENT_MASK,
    BITS_PER_HEX_DIGIT,
    INSTRUCTIONS,
    IVT_LEN,
    OPCODE_SHIFT,
    REGISTERS,
    REGISTERS_SHIFT,
    InstructionSpec,
    Mode,
    Operand,
)

NIBBLE_MASK = (1 << BITS_PER_HEX_DIGIT) - 1
BYTE_MASK = 0xFF
UNKNOWN = "???"

REGISTER_NAMES: dict[int, str] = {}
for _name, _code in REGISTERS.items():
    REGISTER_NAMES.setdefault(_code, _name)


@dataclass(frozen=True)
class DisassembledWord:
    address: int
    word: int
    text: str

    def format(self) -> str:
        note = f"  ; interrupt vector {self.address:X}" if self.address < IVT_LEN else ""
        return f"{self.address:04X}  {self.word:08X}  {self.text}{note}"


def disassemble(words: Sequence[int]) -> list[DisassembledWord]:
    return [DisassembledWord(address, word, disassemble_word(word)) for address, word in enumerate(words)]


def disassemble_word(word: int) -> str:
    opcode = (word >> OPCODE_SHIFT) & BYTE_MASK
    reg = (word >> REGISTERS_SHIFT) & BYTE_MASK
    arg = word & ARGUMENT_MASK

    candidates = [
        (mnemonic, spec) for mnemonic, spec in INSTRUCTIONS.items()
        if spec.opcode == opcode and _fixed_fields_match(spec, reg, arg)
    ]
    if not candidates:
        return UNKNOWN

    mnemonic, spec = max(candidates, key=lambda candidate: _fixed_count(candidate[1]))
    operands = []
    if spec.reg.mode is not Mode.FIXED:
        operands.append(_format_registers(reg))
    if spec.arg.mode is not Mode.FIXED:
        operands.append(f"{arg:04X}")
    return " ".join([mnemonic, *operands])


def _fixed_fields_match(spec: InstructionSpec, reg: int, arg: int) -> bool:
    return _field_matches(spec.reg, reg) and _field_matches(spec.arg, arg)


def _field_matches(operand: Operand, value: int) -> bool:
    return operand.mode is not Mode.FIXED or operand.value == value


def _fixed_count(spec: InstructionSpec) -> int:
    return sum(operand.mode is Mode.FIXED for operand in (spec.reg, spec.arg))


def _format_registers(reg: int) -> str:
    register_in = REGISTER_NAMES[(reg >> BITS_PER_HEX_DIGIT) & NIBBLE_MASK]
    register_out = REGISTER_NAMES[reg & NIBBLE_MASK]
    return register_in if register_in == register_out else f"{register_in},{register_out}"
