from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Mapping, Sequence

from masm.isa import (
    ARGUMENT_MASK,
    BITS_PER_HEX_DIGIT,
    INSTRUCTIONS,
    IVT_LEN,
    MAX_INSTRUCTION_PARTS,
    MAX_PROGRAM_LENGTH,
    OPCODE_SHIFT,
    REGISTERS,
    REGISTERS_SHIFT,
    Mode,
    Operand,
    parse_number,
)


COMMENT_MARK = ";"


@dataclass(frozen=True)
class SourceLine:
    number: int
    text: str
    code: str


def split_source(text: str) -> list[SourceLine]:
    return [
        SourceLine(number, raw, raw.upper().split(COMMENT_MARK)[0].strip())
        for number, raw in enumerate(text.splitlines(), start=1)
    ]


def read_source(path: str | Path) -> list[SourceLine]:
    return split_source(Path(path).read_text(encoding="utf-8-sig"))


class AssemblyError(Exception):
    """Base class of every problem found in an assembly source."""

    def __init__(self, message: str, line: SourceLine | None = None):
        super().__init__(message)
        self.message = message
        self.line = line

    def at(self, line: SourceLine) -> AssemblyError:
        if self.line is None:
            self.line = line
        return self

    def describe(self, source_name: str) -> str:
        if self.line is None:
            return f"{source_name}: {self.message}"
        return f"{source_name}:{self.line.number}: {self.message}\n    {self.line.text.strip()}"


class InstructionError(AssemblyError):
    pass


class RegisterError(AssemblyError):
    pass


class TargetError(AssemblyError):
    pass


class ArgumentError(AssemblyError):
    pass


class EmptyArgumentError(ArgumentError):
    """Raised when an optional argument is missing, which makes the default value apply."""


class InterruptError(AssemblyError):
    pass


class ProgramTooLongError(AssemblyError):
    pass


@dataclass(frozen=True)
class AssembledWord:
    address: int
    word: int
    source: SourceLine | None = None
    note: str = ""


@dataclass(frozen=True)
class Program:
    words: list[AssembledWord]
    targets: dict[str, int] = field(default_factory=dict)

    def machine_code(self) -> list[int]:
        return [entry.word for entry in self.words]

    def __len__(self) -> int:
        return len(self.words)


NIBBLE_SHIFT = BITS_PER_HEX_DIGIT
BYTE_SHIFT = 2 * BITS_PER_HEX_DIGIT
BYTE_HEX_DIGITS = 2
NIBBLE_HEX_DIGITS = 1
WORD_HEX_DIGITS = 4
ZERO_REGISTER_ALIAS = "00"


def encode_instruction(parts: list[str], targets: Mapping[str, int]) -> int:
    """Encodes one instruction given as upper-case tokens, e.g. ["ADD", "R2", "R0,R1"]."""
    if len(parts) > MAX_INSTRUCTION_PARTS:
        raise InstructionError("Line too long!")

    mnemonic, *operands = parts
    spec = INSTRUCTIONS.get(mnemonic)
    if spec is None:
        raise InstructionError(f'Unknown instruction "{mnemonic}"')

    reg = _resolve(spec.reg, lambda: _parse_registers(operands), len(operands))
    arg = _resolve(spec.arg, lambda: _parse_argument(operands, targets), len(operands))
    return (spec.opcode << OPCODE_SHIFT) | (reg << REGISTERS_SHIFT) | arg


def _resolve(operand: Operand, parse: Callable[[], int], operands_left: int) -> int:
    if operand.mode is Mode.FIXED:
        if operand.expected_left is not None and operands_left != operand.expected_left:
            raise ArgumentError(f"Wrong number of operands ({operands_left} left over)")
        return operand.value
    if operand.mode is Mode.REQUIRED:
        return parse()
    if operand.mode is Mode.TRANSFORM:
        return operand.value(parse())
    try:
        return parse()
    except EmptyArgumentError:
        return operand.value


def _parse_registers(operands: list[str]) -> int:
    if not operands:
        raise RegisterError("Missing register")

    block = operands[0]
    names = block.split(",")
    if len(names) > 2:
        raise RegisterError(f'Too many registers in "{block}"')

    try:
        if len(names) == 1:
            register = REGISTERS[names[0].strip()]
            encoded = (register << NIBBLE_SHIFT) | register
        else:
            register_in = _register_code(names[0])
            register_out = _register_code(names[1])
            encoded = (register_in << NIBBLE_SHIFT) | register_out
    except KeyError:
        raise RegisterError(f'Unknown register in "{block}"') from None

    operands.pop(0)
    return encoded


def _register_code(name: str) -> int:
    return 0 if name == ZERO_REGISTER_ALIAS else REGISTERS[name.strip()]


