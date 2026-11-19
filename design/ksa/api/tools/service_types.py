"""List the game types the KSA mod may use, for apidiff.py --types.

Usage: python3 service_types.py DUMP.txt KRPC_CHECKOUT > types.txt

Prints each type in the dump whose short name appears as a word in the C# sources under
experimental/ksa. Service classes share names with game types, such as Vehicle, so the list
is a superset of the types the mod uses.
"""

import pathlib
import re
import sys


def main():
    dump, checkout = sys.argv[1], pathlib.Path(sys.argv[2])
    words = set()
    for path in (checkout / "experimental" / "ksa").rglob("*.cs"):
        words.update(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", path.read_text(encoding="utf-8")))
    with open(dump, encoding="utf-8") as f:
        for line in f:
            if line.startswith("== "):
                name = line[3:].split(" : ")[0].strip()
                short = name.split(".")[-1].split("+")[-1].split("`")[0]
                if short in words:
                    print(name)


if __name__ == "__main__":
    main()
