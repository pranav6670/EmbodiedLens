"""Day 12a analysis: per-wave internal reflex latency from a run dir.

    python scripts/day12/wave_delta.py docs/results/run_NNNN

Reads events.jsonl (WAVE + SYNC_FLICK) and state_fast.csv, prints the
per-wave deltas (both anchors), the sync-flick alignment info for the
iPhone footage, and a summary. Quotable numbers still come only from
frozen rows in docs/numbers.md.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))

from embodiedlens.tracing.correlate import analyze_run  # noqa: E402
from embodiedlens.tracing.percentiles import summarize  # noqa: E402


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    r = analyze_run(sys.argv[1])
    print(f"state samples: {r['state_samples']}")
    if r["sync"]:
        s = r["sync"]
        lag = (None if s["onset_t_mono"] is None
               else (s["onset_t_mono"] - s["cmd_t_mono"]) * 1e3)
        print(f"sync flick: cmd t_mono {s['cmd_t_mono']:.4f}  "
              f"observed onset {s['onset_t_mono']}  "
              f"cmd->onset {lag if lag is None else f'{lag:.1f} ms'}")
        print("  (annotate the iPhone frame of FIRST antenna motion; that "
              "frame = onset_t_mono on the host clock)")
    else:
        print("sync flick: none recorded")
    print(f"\nwaves: {len(r['waves'])}")
    for i, w in enumerate(r["waves"], 1):
        ff = w.get("delta_from_frame_ms")
        fp = w.get("delta_from_publish_ms")
        flag = " [BASELINE CONTAMINATED — excluded from summary]" \
            if w.get("baseline_contaminated") else ""
        print(f"  #{i}: frame->antenna "
              f"{'n/a' if ff is None else f'{ff:.1f} ms'}   "
              f"publish->antenna "
              f"{'n/a' if fp is None else f'{fp:.1f} ms'}{flag}")
    clean = [w for w in r["waves"] if not w.get("baseline_contaminated")]
    n_flagged = len(r["waves"]) - len(clean)
    if n_flagged:
        print(f"\n{n_flagged} wave(s) contaminated (prior flutter in the "
              "baseline window) — reported above, excluded below")
    for key, label in (("delta_from_frame_ms", "frame->antenna"),
                       ("delta_from_publish_ms", "publish->antenna")):
        vals = [w[key] for w in clean if w.get(key) is not None]
        if vals:
            s = summarize(vals)
            print(f"\n{label} (n={len(vals)}): p50 {s['p50']:.1f} ms  "
                  f"p95 {s['p95']:.1f} ms  max {s['max']:.1f} ms")


if __name__ == "__main__":
    main()
