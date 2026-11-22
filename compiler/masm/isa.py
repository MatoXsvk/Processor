from __future__ import annotations

import csv
from enum import Enum
from pathlib import Path
from typing import Callable, NamedTuple

DECIMAL_PREFIX = "#"
BINARY_PREFIX = "%"
HEX_PREFIX = "0x"
BITS_PER_HEX_DIGIT = 4


def parse_number(text: str, max_hex_digits: int | None = None) -> int | None:
    """Parses a number written as bare hex (1F), 0x1F, decimal (#31) or binary (%11111).

    With max_hex_digits, a bare or 0x number may not be written with more characters than that,
    and a decimal or binary number may not exceed what that many hex digits can hold.
    """
    try:
        if text.startswith(DECIMAL_PREFIX):
            value = int(text[len(DECIMAL_PREFIX):], 10)
        elif text.startswith(BINARY_PREFIX):
            value = int(text[len(BINARY_PREFIX):], 2)
        else:
            return _parse_hex(text, max_hex_digits)
    except ValueError:
        return None
    if max_hex_digits is not None and value >= 1 << (BITS_PER_HEX_DIGIT * max_hex_digits):
        return None
    return value


def _parse_hex(text: str, max_hex_digits: int | None) -> int | None:
    value = int(text, 16)
    digits = text[len(HEX_PREFIX):] if text.lower().startswith(HEX_PREFIX) else text
    if max_hex_digits is not None and len(digits) > max_hex_digits:
        return None
    return value


MAX_PROGRAM_LENGTH = 0xFFFF
ARGUMENT_MASK = 0xFFFF
IVT_LEN = 0x10
MAX_INSTRUCTION_PARTS = 4

OPCODE_SHIFT = 24
REGISTERS_SHIFT = 16

REGISTERS: dict[str, int] = {
    "R0": 0x0, "R1": 0x1, "R2": 0x2, "R3": 0x3,
    "R4": 0x4, "R5": 0x5, "R6": 0x6, "R7": 0x7,
    "IN": 0x8, "OUT": 0x9, "ZERO": 0xA, "FF": 0xB, "ONES": 0xB,
    "ARG": 0xC, "INTR": 0xC, "SP": 0xD, "FG": 0xE, "PC": 0xF,
    "P": 0xF,
}


class Mode(Enum):
    REQUIRED = 0
    FIXED = 1
    DEFAULT = 2
    TRANSFORM = 3


class Operand(NamedTuple):
    mode: Mode
    value: int | Callable[[int], int] | None = None
    expected_left: int | None = None


class InstructionSpec(NamedTuple):
    opcode: int
    reg: Operand
    arg: Operand


def register_or_number(text: str) -> int | None:
    register = REGISTERS.get(text)
    return register if register is not None else parse_number(text)


def set_high(value: int, text: str, length: int = 4) -> int:
    return (register_or_number(text) << length) | (value & ((1 << length) - 1))


def set_low(value: int, text: str, length: int = 4) -> int:
    return (value & ~((1 << length) - 1)) | register_or_number(text)


REQUIRED_OPERAND = Operand(Mode.REQUIRED)
NO_OPERAND = Operand(Mode.FIXED, 0x0, 0)

INSTRUCTIONS_FILE = Path(__file__).with_name("instructions.csv")
INSTRUCTION_COLUMNS = ("mnemonic", "opcode", "reg_mode", "reg_value", "arg_mode", "arg_value")
MAX_OPCODE = 0xFF


def load_instructions(path: Path = INSTRUCTIONS_FILE) -> dict[str, InstructionSpec]:
    """Reads the instruction set from a CSV file, keeping the order of the rows."""
    instructions: dict[str, InstructionSpec] = {}
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        missing = [column for column in INSTRUCTION_COLUMNS if column not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path.name}: missing column(s) {', '.join(missing)}")
        for row in reader:
            try:
                mnemonic = row["mnemonic"].strip().upper()
                if mnemonic in instructions:
                    raise ValueError(f'duplicate instruction "{mnemonic}"')
                instructions[mnemonic] = InstructionSpec(
                    _opcode(row["opcode"]),
                    _operand(row["reg_mode"], row["reg_value"]),
                    _operand(row["arg_mode"], row["arg_value"]),
                )
            except ValueError as error:
                raise ValueError(f"{path.name}:{reader.line_num}: {error}") from None
    return instructions


def _opcode(text: str) -> int:
    opcode = _hex(text)
    if opcode > MAX_OPCODE:
        raise ValueError(f'opcode "{text}" does not fit in 8 bits')
    return opcode


def _operand(mode_name: str, value_text: str) -> Operand:
    mode_name, value_text = mode_name.strip().lower(), value_text.strip()
    if mode_name in ("required", "none"):
        if value_text:
            raise ValueError(f'mode "{mode_name}" takes no value')
        return REQUIRED_OPERAND if mode_name == "required" else NO_OPERAND
    builder = _VALUE_OPERANDS.get(mode_name)
    if builder is None:
        raise ValueError(f'unknown mode "{mode_name}"')
    if not value_text:
        raise ValueError(f'mode "{mode_name}" needs a value')
    return builder(value_text)


def _hex(text: str) -> int:
    try:
        return int(text.strip(), 16)
    except ValueError:
        raise ValueError(f'"{text}" is not a hex number') from None


def _register_operand(text: str) -> str:
    name = text.upper()
    if register_or_number(name) is None:
        raise ValueError(f'"{text}" is neither a register nor a number')
    return name


_VALUE_OPERANDS: dict[str, Callable[[str], Operand]] = {
    "fixed": lambda text: Operand(Mode.FIXED, _hex(text)),
    "default": lambda text: Operand(Mode.DEFAULT, _hex(text)),
    "set_low": lambda text: Operand(
        Mode.TRANSFORM, lambda value, name=_register_operand(text): set_low(value, name)),
    "set_high": lambda text: Operand(
        Mode.TRANSFORM, lambda value, name=_register_operand(text): set_high(value, name)),
}

INSTRUCTIONS: dict[str, InstructionSpec] = load_instructions()
