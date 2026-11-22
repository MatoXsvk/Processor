# Simple processor in Digital

A hand-built CPU for the [Digital](https://github.com/hneemann/Digital) logic simulator, together with an
assembler (written in Python) and a few sample programs.

> **Status:** interrupts are implemented in the circuit and the assembler, but **do not work yet**.
> Programs that rely on them (`programs/Ball.masm` bounce control, `programs/interrupt_test.masm`) will not
> behave as intended.

## Repository layout

| Path | Content |
| :--- | :--- |
| `processor/processor.dig` | Latest processor (v4), open it in Digital |
| `compiler/compiler.py` | Assembler entry point: `.masm` source to a ROM image (`out.bin`) |
| `compiler/masm/instructions.csv` | The instruction set as a table: opcode and operand rules of every mnemonic |
| `compiler/masm/` | The assembler's modules (instruction loader, assembler, output, disassembler, environment, CLI) |
| `programs/` | Sample programs: `GCD`, `Fibonacci`, `Ball`, `interrupt_test` |
| `docs/assembler.md` | Assembly language reference (in Slovak) |
| `docs/compiler.md` | How the assembler works, how it runs and how it is structured |

## How to run a program

1. Assemble (Python 3.10 or newer, no other dependencies):

   ```
   python compiler/compiler.py programs/GCD.masm
   ```

   This prints a listing (address, machine word, source line, labels) and writes `processor/out.bin`, next to
   the circuit (git-ignored). Without a file argument it asks for one; an empty answer assembles
   `programs/Ball.masm`. Errors name the file, line and source text, go to stderr and make the exit code non-zero.

   | Option | Effect |
   | :--- | :--- |
   | `-o PATH` | Write the ROM image somewhere else |
   | `-q` | One summary line instead of the full listing |
   | `-w` | Assemble again every time the source file is saved |
   | `-r [JAR]` | Open the processor in Digital afterwards; `JAR` is the path of `Digital.jar` (see below) |
   | `-d [IMAGE]` | Print a ROM image as assembly (default `processor/out.bin`) instead of assembling |

   Numbers are hexadecimal by default (`LDA R0 10` loads `0x10`). Write `0x1F`, `#31` (decimal) or `%11111`
   (binary) to be explicit.
2. Open `processor/processor.dig` in Digital, or let the assembler do it: `-r` runs
   `java -jar <Digital.jar> processor/processor.dig`. It needs the path of `Digital.jar`, either right after the
   option (`-r C:\path\to\Digital.jar`) or in the `DIGITAL_JAR` environment variable. Because `-r` takes the next
   word as that path, put the program first (`GCD.masm -r jar`); a bare `-r prog.masm` is still read as a program.
   `-w -r` together reassemble on every save and open Digital once;
   restart the simulation to load the new program.
3. The `PROGRAM` ROM has *reload at model start* enabled and its file set to plain `out.bin`. Digital looks for
   that name in the circuit's folder, so the new program is picked up every time the simulation starts.
   A path such as `..\out.bin` is not found, which is why the output lives next to the `.dig` file.
4. Start the simulation. The clock `RLT` runs in real time at 200 Hz.

What the `PRG`, `RUN` and `DISPLAY` inputs and the `1 T` clock do exactly is not documented anywhere in the
project, so I am not describing them here.

## Architecture (v4)

- **Data and addresses:** 16 bits. Separate `RAM` and `STACK` memories, 16-bit address each.
- **Program memory:** `PROGRAM` ROM, 32-bit words, 16-bit address, big-endian.
- **Instruction word:** `[31:24]` opcode, `[23:16]` registers (4 bit input / 4 bit output), `[15:0]` argument or address.
- **Registers:** `R0`-`R7`, `IN`, `OUT`, `ZERO`, `FF`, `ARG`/`INTR`, `SP`, `FG` (flags), `PC`.
- **ALU:** add/subtract/negate, bitwise operations, signed and unsigned multiply, divide and modulo, six barrel
  shifters (`BSHL`, `BSHR`, `ASHL`, `ASHR`, `ROLL`, `ROLR`).
- **Control flow:** conditional execution on zero and carry flags (`JZ`, `JNZ`, `JC`, `JNC`, and conditional
  loads and moves), `CALL`/`RET`, stack operations (`PUSH`, `POP`, `PEEK`).
- **Output:** `OUT` register and an LED matrix display (used by `Ball.masm`).
- **Interrupts:** 16-slot interrupt vector table at addresses `0x00`-`0x0F`; the program body starts at `0x10`.
  Not working.

The full syntax, register codes and the instruction table are in `docs/assembler.md` and in the `INS` table in
`compiler/compiler.py`. Note that `docs/assembler.md` still describes instructions as "20-bit", while the
assembler and the ROM use 32-bit words.

## History of the design

The processor went through four generations. Each is a commit on `main` and is tagged:

| Tag | Processor |
| :--- | :--- |
| `v1-4bit` | Gate-level prototype, 4-bit RAM, registers A/B/C, no program ROM |
| `v2-8bit` | 8-bit data, 16-bit instructions, program ROM, stack, registers A-D |
| `v3-r0-r7` | 20-bit instructions, R0-R7, barrel shifters. Ships with the first Python assembler |
| `main` | v4: 16-bit data, 32-bit instructions, display, interrupt logic |

Older versions can be inspected with `git show v1-4bit:processor/processor.dig` or by checking out a tag.
The assembler in the `v3-r0-r7` tag matches the v3 processor; `compiler.py` on `main` only targets v4.
