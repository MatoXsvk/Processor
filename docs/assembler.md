# Špecifikácia Asemblera a Architektúry (.masm / .asm / .txt)

Tento dokument slúži ako prehľad štruktúry, syntaxy a podporovaných inštrukcií pre programovanie v tomto asembleri.

---

## 1. Dátový a Inštrukčný Formát

- **Dĺžka inštrukcie:** 32-bitové slovo (20-bitovo aktívne zbalené do 4-bajtového záznamu v Big-Endian formáte).
- **Stavba inštrukcie (32 bitov):**
  - `[31:24]` – **OPCODE** (8 bitov)
  - `[23:16]` – **REGISTRE** (8 bitov: 4 bity `REG_IN` / 4 bity `REG_OUT`)
  - `[15:0]`  – **ARGUMENT / ADRESA** (16 bitov)
- **Maximálna dĺžka programu:** 65 535 (`0xFFFF`) inštrukcií.
- **Komentáre:** Všetko za znakom `;` je ignorované.

---

## 2. Registre (4-bitové adresovanie: 0x0 – 0xF)

| Meno          | Kód (Hex) | Popis                                    |
| :------------ | :-------- | :--------------------------------------- |
| `R0` – `R7`   | `0` – `7` | Všeobecné registre                       |
| `IN`          | `8`       | Vstupný register                         |
| `OUT`         | `9`       | Výstupný register                        |
| `ZERO`        | `A`       | Nulový register / Konštanta `0`          |
| `FF` / `ONES` | `B`       | Konštanta `0xFF`                         |
| `ARG` / `INTR`| `C`       | Argument prerušenia                      |
| `SP`          | `D`       | Ukazovateľ zásobníka (Stack Pointer)    |
| `FG`          | `E`       | Register príznakov (Flags)               |
| `PC` / `P`    | `F`       | Ukazovateľ inštrukcií (Program Counter)  |

---

## 3. Štruktúra Programu

Súbor sa skladá z dvoch hlavných častí: **Vektorovej tabuľky prerušení (IVT)** a **Samotného kódu**.

```assembly
; ==============================================================================
; 1. VEKTOROVÁ TABUĽKA PRERUŠENÍ (IVT)
; ==============================================================================
; Prvých 16 adries (0x00 až 0x0F) je vyhradených pre IVT.
; Riadky IVT začínajú znakom '|'.
; Syntaxia: |INDEX_HEX| INŠTRUKCIA

|0| JMP START      ; Slot 0x00 (Reset/Start). Ak nie je uvedený, automaticky skáče na 0x10.
|1| JMP HANDLER_1  ; Prerušenie 0x01 skočí na obsluhu
|E| RET            ; Prerušenie 0x0E hneď vykoná návrat

; Všetky nedefinované sloty IVT sú implicitne vyplnené inštrukciou HLT.

; ==============================================================================
; 2. PROGRAMOVÝ KÓD
; ==============================================================================
; Hlavný kód sa začína vykonávať od adresy 0x10.

START:             ; Návestie (Target)
    IN R1          ; Načítanie vstupu
    MOV R2,R1     ; Práca s registrami
    JMP LOOP       ; Skok na iné návestie

LOOP:
    INC R1
    CMP R1,R2
    JZ END
    JMP LOOP

END:
    HLT            ; Zastavenie procesora

; ==============================================================================
; 3. OBSLUHA PRERUŠENÍ (HANDLERY)
; ==============================================================================
HANDLER_1:
    ; ... obsluha prerušenia ...
    IRET           ; Návrat z prerušenia
```