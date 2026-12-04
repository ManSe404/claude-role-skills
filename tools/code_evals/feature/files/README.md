# Opal Stacks

The reading room prepares a paper manifest for the trolley that retrieves items from storage.
Each slip names a shelf, a unique accession label and its current status. The operator supplies
the shift's circuit, the previous stop and the trolley capacity. Printing a manifest leaves the
slip file available for the next round.

```sh
PYTHONPATH=src python -m opal_stacks example.slips --shelves "loft annex bay" --last annex --capacity 3
```

The catalogue validates slip files, the trolley chooses the next load and the manifest formats
the labels for printing. See docs/circuit.md for the approved collection policy and docs/OSL-417.md
for the task that applies it to the existing command.

Use Python 3.11 or newer, Ruff and mypy. Run the offline project checks with
`make lint`, `make typecheck` and `make test`. Contact reading-room@example.org.
