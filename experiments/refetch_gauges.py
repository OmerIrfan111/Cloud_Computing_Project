"""Re-fetch the control-plane gauge columns of finished runs from Prometheus.

Before the max() fix in experiments/run.py, a run that restarted the control-plane pod could record
the old pod's series (two samples) instead of the live one. Prometheus still holds the data, so this
re-queries the same window and step and replaces only those columns. Every other column is untouched.

    python -m experiments.refetch_gauges results/runs/predictive_hold_rep1 [...]
"""
import json
import sys
import time
from pathlib import Path

import pandas as pd

from experiments.run import QUERIES, prom_range

GAUGES = ["forecast_fmax", "floor", "rolling_mape", "fallback"]


def refetch(run_dir: Path) -> None:
    meta = json.loads((run_dir / "meta.json").read_text())
    ts = pd.read_csv(run_dir / "timeseries.csv", index_col="epoch")
    wall0 = meta["wall0"]
    wall1 = wall0 + meta["duration_wall_s"]
    before = {g: int(ts[g].notna().sum()) for g in GAUGES}
    for g in GAUGES:
        s = prom_range(QUERIES[g], wall0 - 10, wall1 + 8)
        ts[g] = s.reindex(ts.index, method="nearest", tolerance=1.0)
    after = {g: int(ts[g].notna().sum()) for g in GAUGES}
    ts.to_csv(run_dir / "timeseries.csv")
    meta["gauges_refetched"] = dict(at=time.time(), queries={g: QUERIES[g] for g in GAUGES},
                                    samples_before=before, samples_after=after)
    (run_dir / "meta.json").write_text(json.dumps(meta, indent=2))
    print(run_dir.name, before["forecast_fmax"], "->", after["forecast_fmax"], "of", len(ts))


if __name__ == "__main__":
    for d in sys.argv[1:]:
        refetch(Path(d))
