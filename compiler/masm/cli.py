from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable, Sequence

from masm.assembler import AssemblyError, assemble, read_source
from masm.disassembler import disassemble
from masm.environment import (
    CIRCUIT,
    DEFAULT_OUTPUT,
    DEFAULT_PROGRAM,
    DigitalNotFoundError,
    DigitalSession,
    find_digital_jar,
    shown,
    watch,
)
from masm.isa import MAX_PROGRAM_LENGTH
from masm.output import WORD_BYTES, format_listing, read_image, write_image

EXIT_OK = 0
EXIT_ASSEMBLY_ERROR = 1
EXIT_USAGE_ERROR = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="compiler.py",
        description="Assembles a .masm program into a ROM image for the processor.",
        epilog="Numbers are hex by default; use 0x1F, #31 (decimal) or %11111 (binary) to be explicit.",
    )
    parser.add_argument("source", nargs="?", type=Path,
                        help="program to assemble; asked for interactively when omitted")
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT,
                        help=f"ROM image to write (default: {shown(DEFAULT_OUTPUT)})")
    parser.add_argument("-q", "--quiet", action="store_true",
                        help="print a one-line summary instead of the full listing")
    parser.add_argument("-w", "--watch", action="store_true",
                        help="assemble again every time the source file is saved")
    parser.add_argument("-r", "--run", nargs="?", const=True, default=None, type=Path, metavar="JAR",
                        help="open the processor in Digital after assembling; JAR is the path of Digital.jar "
                             "(default: the DIGITAL_JAR environment variable)")
    parser.add_argument("-d", "--disassemble", nargs="?", const=DEFAULT_OUTPUT, type=Path, metavar="IMAGE",
                        help=f"print the contents of a ROM image instead of assembling (default: {shown(DEFAULT_OUTPUT)})")
    return parser


def main(argv: Sequence[str] | None = None, ask: Callable[[str], str] = input) -> int:
    _tolerate_unprintable_text()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.disassemble is not None:
        if args.source or args.watch or args.run is not None:
            parser.error("--disassemble cannot be combined with a source file, --watch or --run")
        return _show_image(args.disassemble)

    jar, source = _split_run_argument(args)
    session = None
    if args.run is not None:
        try:
            session = DigitalSession(find_digital_jar(jar), CIRCUIT)
        except DigitalNotFoundError as error:
            return _fail(str(error))

    try:
        source = source or _ask_for_source(ask)
    except EOFError:
        return _fail("No source file given")

    if args.watch:
        return _watch_source(source, args, session)
    return _build_and_open(source, args, session)


def _split_run_argument(args: argparse.Namespace) -> tuple[Path | None, Path | None]:
    """Returns (jar, source). `-r prog.masm` is read as a program, not as a jar the user forgot to name."""
    jar = args.run if isinstance(args.run, Path) else None
    if jar is not None and args.source is None and jar.suffix.lower() == ".masm":
        return None, jar
    return jar, args.source


def _build_and_open(source: Path, args: argparse.Namespace, session: DigitalSession | None) -> int:
    exit_code = _build(source, args.output, args.quiet)
    if exit_code == EXIT_OK and session is not None:
        return _open_digital(session)
    return exit_code


def _watch_source(source: Path, args: argparse.Namespace, session: DigitalSession | None) -> int:
    def rebuild() -> None:
        if _build(source, args.output, args.quiet) == EXIT_OK and session is not None:
            _open_digital(session)

    rebuild()
    print(f"Watching {shown(source)} for changes. Press Ctrl+C to stop.")
    try:
        watch(source, rebuild)
    except KeyboardInterrupt:
        print()
    return EXIT_OK


def _build(source: Path, output: Path, quiet: bool) -> int:
    try:
        program = assemble(read_source(source))
    except AssemblyError as error:
        return _fail(error.describe(shown(source)), EXIT_ASSEMBLY_ERROR)
    except (OSError, UnicodeDecodeError) as error:
        return _fail(f"Cannot read {shown(source)}: {_reason(error)}")

    try:
        write_image(output, program.machine_code())
    except OSError as error:
        return _fail(f"Cannot write {shown(output)}: {_reason(error)}")

    if not quiet:
        print(format_listing(program))
        print()
    size = len(program)
    print(f"Assembled {shown(source)}: {size} of {MAX_PROGRAM_LENGTH} words "
          f"({size * WORD_BYTES} bytes) -> {shown(output)}")
    return EXIT_OK


def _open_digital(session: DigitalSession) -> int:
    try:
        if session.ensure_running():
            print("Opened the processor in Digital. Restart the simulation to load the new program.")
        else:
            print("Digital is already open. Restart the simulation to load the new program.")
    except DigitalNotFoundError as error:
        return _fail(str(error))
    return EXIT_OK


def _show_image(image: Path) -> int:
    try:
        words = read_image(image)
    except (OSError, ValueError) as error:
        return _fail(f"Cannot read {shown(image)}: {_reason(error)}")
    for entry in disassemble(words):
        print(entry.format())
    return EXIT_OK


def _ask_for_source(ask: Callable[[str], str]) -> Path:
    answer = ask(f"Please enter the file path (empty = {shown(DEFAULT_PROGRAM)}): ").strip().strip('"')
    return Path(answer) if answer else DEFAULT_PROGRAM


def _reason(error: Exception) -> str:
    return getattr(error, "strerror", None) or str(error)


def _fail(message: str, exit_code: int = EXIT_USAGE_ERROR) -> int:
    print(message, file=sys.stderr)
    return exit_code


def _tolerate_unprintable_text() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
