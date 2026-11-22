# The assembler (`compiler/`)

The assembler turns a `.masm` text program into a ROM image (`out.bin`) that the processor's `PROGRAM` ROM loads.
It is a classic two-pass assembler written in Python 3.10+ with no dependencies. For the language itself
(registers, instructions, interrupt table) see `assembler.md`; this document describes how the tool works.

## What goes in and what comes out

```
programs/GCD.masm  ──►  compiler.py  ──►  processor/out.bin  ──►  ROM "PROGRAM" in processor.dig
 (text)                                     (4 bytes per word,
                                             big-endian)
```

Every instruction becomes one 32-bit word:

```
 31        24 23        16 15                0
┌────────────┬────────────┬──────────────────┐
│   opcode   │  registers │ argument/address │
│   8 bits   │ in(4)|out(4)│     16 bits      │
└────────────┴────────────┴──────────────────┘
```

The image always starts with a 16-word interrupt vector table (IVT, addresses `0x00`-`0x0F`). The program itself
starts at address `0x10`. Slot 0 defaults to `JMP 0x10`, every other slot defaults to `HLT`.

## How it runs

```
python compiler/compiler.py [source] [-o OUTPUT] [-q] [-w] [-r [JAR]]
python compiler/compiler.py -d [IMAGE]
```

`compiler.py` is only an entry point; it calls `masm.cli.main`. What `main` does for a normal build:

1. Parses the arguments. With no `source` it asks for a path (empty answer = `programs/Ball.masm`).
2. With `-r`, finds `Digital.jar` first (the path after `-r`, else the `DIGITAL_JAR` variable), so a missing configuration fails before any work is done.
3. Reads the source, assembles it, writes the image to `processor/out.bin` (or `-o`), prints the listing and
   a summary line.
