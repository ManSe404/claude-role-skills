import argparse
from pathlib import Path

from opal_stacks.manifest import manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Print the next trolley's accession labels.")
    parser.add_argument("journal", type=Path)
    parser.add_argument("--shelves", required=True, help="shelf codes in walking order, separated by spaces")
    parser.add_argument("--last", default="", help="last stop on the previous round")
    parser.add_argument("--capacity", type=int, default=4)
    args = parser.parse_args()
    with args.journal.open(encoding="utf-8") as stream:
        print(manifest(args.shelves, args.last, args.capacity, stream))


if __name__ == "__main__":
    main()
