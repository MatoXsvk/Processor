import sys
from typing import Callable

ARG_OPTION = tuple[int, int | Callable[[int], int] | None, int | None]
REQUIRED = 0
FIXED = 1
DEFAULT = 2
TRANSFORM = 3

REQ = (REQUIRED, None, None)
FIX = lambda val=0x0, left=None: (FIXED, val, left)
DEF = lambda val=0x0, left=None: (DEFAULT, val, left)
TRN = lambda func, left=None: (TRANSFORM, func, left)

NOARG = (FIXED, 0x0, 0)

SETH = lambda val, length=4: lambda x: set_high(x, val, length)
SETL = lambda val, length=4: lambda x: set_low(x, val, length)

MAX_PRG_LEN = 0xFFFF
IVT_LEN = 0x10

REGS = {
    "R0": 0x0, "R1": 0x1, "R2": 0x2, "R3": 0x3,
    "R4": 0x4, "R5": 0x5, "R6": 0x6, "R7": 0x7,
    "IN": 0x08, "OUT": 0x09, "ZERO": 0xA, "FF": 0xB, "ONES": 0xB,
    "ARG": 0xC, "INTR": 0xC, "SP": 0xD, "FG": 0xE, "PC": 0xF,
    "P": 0xF
}

# Formát: (OP, REG, ARG)
INS: dict[str, tuple[int, ARG_OPTION, ARG_OPTION]] = {
    "NOP": (0x00, FIX(0x00), NOARG),
    "IN": (0x01, REQ, NOARG),
    "NOT": (0x02, REQ, NOARG),
    "RST": (0x03, REQ, NOARG),
    "MV": (0x04, REQ, NOARG),
    "INC": (0x06, REQ, NOARG),
    "DEC": (0x07, REQ, NOARG),
    "OR": (0x08, REQ, REQ),
    "AND": (0x09, REQ, REQ),
    "XOR": (0x0A, REQ, REQ),
    "NEG": (0x0B, REQ, NOARG),
    "ADD": (0x0C, REQ, REQ),
    "ADC": (0x0D, REQ, REQ),
    "SUB": (0x0E, REQ, REQ),
    "ULMULT": (0x10, REQ, REQ),
    "UHMULT": (0x11, REQ, REQ),
    "SLMULT": (0x12, REQ, REQ),
    "SHMULT": (0x13, REQ, REQ),
    "UDIV": (0x14, REQ, REQ),
    "UMOD": (0x15, REQ, REQ),
    "SDIV": (0x16, REQ, REQ),
    "SMOD": (0x17, REQ, REQ),
    "DIV": (0x14, REQ, REQ),
    "MOD": (0x15, REQ, REQ),
    "BSHL": (0x18, REQ, DEF(1)),
    "BSHR": (0x19, REQ, DEF(1)),
    "ASHL": (0x1A, REQ, DEF(1)),
    "ASHR": (0x1B, REQ, DEF(1)),
    "ROLL": (0x1C, REQ, DEF(1)),
    "ROLR": (0x1D, REQ, DEF(1)),
    "LDA": (0x20, REQ, REQ),
    "ADDA": (0x21, REQ, REQ),
    "SUBA": (0x22, REQ, REQ),
    "ST": (0x24, REQ, DEF()),
    "LD": (0x25, REQ, DEF()),
    "PUSH": (0x28, REQ, NOARG),
    "POP": (0x29, REQ, DEF()),
    "PEEK": (0x2A, REQ, DEF()),
    "IPEEK": (0x2F, REQ, DEF()),
    "ZLDA": (0x30, DEF(0xAF), REQ),
    "ZMV": (0x31, REQ, NOARG),
    "NZLDA": (0x34, DEF(0xAF), REQ),
    "NZMV": (0x35, REQ, NOARG),
    "CLDA": (0x38, DEF(0xAF), REQ),
    "CMV": (0x39, REQ, NOARG),
    "NCLDA": (0x3C, DEF(0xAF), REQ),
    "NCMV": (0x3D, REQ, NOARG),

    # --- Špeciálne inštrukcie a Aliasy (predvyplnené časti) ---
    "HLT": (0x0F, FIX(0x0A), FIX(0x0A)),
    "JMP": (0x20, FIX(0xFF), REQ),  # LDA PC,PC + target (PC=0xF, čiže REG=0xFF)
    "JZ": (0x30, FIX(0xFF), REQ),
    "JNZ": (0x34, FIX(0xFF), REQ),
    "JC": (0x38, FIX(0xFF), REQ),
    "JNC": (0x3C, FIX(0xFF), REQ),

    "CMP": (0x0E, FIX(0xAA), REQ),  # SUB ZERO,ZERO + arg (0xA je ZERO reg)
    "CALL": (0x2B, FIX(0xAA), REQ),
    "RET": (0x2C, FIX(0xAA), DEF()),

    "PUSHA": (0x28, REQ, DEF()),
    "PUSHI": (0x28, REGS["ZERO"], REQ),

    "ICALL": (0x2D, FIX(0xCC), REQ),
    "INTR": (0x2D, FIX(0x0F), REQ),
    "IRET": (0x2E, FIX(0xFF), DEF()),
    "IRET+": (0x2F, FIX(0xFF), DEF()),

    "CMPA": (0x22, TRN(SETL("FF")), REQ),
    "SET": (0x04, TRN(SETH("FF")), NOARG),
    "CLR": (0x03, REQ, NOARG),
    "B<<": (0x18, REQ, DEF(1)),
    "B>>": (0x19, REQ, DEF(1)),
    "L<<": (0x18, REQ, DEF(1)),
    "L>>": (0x19, REQ, DEF(1)),
    "A<<": (0x1A, REQ, DEF(1)),
    "A>>": (0x1B, REQ, DEF(1)),
    "R<<": (0x1C, REQ, DEF(1)),
    "R>>": (0x1D, REQ, DEF(1)),
}


