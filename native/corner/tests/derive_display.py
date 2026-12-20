"""Capture the original room with deterministic artificial display inputs."""
from pathlib import Path
import argparse
import hashlib
import derive_release as gold


def levels(i):
    if i < 2:
        return [0.] * 48
    if i < 98:
        return [(.034 if i % 2 == 0 else 1.) if j == (i - 2) // 2 else 0. for j in range(48)]
    if i < 114:
        return [(i - 98) / 15.] * 48
    return [((i * 17 + j * 11) % 101) / 100. for j in range(48)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    gold.load_release(args.release)
    with args.output.open("x", encoding="ascii") as out:
        print("#", gold.PIN, "artificial bands and pulse. No sound or hardware inputs.", file=out)
        for label in ("quiet", "music", "pulse"):
            s = gold.scene("102,102", 42)
            h = hashlib.sha256()
            for i in range(256):
                age = i / 25. + 14
                frame = s.at(age)
                signal = levels(i) if label == "music" else ()
                pulse = i / 100. if label == "pulse" else None
                h.update(gold.a.render(frame, age, spectrum=signal, exit_age=pulse).get_data())
            print(label, h.hexdigest(), sep="\t", file=out)


if __name__ == "__main__":
    main()
