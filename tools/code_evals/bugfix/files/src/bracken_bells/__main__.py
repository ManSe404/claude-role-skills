import argparse
from pathlib import Path

from bracken_bells.report import handover
from bracken_bells.wire import read_journal


def main() -> None:
    parser = argparse.ArgumentParser(description="Print the handover sheet for a rehearsal.")
    parser.add_argument("journal", type=Path)
    with parser.parse_args().journal.open(encoding="utf-8") as stream:
        print(handover(read_journal(stream)).render())


if __name__ == "__main__":
    main()