class MyException(Exception):
    pass


class InstructionException(MyException):
    pass


class RegisterException(MyException):
    pass


class TargetException(MyException):
    pass


class ArgumentException(MyException):
    pass


class EmptyArgument(MyException):
    pass


class InteruptException(MyException):
    pass


def set_high(x: int, val: str, length: int = 4) -> int:
    val = get_reg_or_val(val)
    return (val << length) | (x & ((1 << length) - 1))


def set_low(x: int, val: str, length: int = 4) -> int:
    val = get_reg_or_val(val)
    return (x & ~((1 << length) - 1)) | val


def hex_to_num(val: str) -> int | None:
    try:
        return int(val, 16)
    except ValueError:
        return None


def get_reg_or_val(val: str) -> int | None:
    if (out := REGS.get(val)) is not None:
        return out
    return hex_to_num(val)


def get_arg_or_val(arg: str, val_len: int | None = None) -> int | None:
    if arg in REGS:
        return REGS[arg]
    val = hex_to_num(arg)
    if val_len is None:
        return val
    elif len(arg) <= val_len:
        return val

    return None


def get_targets(f) -> dict[str, int]:
    targets: dict[str, int] = {}
    current_address = IVT_LEN

    for line_num, line in enumerate(f):
        line = line.upper().split(';')[0].strip()
        if not line or line.startswith('|'):
            continue

        # Spracovanie návestia
        if ":" in line:
            target: str = line.split(":")[0]
            if target in targets:
                raise TargetException(f"line {line_num}: {line}\nDuplicate target declaration of {target}")
            if target in REGS:
                raise TargetException(
                    f"line {line_num}: {line}\nTarget name already used as register: \"{target}\"")
            if target in INS:
                raise TargetException(f"line {line_num}: {line}\nTarget name already used as instruction: \"{target}\"")
            if len(target) <= 2:
                try:
                    int(target, 16)
                    raise TargetException(f"line {line_num}: {line}\nUnsupported target \"{target}\"")
                except ValueError:
                    pass
            targets[target] = current_address
            # Skontrolujeme, či je na tom istom riadku za dvojbodkou ešte inštrukcia
            instr_part = line.split(":")[1].strip()
            if not instr_part:
                continue  # Bol to riadok len s návestím, neposúvame adresu

            # Ak sme sa dostali sem, riadok obsahuje inštrukciu (samostatne alebo za návestím)
        current_address += 1

    f.seek(0)
    return targets


