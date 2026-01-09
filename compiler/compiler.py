import sys

# Definícia registrov podľa image_696425.png
REGS = {
    "A": 0x0, "B": 0x1, "C": 0x2, "D": 0x3,
    "R0": 0x0, "R1": 0x1, "R2": 0x2, "R3": 0x3,
    "R4": 0x4, "R5": 0x5, "R6": 0x6, "R7": 0x7,
    "ZERO": 0xA, "FF": 0xB,
    "IARG": 0xC, "SP": 0xD, "F": 0xE, "PC": 0xF,
    "P": 0xF
}

# Definícia OpCodov podľa tvojho zadania
OPCODES = {
    "NOP": 0x00, "IN": 0x01, "NOT": 0x02, "RST": 0x03,
    "ARL": 0x04, "ARH": 0x05, "INC": 0x06, "DEC": 0x07,
    "MV": 0x04,
    "OR": 0x08, "AND": 0x09, "XOR": 0x0A, "NEG": 0x0B,
    "ADD": 0x0E, "ADC": 0x0D, "SUB": 0x0E,
    "ULMULT": 0x10, "UHMULT": 0x11, "SLMULT": 0x12, "SHMULT": 0x13,
    "UDIV": 0x14, "UMOD": 0x15, "SDIV": 0x16, "SMOD": 0x17,
    "DIV": 0x14, "MOD": 0x15,
    "BSHL": 0x18, "BSHR": 0x19, "LSHL": 0x1A, "RSHL": 0x1B,
    "ROLL": 0x1C, "ROLR": 0x1D,
    "LDA": 0x20, "ADDA": 0x21, "SUBA": 0x22,
    "ST": 0x24, "LD": 0x25,
    "PUSH": 0x28, "POP": 0x29, "PEEK": 0x2A, "PUSHS": 0x2B,
    "ZLD": 0x30, "ZMV": 0x31,
    "NZLD": 0x34, "NZMV": 0x35,
    "CLD": 0x38, "CMV": 0x39,
    "NCLD": 0x3C, "NCMV": 0x3D,
}

Mask = tuple[int | None, int | None, int | None]

SPECIAL_INS: dict[str, Mask] = {
    "HLT": (0x00, 0xF, 0x00),
    "JMP": (0x20, 0xF, None),
    "JZ": (0x30, 0xF, None),
    "JNZ": (0x34, 0xF, None),
    "JC": (0x38, 0xF, None),
    "JNC": (0x3C, 0xF, None),
    "CMP": (0x0F, 0xA, None),
    "RET": (0x29, 0xF, 0x00),
}


class MyException(Exception):
    pass


class UnknownInstruction(MyException):
    pass


class UnknownRegister(MyException):
    pass


class DuplicateTargetDeclaration(MyException):
    pass


class TargetException(MyException):
    pass


class ArgumentException(MyException):
    pass


def get_targets(f) -> dict[str, int]:
    targets: dict[str, int] = {}
    current_address = 0
    for line_num, line in enumerate(f):
        line = line.upper().split(';')[0].strip()
        if not line:
            continue

        # Spracovanie návestia
        if ":" in line:
            target: str = line.split(":")[0]
            if target in targets:
                raise DuplicateTargetDeclaration(f"line {line_num}: {line}\nDuplicate target declaration of {target}")
            if target in REGS:
                raise DuplicateTargetDeclaration(
                    f"line {line_num}: {line}\nDuplicate target declaration of {target} (REG)")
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

    # Získanie OpCodu (predvolená hodnota 0x00 ak sa nenájde)
    try:
        opcode = OPCODES[instr]
    except KeyError:
        raise UnknownInstruction(f"Unknown instruction \"{instr}\"")

    parts.pop(0)
    return opcode


def get_reg(parts: list[str]) -> int:
    # Získanie Registra (predvolená R0 ak chýba)
    reg_name = parts[0] if len(parts) > 0 else "R0"

    try:
        reg = REGS[reg_name]
    except KeyError:
        raise UnknownRegister(f"Unknown register \"{reg_name}\"")

    parts.pop(0)
    return reg


def get_arg(parts: list[str], targets: dict[str, int]) -> int:
    arg = 0
    used = 0
    if len(parts) == 2:
        reg1 = parts[0]
        reg2 = parts[1]

        if reg1 not in REGS or reg2 not in REGS:
            raise UnknownRegister(f"Unknown argument!")

        arg = (REGS[reg1] << 4) | REGS[reg2]
        used = 2

    elif len(parts) == 1:
        part = parts[0]
        if part in REGS:
            arg = REGS[part]
        elif part in targets:
            arg = targets[part]
        elif len(part) <= 2:
            arg = int(part, 16)
        else:
            raise ArgumentException(f"Unknown value!")

        used = 1

    for i in range(used):
        parts.pop(0)
    return arg


def get_instruction(parts: list[str], targets: dict[str, int]) -> int:
    if len(parts) > 4:
        raise UnknownInstruction(f"Line too long!")

    instr = parts[0]

    rest = parts.copy()

    # "Mask" for prefilled parts from special instructions / aliases
    opcode, reg, arg = SPECIAL_INS.get(instr, (None, None, None))
    if opcode is None:
        opcode = get_opcode(rest)
    else:
        rest.pop(0)
    if reg is None:
        reg = get_reg(rest)
    if arg is None:
        arg = get_arg(rest, targets)

    # Formát: 20-bit (8 OP | 4 REG | 8 ARG)
    return (opcode << 12) | (reg << 8) | arg


def compile_asm(input_file: str) -> list[int]:
    instructions: list[int] = []

    with open(input_file, 'r', encoding='utf-8') as f:
        targets: dict[str, int] = get_targets(f)

        for line_num, line in enumerate(f):
            # Odstránenie komentárov a bielych znakov
            line = line.upper().split(';')[0].strip()
            if not line:
                continue

            if ":" in line:
                continue

            parts = line.split()

            try:
                instruction = get_instruction(parts, targets)
            except MyException as e:
                raise MyException(f"line {line_num}: {line},\n{e}") from e

            instructions.append(instruction)

    return instructions


def save_bin(instructions: list[int], output_filename: str = "out.bin") -> str:
    output_bytes = bytearray()

    for inst in instructions:
        # Každú 20-bitovú inštrukciu uložíme do 3 bajtov (24 bitov)
        # Digital si z toho zoberie spodných (alebo horných) 20 podľa nastavenia
        # 'big' endian zabezpečí, že 0x20101 bude v súbore ako [02][01][01]
        b = (inst & 0xFFFFF).to_bytes(3, byteorder='big')
        output_bytes.extend(b)

    with open(output_filename, "wb") as f:
        f.write(output_bytes)

    return output_filename


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Použitie: python compiler_old.py program.asm")
        exit(1)

    try:
        ins = compile_asm(sys.argv[1])
        print(f"Výsledok: {ins}")

        res = save_bin(ins, sys.argv[2]) if len(sys.argv) == 3 else save_bin(ins)
        print(f"Output saved to \"{res}\"")
    except MyException as e:
        print(e)

    # try:
    #     ins = compile_asm("PRG_FIB.txt")
    #     print(f"Výsledok: {ins}")
    #
    #     res = save_bin(ins)
    #     print(f"Output saved to \"{res}\"")
    # except MyException as e:
    #     print(e)
