"""Diff two KSA API dumps from the dump tool.

Usage: python3 apidiff.py OLD.txt NEW.txt [--types FILE] [--skip PREFIX ...]

Prints the added and removed types, then the member changes of each type present in both.
--types limits the member changes to the type names listed in FILE, one per line, such as
the game types the service uses. --skip drops types whose full name starts with a prefix.
Compiler-generated members (names with '<') are left out.
"""

import argparse
import sys


def load(path):
    types = {}
    current = None
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("== "):
                current = line[3:].split(" : ")[0].strip()
                types[current] = set()
            elif current and line.strip() and "<" not in line:
                types[current].add(line.strip())
    return types


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("old")
    parser.add_argument("new")
    parser.add_argument("--types")
    parser.add_argument("--skip", nargs="*", default=[])
    args = parser.parse_args()

    old = load(args.old)
    new = load(args.new)

    def kept(name):
        return not any(name.startswith(p) for p in args.skip)

    added = sorted(t for t in new.keys() - old.keys() if kept(t))
    removed = sorted(t for t in old.keys() - new.keys() if kept(t))
    print(f"# Types added: {len(added)}")
    for t in added:
        print("  + " + t)
    print(f"# Types removed: {len(removed)}")
    for t in removed:
        print("  - " + t)

    wanted = None
    if args.types:
        with open(args.types, encoding="utf-8") as f:
            wanted = {line.strip() for line in f if line.strip()}
    print("# Member changes")
    for t in sorted(old.keys() & new.keys()):
        if not kept(t):
            continue
        if wanted is not None and t not in wanted and t.split(".")[-1] not in wanted:
            continue
        plus = sorted(new[t] - old[t])
        minus = sorted(old[t] - new[t])
        if plus or minus:
            print("## " + t)
            for m in plus:
                print("  + " + m)
            for m in minus:
                print("  - " + m)


if __name__ == "__main__":
    sys.exit(main())