def get_opcode(parts: list[str]) -> int:
    instr = parts[0]

    try:
        opcode, _, _ = INS[instr]
    except KeyError:
        raise InstructionException(f"Unknown instruction \"{instr}\"")

    parts.pop(0)
    return opcode


def get_reg(parts: list[str]) -> int:
    if not parts:
        raise RegisterException(f"Missing register!")

    part = parts[0]
    regs = part.split(",")

    if len(regs) == 0 or len(regs) > 2:
        raise RegisterException(f"Invalid number of registers! {part}")

    try:
        if len(regs) == 1:
            reg_val = REGS[regs[0].strip()]
            res = (reg_val << 4) | reg_val  # IN aj OUT je ten istý register
        else:
            reg_in = 0 if regs[0] == "00" else REGS[regs[0].strip()]
            reg_out = 0 if regs[1] == "00" else REGS[regs[1].strip()]
            res = (reg_in << 4) | reg_out
    except KeyError:
        raise RegisterException(f"Unknown register in block \"{part}\"")

    parts.pop(0)
    return res


def get_arg(parts: list[str], targets: dict[str, int]) -> int:
    if len(parts) == 0:
        raise EmptyArgument(f"Empty argument \"{parts}\"")
    if len(parts) != 1:
        raise ArgumentException(f"Unknown arguments: \"{parts}\"")

    arg = 0
    arg_parts: list[str] = parts[0].split(",")

    if len(arg_parts) == 1:
        part = arg_parts[0]

        if part in targets:
            arg = targets[part]
        elif (arg_val := get_arg_or_val(part, 16)) is not None:
            arg = arg_val
        else:
            raise ArgumentException(f"Invalid argument: \"{part}\"")

    elif len(arg_parts) == 2:
        v0 = get_arg_or_val(arg_parts[0], 8)
        v1 = get_arg_or_val(arg_parts[1], 8)
        if v0 is None or v1 is None:
            raise ArgumentException(f"Invalid argument: \"{arg_parts}\"")
        arg = (v0 << 8) + v1

    elif len(arg_parts) == 4:
        arg = 0
        for part in arg_parts:
            if (val := get_arg_or_val(part, 4)) is None:
                raise ArgumentException(f"Invalid argument: \"{part}\"")
            arg = (arg << 4) + val
    parts.pop(0)
    return arg & MAX_PRG_LEN


def check_mode(mask: ARG_OPTION, func: Callable[[], int], rest_len: int) -> int:
    try:
        mode, val, expected_left = mask
    except TypeError:
        print("Probably wrongly set mode for instruction!")
        raise

    if mode == FIXED:
        if expected_left is not None and rest_len != expected_left:
            raise ArgumentException(f"Invalid argument number: \"{rest_len}\"")
        return val
    if mode == REQUIRED:
        return func()
    if mode == TRANSFORM:
        return val(func())
    try:
        return func()
    except EmptyArgument:
        return val


def get_instruction(parts: list[str], targets: dict[str, int]) -> int:
    if len(parts) > 4:
        raise InstructionException(f"Line too long!")

    instr = parts[0]
    rest = parts.copy()
    rest.pop(0)

    spec = INS.get(instr)
    if not spec:
        raise InstructionException(f"Unknown instruction \"{instr}\"")

    opcode, reg_mode, arg_mode = spec

    reg = check_mode(reg_mode, lambda: get_reg(rest), len(rest))
    arg = check_mode(arg_mode, lambda: get_arg(rest, targets), len(rest))

    # Formát: 20-bit (8 OP | 8 REG | 16 ARG)
    return (opcode << 24) | (reg << 16) | arg


