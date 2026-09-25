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
| `compiler/compiler.py` | Assembler: `.masm` source to a ROM image (`out.bin`) |
| `programs/` | Sample programs: `GCD`, `Fibonacci`, `Ball`, `interrupt_test` |
| `docs/assembler.md` | Assembly language reference (in Slovak) |

## How to run a program

1. Assemble: `python compiler/compiler.py`, then enter the path of a source file, for example
   `programs/GCD.masm`. This writes `out.bin` to the current directory (it is git-ignored).
   Requires Python 3.10 or newer.
2. Open `processor/processor.dig` in Digital.
3. Load `out.bin` into the `PROGRAM` ROM (edit the ROM and load the file). The ROM has *auto reload* enabled,
   but its stored path is an absolute path on the author's machine
   (`C:\Users\Matej\OneDrive\Počítač\out.bin`), so on any other setup you need to load the file yourself.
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
