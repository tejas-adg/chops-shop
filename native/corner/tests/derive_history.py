"""Pin history-dependent variations of ordinary outings from v1.1.2."""
from pathlib import Path
import argparse
import hashlib
import derive_release as gold


HISTORIES = [
    # The window exit leaves Chop at x=26. Start each approach there.
    ("same-place", "4,4,154,304,454,604,754", 42),
    ("blind-closed", "108,0,108,0", 42),
    ("dark-lamp-slide", "42,48,42", 42),
    ("plant-reverse", "60,60,60", 42),
    ("radio-repeat", "102,102", 42),
    ("bowl-reverse", "30,30,30,84", 42),
    ("rescue-short", "78,84", 2),
    ("rescue-minimum", "78,78,78,84", 2),
    ("rescue-maximum", "78,78,78,30,84", 8),
    ("bank-left", "78,78,78,90", 0),
    ("bank-right", "78,78,78,90", 8),
    ("redirect", "78,78,78,78", 84),
    ("leave-retrieve", "78,72,78,72", 12),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    gold.load_release(args.release)
    counts = [0, 0]
    with args.output.open("x", encoding="ascii") as out:
        print("#", gold.PIN, "40 ms steps followed by separate boundary samples per history", file=out)
        for name, label, seed in HISTORIES:
            for extra in (False, True):
                case = (name + ("-edges" if extra else ""), label, seed, label.count(",") + 1)
                row = gold.digest(case, extra)
                counts[extra] += row[3]
                print(*row, sep="\t", file=out)
    print(len(HISTORIES), "histories,", counts[0], "regular frames,", counts[1], "extra probes")
    print(hashlib.sha256(args.output.read_bytes()).hexdigest(), args.output.name)


if __name__ == "__main__":
    main()