def get_ivt(f, targets: dict[str, int]) -> list[int]:
    # 1. Inicializácia poľa s HLT inštrukciami
    hlt_instr = get_instruction(["HLT"], targets)
    ivt = [hlt_instr for _ in range(IVT_LEN)]

    # 2. Predvolený skok na začiatok programu (adresa IVT_LEN)
    ivt[0] = get_instruction(["JMP", hex(IVT_LEN)], targets)

    f.seek(0)
    for line_num, line in enumerate(f):
        line = line.upper().split(';')[0].strip()
        if not line.startswith("|"):
            continue

        try:
            # Rozdelenie: |1| JMP HANDLER -> ['', '1', ' JMP HANDLER']
            parts_pipe = line.split("|")
            if len(parts_pipe) < 3:
                raise ValueError(f"line {line_num + 1}: \"{line}\"\nMissing second pipe symbol!")

            intr_num_str = parts_pipe[1].strip()
            instr_str = parts_pipe[2].strip()

            intr_num = int(intr_num_str, 16)
        except ValueError:
            # Tu používame intr_num_str, lebo intr_num ešte nemusí existovať
            raise InteruptException(f"line {line_num + 1}: \"{line}\"\nInvalid interrupt number/syntax!")

        if intr_num >= IVT_LEN:
            raise InteruptException(
                f"line {line_num + 1}: \"{line}\"\nInterrupt index {hex(intr_num)} out of range (max {IVT_LEN - 1})")

            # 3. Preklad inštrukcie pre daný slot
        if not instr_str:
            raise InteruptException(f"line {line_num + 1}: \"{line}\"\nMissing instruction!")

        try:
            parts = instr_str.split()
            ivt[intr_num] = get_instruction(parts, targets)
        except MyException as e:
            # Tu už vieme, že intr_num existuje
            raise InteruptException(f"line {line_num + 1} (IVT {hex(intr_num)}): {e}")

    f.seek(0)
    return ivt


def compile_asm(input_file: str) -> list[int]:
    instructions: list[int]

    with open(input_file, 'r', encoding='utf-8') as f:
        targets: dict[str, int] = get_targets(f)
        instructions = get_ivt(f, targets)

        for line_num, line in enumerate(f):
            # Odstránenie komentárov a bielych znakov
            line = line.upper().split(';')[0].strip()
            if not line:
                continue

            if ":" in line or "|" in line:
                continue

            parts = line.split()

            try:
                instruction = get_instruction(parts, targets)
            except MyException as e:
                raise MyException(f"line {line_num + 1}: {line},\n{e}") from e

            instructions.append(instruction)

    return instructions


def save_bin(instructions: list[int], output_filename: str = "out.bin") -> str:
    output_bytes = bytearray()

    for inst in instructions:
        # Každú 20-bitovú inštrukciu uložíme do 4 bajtov (32 bitov)
        # Digital si z toho zoberie spodných (alebo horných) 20 podľa nastavenia
        # 'big' endian zabezpečí, že 0x20101 bude v súbore ako [02][01][01]
        b = (inst & 0xFFFFFFFF).to_bytes(4, byteorder='big')
        output_bytes.extend(b)

    with open(output_filename, "wb") as f:
        f.write(output_bytes)

    return output_filename


if __name__ == "__main__":
    # if len(sys.argv) < 2:
    #     print("Použitie: python compiler_old.py program.asm")
    #     exit(1)
    #
    # try:
    #     ins = compile_asm(sys.argv[1])
    #     print(f"Výsledok: {ins}")
    #     print(f"Length: {len(ins)} (instructions)")
    #     if len(ins) > MAX_PRG_LEN:
    #         raise MyException(f"Program is too long!\nMax {MAX_PRG_LEN} instructions!")
    #
    #     res = save_bin(ins, sys.argv[2]) if len(sys.argv) == 3 else save_bin(ins)
    #     print(f"Output saved to \"{res}\"")
    # except MyException as e:
    #     print(e)

    try:
        file = input("Please enter the file path: ")
        ins = compile_asm("Ball.masm" if file == "" else file)
        print(f"Result: {ins}")

        res = save_bin(ins)
        print(f"Output saved to \"{res}\"")
    except MyException as e:
        print(e)
