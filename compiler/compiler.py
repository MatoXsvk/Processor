import sys

try:
    from masm.cli import main
except ValueError as error:  # raised while masm.isa reads instructions.csv
    sys.exit(f"Cannot load the instruction set: {error}")

if __name__ == "__main__":
    sys.exit(main())