def _parse_argument(operands: list[str], targets: Mapping[str, int]) -> int:
    if not operands:
        raise EmptyArgumentError("Missing argument")
    if len(operands) != 1:
        raise ArgumentError(f"Unexpected extra operands: {' '.join(operands[1:])}")

    block = operands[0]
    parts = block.split(",")

    if len(parts) == 1:
        argument = _single_value(parts[0], targets)
    elif len(parts) == 2:
        argument = _combine(parts, BYTE_HEX_DIGITS, block)
    elif len(parts) == 4:
        argument = _combine(parts, NIBBLE_HEX_DIGITS, block)
    else:
        raise ArgumentError(f'Expected 1, 2 or 4 comma-separated values, got "{block}"')

    operands.pop(0)
    return argument & ARGUMENT_MASK


def _single_value(text: str, targets: Mapping[str, int]) -> int:
    if text in targets:
        return targets[text]
    value = _register_or_value(text, WORD_HEX_DIGITS)
    if value is None:
        raise ArgumentError(f'Invalid argument "{text}"')
    return value


def _combine(parts: list[str], hex_digits_per_part: int, block: str) -> int:
    combined = 0
    for part in parts:
        value = _register_or_value(part, hex_digits_per_part)
        if value is None:
            raise ArgumentError(f'Invalid argument "{block}"')
        combined = (combined << (hex_digits_per_part * BITS_PER_HEX_DIGIT)) + value
    return combined


def _register_or_value(text: str, max_hex_digits: int) -> int | None:
    if text in REGISTERS:
        return REGISTERS[text]
    return parse_number(text, max_hex_digits)


LABEL_SEPARATOR = ":"
IVT_MARK = "|"
MAX_HEX_LABEL_LENGTH = 2
RESET_NOTE = "default reset vector"
UNUSED_NOTE = "unused interrupt vector"


def assemble(lines: Sequence[SourceLine]) -> Program:
    targets = collect_targets(lines)
    words = build_ivt(lines, targets)

    for line in lines:
        instruction = _instruction_part(line.code)
        if not instruction:
            continue
        try:
            word = encode_instruction(instruction.split(), targets)
        except AssemblyError as error:
            raise error.at(line)
        words.append(AssembledWord(len(words), word, line))

    if len(words) > MAX_PROGRAM_LENGTH:
        raise ProgramTooLongError(
            f"Program has {len(words)} words, the maximum is {MAX_PROGRAM_LENGTH}")
    return Program(words, targets)


def assemble_text(text: str) -> Program:
    return assemble(split_source(text))


def collect_targets(lines: Sequence[SourceLine]) -> dict[str, int]:
    targets: dict[str, int] = {}
    address = IVT_LEN

    for line in lines:
        if not line.code or line.code.startswith(IVT_MARK):
            continue
        name, has_label, _ = line.code.partition(LABEL_SEPARATOR)
        if has_label:
            _check_target_name(name.strip(), targets, line)
            targets[name.strip()] = address
        if _instruction_part(line.code):
            address += 1
    return targets


def build_ivt(lines: Sequence[SourceLine], targets: Mapping[str, int]) -> list[AssembledWord]:
    halt = encode_instruction(["HLT"], targets)
    reset = encode_instruction(["JMP", f"{IVT_LEN:X}"], targets)
    ivt = [AssembledWord(slot, halt, note=UNUSED_NOTE) for slot in range(IVT_LEN)]
    ivt[0] = AssembledWord(0, reset, note=RESET_NOTE)

    for line in lines:
        if line.code.startswith(IVT_MARK):
            slot, word = _parse_ivt_line(line, targets)
            ivt[slot] = AssembledWord(slot, word, line)
    return ivt


def _parse_ivt_line(line: SourceLine, targets: Mapping[str, int]) -> tuple[int, int]:
    fields = line.code.split(IVT_MARK)
    if len(fields) < 3:
        raise InterruptError("Missing the second '|' of the interrupt vector", line)

    try:
        slot = int(fields[1].strip(), 16)
    except ValueError:
        raise InterruptError(f'Invalid interrupt number "{fields[1].strip()}"', line) from None
    if slot >= IVT_LEN:
        raise InterruptError(
            f"Interrupt number {slot:X} is out of range (0 to {IVT_LEN - 1:X})", line)

    instruction = fields[2].strip()
    if not instruction:
        raise InterruptError("Missing instruction after the interrupt number", line)

    try:
        return slot, encode_instruction(instruction.split(), targets)
    except AssemblyError as error:
        raise InterruptError(f"Interrupt {slot:X}: {error.message}", line) from None


def _instruction_part(code: str) -> str:
    if code.startswith(IVT_MARK):
        return ""
    return code.partition(LABEL_SEPARATOR)[2].strip() if LABEL_SEPARATOR in code else code


def _check_target_name(name: str, targets: Mapping[str, int], line: SourceLine) -> None:
    if not name:
        raise TargetError("Empty label name", line)
    if name in targets:
        raise TargetError(f'Duplicate label "{name}"', line)
    if name in REGISTERS:
        raise TargetError(f'Label "{name}" is already a register name', line)
    if name in INSTRUCTIONS:
        raise TargetError(f'Label "{name}" is already an instruction name', line)
    if len(name) <= MAX_HEX_LABEL_LENGTH and _is_hex(name):
        raise TargetError(f'Label "{name}" would be read as a number', line)


def _is_hex(text: str) -> bool:
    try:
        int(text, 16)
    except ValueError:
        return False
    return True
