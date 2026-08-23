"""run_NNNN artifact directories (blueprint §38 shape, confirmed Day 3)."""

import csv
import json
import os
import re

_RUN = re.compile(r"run_(\d{4})")


def next_run_dir(root: str) -> str:
    """Create and return the next run_NNNN directory under root."""
    os.makedirs(root, exist_ok=True)
    nums = [int(m.group(1)) for d in os.listdir(root) if (m := _RUN.fullmatch(d))]
    path = os.path.join(root, f"run_{max(nums, default=0) + 1:04d}")
    os.makedirs(path)
    return path


def write_json(path: str, obj) -> None:
    with open(path, "w") as f:
        json.dump(obj, f, indent=2)


def write_jsonl(path: str, rows) -> None:
    with open(path, "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")


def write_csv(path: str, header, rows) -> None:
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
