# Bracken Bells

A stage caller collects cue receipts from the portable desks into a single rehearsal journal.
The handover sheet lists each accepted cue in arrival order and counts calls by physical desk.
Run the report from the project root.

```sh
PYTHONPATH=src python -m bracken_bells desk/rehearsal.journal
```

## Desk protocol

Each desk stamps its receipts in its current book. The stamp counter restarts when the operator
opens another book. Different desks may choose the same book label. A reconnect may redeliver
any earlier receipt from a book, even after another desk has sent a cue. The first delivery
is authoritative. Calling a cue by the same name twice is normal.

Blank lines and lines starting with a hash are journal annotations. The report preserves the
order of deliveries across desks. A malformed receipt stops the report with its line number.
The rehearsal discrepancy and the original journal are in the desk directory.

## Working on the report

The parser lives in wire.py, receipt replay in replay.py and the handover in report.py.
Use Python 3.11 or newer, Ruff and mypy. Run the offline checks with
`make lint`, `make typecheck` and `make test`. Handover changes and regression cases
belong in replay.py or report.py and tests/test_handover.py. Contact crew@example.org.
