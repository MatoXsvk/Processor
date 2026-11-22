from __future__ import annotations

from pathlib import Path
from typing import Iterable

from masm.assembler import AssembledWord, Program


WORD_BYTES = 4
WORD_MASK = (1 << (8 * WORD_BYTES)) - 1
BYTE_ORDER = "big"


def encode_image(words: Iterable[int]) -> bytes:
    return b"".join((word & WORD_MASK).to_bytes(WORD_BYTES, BYTE_ORDER) for word in words)


def decode_image(data: bytes) -> list[int]:
    if len(data) % WORD_BYTES:
        raise ValueError(f"Image size {len(data)} is not a multiple of {WORD_BYTES} bytes")
    return [
        int.from_bytes(data[offset:offset + WORD_BYTES], BYTE_ORDER)
        for offset in range(0, len(data), WORD_BYTES)
    ]


def write_image(path: str | Path, words: Iterable[int]) -> Path:
    target = Path(path)
    target.write_bytes(encode_image(words))
    return target


def read_image(path: str | Path) -> list[int]:
    return decode_image(Path(path).read_bytes())


ADDRESS_WIDTH = len("0001-000F")
HEADER = f"{'ADDRESS':<{ADDRESS_WIDTH}}  {'WORD':<8}  {'LINE':>4}  SOURCE"


def format_listing(program: Program) -> str:
    lines = [HEADER]
    lines.extend(_format_group(group) for group in _group_defaults(program.words))
    lines.extend(_format_labels(program.targets))
    return "\n".join(lines)


def _group_defaults(words: list[AssembledWord]) -> list[list[AssembledWord]]:
    groups: list[list[AssembledWord]] = []
    for entry in words:
        if groups and _continues(groups[-1][-1], entry):
            groups[-1].append(entry)
        else:
            groups.append([entry])
    return groups


def _continues(previous: AssembledWord, entry: AssembledWord) -> bool:
    return (
        previous.source is None
        and entry.source is None
        and previous.word == entry.word
        and previous.note == entry.note
    )


def _format_group(group: list[AssembledWord]) -> str:
    first, last = group[0], group[-1]
    address = f"{first.address:04X}"
    if last is not first:
        address += f"-{last.address:04X}"

    if first.source is None:
        line, text = "", f"({first.note})"
    else:
        line, text = str(first.source.number), first.source.text.strip()
    return f"{address:<{ADDRESS_WIDTH}}  {first.word:08X}  {line:>4}  {text}"


def _format_labels(targets: dict[str, int]) -> list[str]:
    if not targets:
        return []
    width = max(len(name) for name in targets)
    ordered = sorted(targets.items(), key=lambda item: (item[1], item[0]))
    return ["", "Labels:"] + [f"  {name:<{width}}  {address:04X}" for name, address in ordered]