4. With `-r`, opens the processor in Digital (only if a Digital window from this session isn't already open).
5. With `-w`, repeats steps 3-4 each time the source file's modification time changes, until Ctrl+C. A failed
   build only prints the error and keeps watching.

Exit codes: `0` success, `1` the source has an error, `2` anything else (unreadable or unwritable file,
bad arguments, missing Digital). Errors are written to stderr as
`file:LINE: message` followed by the offending source line.

`-d` does the reverse: it reads an image and prints address, word and disassembled instruction.

## How it works: the pipeline

```
 assembler.py                                                                  output.py
read_source ─► collect_targets ─► build_ivt ─► encode each line ─► Program ─► write_image
               (pass 1)           (pass 1b)     (pass 2, length check)       └► format_listing
```

1. **Reading** (`assembler.py`): the file is split into `SourceLine(number, text, code)`. `text` is the original
   line (kept for error messages and the listing); `code` is the line with the `;` comment removed, trimmed and
   upper-cased, so the language is case-insensitive.
2. **Pass 1: labels** (`assembler.collect_targets`): walks the lines with an address counter starting at `0x10`.
   A `NAME:` records the current address; every line that contains an instruction advances the counter. A label
   may stand alone or share a line with an instruction. Label names may not be duplicates, registers,
   instruction names, or look like a one- or two-digit hex number.
3. **IVT** (`assembler.build_ivt`): starts from the defaults and replaces slots from lines of the form
   `|N| INSTRUCTION`. Labels are already known, so `|1| JMP HANDLER` works for handlers defined later.
4. **Pass 2: encoding** (`assembler.assemble`): each remaining line is split into tokens and given to
   `encoder.encode_instruction`, and the word is appended with its address and source line.
5. **Check**: a program with more than 65 535 words is rejected.
6. The result is a `Program`: the words (each remembering its source line) and the label table.

### Encoding one instruction

The instruction set is a table, `compiler/masm/instructions.csv`, with one row per mnemonic. `isa.py` reads it
at start-up (`load_instructions`) into a dictionary of `InstructionSpec(opcode, reg, arg)`, in file order.
A malformed row stops the assembler with `instructions.csv:LINE: reason`.

| Column | Content |
| :--- | :--- |
| `mnemonic` | the name used in source files, case-insensitive |
| `opcode` | 8-bit opcode in hex, e.g. `2B` |
| `reg_mode`, `reg_value` | how the register byte is filled (modes below); the value is hex |
| `arg_mode`, `arg_value` | how the 16-bit argument is filled; the value is hex |
| `note` | free text, ignored by the assembler |

`reg_mode` and `arg_mode` are one of:

| Mode | Value | Meaning | Example |
| :--- | :--- | :--- | :--- |
| `required` | none | taken from the source | `ADD`, `LDA` |
| `none` | none | must not be given; the field is 0 | `IN`, `MV` (argument) |
| `fixed` | the constant | constant; the source must not give it | `HLT`, `JMP` (register byte `FF`, the PC) |
| `default` | the default | taken from the source, or the default if missing | `RET` (argument defaults to 0) |
| `set_low`, `set_high` | register name or hex | taken from the source, then the low or high nibble is overwritten | `CMPA` (a `SUBA` whose output register nibble is forced to the `FF` register) |

Many mnemonics share an opcode, and the `note` column marks them (`same opcode as LDA` for `JMP`): `JMP` is `LDA`
into `PC`, `CMP` is `SUB` into `ZERO`. The file is plain comma-separated UTF-8. A spreadsheet in a locale that expects `;` as the separator
may show it in a single column; import it as CSV with the comma delimiter to edit it there.

`encode_instruction` then:

1. looks the mnemonic up (unknown means an error);
2. fills the register field: one register (`R2`) becomes both nibbles, `R1,R0` is input and output;
3. fills the argument field from one token, which may be a label, a register name, a number, or a comma list
   (`R0,R1` is two bytes, four values are four nibbles);
4. returns `opcode << 24 | registers << 16 | argument`.

Worked examples:

| Source | Word |
| :--- | :--- |
| `HLT` | `0F0A000A` |
| `JMP 10` | `20FF0010` (opcode `20`, registers `FF`, address `0010`) |
| `ADD R2 R0,R1` | `0C220001` (destination `R2`, operands `R0` and `R1` packed as `00`,`01`) |
| `RET` | `2CAA0000` (default argument) |

Numbers are hex unless prefixed: `0x1F`, `#31` decimal, `%11111` binary (`parse_number` in `isa.py`).

## Structure

```
compiler/
├── compiler.py          entry point, calls masm.cli.main
└── masm/
    ├── instructions.csv the instruction set: one row per mnemonic (opcode and operand rules)
    ├── isa.py           registers, field layout constants, number parsing, the CSV loader
    ├── assembler.py     source lines, error types, instruction encoding, the two passes, the Program result
    ├── output.py        ROM image reading/writing (out.bin) and the printed listing
    ├── disassembler.py  words back to mnemonics
    ├── environment.py   project paths, finding and starting Digital, watching a file, relative path display
    └── cli.py           argument parsing, exit codes, the build/watch/run/disassemble flows
```

Dependencies point one way, from the front end towards the instruction set:

```
cli ─► assembler ─► isa
 ├────► output ───► assembler
 ├────► disassembler ─► isa
 └────► environment
```

`assembler.py`, `disassembler.py` and the listing in `output.py` work on plain values and never touch the disk.
File, process and console access sits at the edge, in `cli.py`, `environment.py` and the image functions of
`output.py`.

## Errors

Every problem found in a source is an `AssemblyError` (subclasses: instruction, register, target/label,
argument, interrupt, program too long). The encoder raises them without knowing the line; `assemble` attaches
the `SourceLine` with `error.at(line)`, and `describe()` turns the result into the `file:LINE: message` text.

## Changing or extending it

- **New instruction or alias:** add a row to `instructions.csv`. The disassembler and the encoder both read that
  table, so nothing else changes.
- **New number syntax:** `parse_number` in `isa.py` only.
- **Different output format:** add a function next to `encode_image` in `output.py` and call it from `cli.py`.
