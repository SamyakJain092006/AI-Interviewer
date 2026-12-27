"""Build the practice split with python3 -m tests.heldout.make_dev."""
from argparse import ArgumentParser
from pathlib import Path

from .make_heldout import read_jsonl, sample_cases, write_split

SEED = 20261227
SOURCE = Path("runs/test2b/data/oracle.jsonl")
OUT = Path("runs/dev")
HELDOUT = Path("runs/heldout/cases.jsonl")
TEST2B = Path("runs/test2b/cases.jsonl")


def build_dev(source=SOURCE, heldout=HELDOUT, test2b=TEST2B):
    heldout_rows = {row["row_index"] for row in read_jsonl(heldout)}
    test2b_rows = {row["row_index"] for row in read_jsonl(test2b)}
    cases, meta = sample_cases(read_jsonl(source), heldout_rows | test2b_rows,
                               seed=SEED, id_prefix="d")
    selected = {row["row_index"] for row in cases}
    assert selected.isdisjoint(heldout_rows), "dev overlaps held-out questions"
    assert selected.isdisjoint(test2b_rows), "dev overlaps Test 2b questions"
    return cases, {**meta, "excluded_heldout_rows": len(heldout_rows),
                   "excluded_test2b_rows": len(test2b_rows)}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", default=SOURCE)
    parser.add_argument("out", type=Path, nargs="?", default=OUT)
    args = parser.parse_args()
    cases, meta = build_dev(args.source)
    args.out.mkdir(parents=True, exist_ok=False)
    write_split(args.out, cases, meta)


if __name__ == "__main__":
    main()
