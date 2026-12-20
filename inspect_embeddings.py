
import pickletools
from pathlib import Path
from collections import Counter

path = Path("data/mkg_gc_original/ent2embeddings.pk")

with path.open("rb") as f:
    data = f.read()

print("PICKLE GLOBAL REFERENCES")
print("------------------------")

for opcode, argument, position in pickletools.genops(data):
    if opcode.name in ("GLOBAL", "STACK_GLOBAL"):
        print(position, opcode.name, argument)

print("\nBINARY DATA BLOCKS")
print("------------------")

blocks = []

for opcode, argument, position in pickletools.genops(data):
    if opcode.name == "BINBYTES":
        blocks.append(len(argument))

print("Number of binary blocks:", len(blocks))
print("First 10 block sizes:", blocks[:10])
print("Unique block sizes:", sorted(set(blocks)))
