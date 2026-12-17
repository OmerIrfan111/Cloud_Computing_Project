"""Customer and provider cost from measured pod-hours (updates Assignment 2, section 5.3 and Appendix A).

    python -m analysis.cost

Table and section numbers refer to docs/reference/assignment2_extracts.txt. Anything marked ASSUMPTION is
ours and is not in Assignment 2. Pod-hours are read from results/ and never typed in here.

How a month is built: Assignment 2 splits it into Low, Normal and Peak hours with 8 surges (table 32).
Each surge is replaced by the measured surge window (Wed 09:00-14:30), which includes pre-scaling, lag and
scale-down. The remaining hours use the pod count measured at that demand level.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.metrics import load_run

ROOT = Path(__file__).resolve().parent.parent
POLICIES = ["fixed", "reactive", "reactive_tuned", "predictive"]

# --- Assignment 2 inputs ---------------------------------------------------------------------------
NODE_PRICE = 0.096                # USD/h, m5.large, table 36
EKS_PRICE = 0.10                  # USD/h, table 36
MONTH_H = 730                     # table 32
HOURS = {"low": 335.8, "normal": 365.0, "peak": 29.2}        # table 32
RATE = {"low": 300, "normal": 1600, "peak": 6000}            # req/s, table 31
SURGES = 8                        # normal-to-peak transitions per month, A.2
USABLE_VCPU = 1.6                 # per m5.large, A.1
MIN_NODES = 2                     # A.1
NODE_MEM_MIB = 8 * 1024           # m5.large, table 36
A2_AGENT_MONTH = 7.01             # in-cluster agent, A.2 (now replaced by the measured use)
REF_CAPACITY = 100                # req/s per reference pod, A.1
REF_POD_VCPU = 0.5                # A.1
FEES = {"Starter": 19.0, "Pro": 49.0, "Enterprise": 199.0}   # table 34, base fees / customers
ALLOWANCE = {"Starter": 3650, "Pro": 21900}                  # pod-hours: 4,380 - 730 (A.4) and section 5.3
A2 = {  # table 23: nodes, total per month, per million requests
    "fixed": (2803.20, 2876.20, 0.93), "reactive": (562.04, 635.04, 0.21), "predictive": (443.13, 572.14, 0.18)}
A2_POD_HOURS = {"reactive": 17199, "predictive": 13009}      # section 4.7

# --- Prototype inputs ------------------------------------------------------------------------------
SCALE = 0.03                      # prototype demand / reference demand, docs/calibration.md
PROTO_CAPACITY = 35               # req/s per pod, docs/calibration.md
PROTO_POD_VCPU = 0.2              # k8s/app.yaml
FIXED_PODS = 11                   # experiments/scenarios.py
# Normal demand before pre-scaling starts, and the peak plateau (hours of the surge day).
STEADY = {"normal": (9.25, 9.65), "peak": (10.5, 13.5)}

ASSUMPTIONS = [
    "ASSUMPTION: the month is 8 measured surge windows plus the remaining Low, Normal and Peak hours of table 32.",
    "ASSUMPTION: at Low demand all autoscaled policies run the 1 pod measured for predictive (level_low runs). "
    "Its CPU use was about 30 %, so the 30 % HPA is at its limit and might run 2; this favours reactive_tuned.",
    "ASSUMPTION: one pod is the minimum, so scaling it to the reference workload probably overstates Low cost. "
    "This adds the same amount to every autoscaled policy.",
    "ASSUMPTION: the agent costs its measured mean share of a node (CPU or memory, whichever is larger).",
    "ASSUMPTION: reference pods = prototype pods x 11.67, from 33.3x the demand and 2.86x the capacity per pod. "
    "Linear scaling was not tested.",
    "ASSUMPTION: 8 prototype pods fit on one m5.large (1.6 usable vCPU / 0.2), CPU only. Reference pods: 3 (A.1).",
    "ASSUMPTION: nodes follow the pods at once, at least 2 nodes. Whole nodes are billed.",
    "ASSUMPTION: the prototype customer is on Starter (its pod-hours fit the allowance), the reference one on Pro.",
    "ASSUMPTION: requests are offered demand. Failed requests are not given a money value.",
    "NOT INCLUDED: 30 low-to-normal transitions per month. Assignment 2 counts 75.6 node-hours ($7.26) for them "
    "in the predictive policy only, so predictive is slightly favoured here.",
    "NOT INCLUDED: storage, data transfer and load balancing of the customer's own application, as in table 23.",
]


def requests_per_month(scale: float = 1.0) -> float:
    return scale * sum(HOURS[k] * 3600 * RATE[k] for k in HOURS)


def nodes_for(pods, pods_per_node: int):
    """Whole nodes, at least MIN_NODES (A.1)."""
    return np.maximum(MIN_NODES, np.ceil(np.asarray(pods, float) / pods_per_node - 1e-9))


def month(window_h: float, window: float, steady: dict) -> float:
    """Monthly total of a quantity (pods or nodes), from its sum over one surge window and its steady levels.

    `window` is in pod-hours or node-hours. The window covers 3.5 h of Peak (10:00-13:30); the rest is
    taken from the Normal hours.
    """
    peak_h = 3.5
    normal_h = window_h - peak_h
    return (SURGES * window
            + HOURS["low"] * steady["low"]
            + (HOURS["normal"] - SURGES * normal_h) * steady["normal"]
            + (HOURS["peak"] - SURGES * peak_h) * steady["peak"])


def measured_low_pods(root: Path = ROOT) -> float:
    """Mean ready pods in the level_low runs (predictive policy)."""
    lv = pd.read_csv(root / "results/levels_per_run.csv")
    return float(lv[lv.level == "Low"].pods_mean.mean())


def platform(container: str, root: Path = ROOT) -> pd.Series:
    """Measured CPU and memory of one PredictScale component (results/platform_usage.csv)."""
    u = pd.read_csv(root / "results/platform_usage.csv")
    return u[(u.namespace == "predictscale") & (u.container == container)].iloc[0]


def node_share_month(cpu_m: float, mem_mib: float) -> float:
    """Monthly cost of a share of one m5.large: the larger of its CPU and memory share."""
    return max(cpu_m / (USABLE_VCPU * 1000), mem_mib / NODE_MEM_MIB) * NODE_PRICE * MONTH_H


def agent_month(root: Path = ROOT) -> float:
    a = platform("agent", root)
    return node_share_month(a.cpu_mean_m, a.mem_mean_mib)


def run_usage(run_dir: Path, policy: str, column: str, reference: bool, low_pods: float) -> dict:
    """Monthly pod-hours and node-hours if every surge day looked like this run."""
    meta, ts, _ = load_run(run_dir)
    step_h = float(np.median(np.diff(ts.t_wall_s))) * meta["compression"] / 3600.0
    k = (1 / SCALE) * (PROTO_CAPACITY / REF_CAPACITY) if reference else 1.0
    per_node = int(USABLE_VCPU / (REF_POD_VCPU if reference else PROTO_POD_VCPU) + 1e-9)
    pods = ts[column].to_numpy() * k
    nodes = nodes_for(pods, per_node)
    hour = (ts.sim_min_of_week % 1440).to_numpy() / 60.0
    p_level, n_level = {}, {}
    for name, (a, b) in STEADY.items():
        sel = (hour >= a) & (hour < b)
        p_level[name], n_level[name] = float(pods[sel].mean()), float(nodes[sel].mean())
    low = k * (FIXED_PODS if policy == "fixed" else low_pods)
    p_level["low"], n_level["low"] = low, float(nodes_for(low, per_node))
    h = len(ts) * step_h
    return {"window pod-hours": float(ts[column].sum() * step_h),
            "pod-hours": month(h, pods.sum() * step_h, p_level),
            "node-hours": month(h, nodes.sum() * step_h, n_level),
            **{f"{n} pods": v for n, v in p_level.items()}, **{f"{n} nodes": v for n, v in n_level.items()}}


def customer(column: str = "ready", reference: bool = True, root: Path = ROOT) -> pd.DataFrame:
    """Monthly customer cost per policy, mean over its runs in results/runs/."""
    low = measured_low_pods(root)
    rows = {}
    for p in POLICIES:
        dirs = sorted((root / "results/runs").glob(f"{p}_rep*"))
        rows[p] = {"runs": len(dirs), **pd.DataFrame([run_usage(d, p, column, reference, low) for d in dirs]).mean()}
    out = pd.DataFrame(rows).T
    out["nodes $"] = out["node-hours"] * NODE_PRICE
    out["EKS $"] = EKS_PRICE * MONTH_H
    fee = FEES["Pro" if reference else "Starter"]
    out["fee + agent $"] = [fee + agent_month(root) if p == "predictive" else 0.0 for p in out.index]
    out["total $"] = out["nodes $"] + out["EKS $"] + out["fee + agent $"]
    out["$ per million requests"] = out["total $"] / (requests_per_month(1.0 if reference else SCALE) / 1e6)
    return out


# --- Provider (Appendix A.3-A.5), up to 60 customers at usage factor 1.0 ------------------------------
REVENUE_PER_CUSTOMER = 2946.36 / 60                          # table 34
CARD_FEE = 0.03                                              # table 33
# EKS, 3 nodes, RDS, RDS storage, load balancer, 2 NAT gateways, security services, 0.2 FTE (table 33, Normal)
PROVIDER_FIXED = 73.00 + 210.24 + 46.72 + 4.60 + 22.27 + 2 * 0.045 * MONTH_H + 30.00 + 0.2 * 3000
# EBS, S3, NAT traffic, data transfer out, logs, 0.005 FTE (table 33)
PROVIDER_PER_CUSTOMER = 4 * 0.08 + 1.5 * 0.023 + 0.045 + 0.09 + 0.3 * 0.50 + 0.005 * 3000


def provider(n: int, revenue_per_customer: float = REVENUE_PER_CUSTOMER) -> tuple[float, float]:
    """(revenue, cost) per month for n <= 60 customers; above that table 33 adds nodes and storage."""
    if n > 60:
        raise ValueError("only valid up to 60 customers")
    revenue = n * revenue_per_customer
    return revenue, PROVIDER_FIXED + n * PROVIDER_PER_CUSTOMER + CARD_FEE * revenue


def break_even(revenue_per_customer: float = REVENUE_PER_CUSTOMER) -> int:
    return math.ceil(PROVIDER_FIXED / (revenue_per_customer * (1 - CARD_FEE) - PROVIDER_PER_CUSTOMER))


def show(title: str, df: pd.DataFrame, fmt: str = ",.2f"):
    print(f"\n## {title}\n\n{df.to_markdown(floatfmt=fmt)}")


def main():
    cols = ["runs", "window pod-hours", "pod-hours", "node-hours", "nodes $", "EKS $", "fee + agent $", "total $",
            "$ per million requests"]
    ref = customer("ready", True)
    for reference, name in ((False, "Prototype scale"), (True, "Assignment 2 reference workload")):
        for column, label in (("ready", "ready pods"), ("replicas", "created pods")):
            show(f"{name}: month, {label}", customer(column, reference)[cols])

    a2p = list(A2)
    ref_a2 = ref.loc[a2p]
    cmp = pd.DataFrame({"A2 nodes $": [A2[p][0] for p in a2p], "measured nodes $": ref_a2["nodes $"],
                        "A2 total $": [A2[p][1] for p in a2p], "measured total $": ref_a2["total $"],
                        "A2 $ per million": [A2[p][2] for p in a2p],
                        "measured $ per million": ref_a2["$ per million requests"]}, index=a2p)
    show("Assignment 2 estimate and measured result (reference workload, ready pods)", cmp)

    t = ref["total $"]
    print("\n## Predictive compared with the alternatives (reference workload, positive = saving)\n")
    for other in ("fixed", "reactive", "reactive_tuned"):
        s = t[other] - t["predictive"]
        line = f"- against {other}: ${s:,.2f} per month ({100 * s / t[other]:.1f} %)"
        if other in A2:
            a2s = A2[other][1] - A2["predictive"][1]
            line += f"; Assignment 2 estimated ${a2s:,.2f} ({100 * a2s / A2[other][1]:.1f} %)"
        print(line)
    ph = ref.loc["predictive", "pod-hours"]
    print(f"- predictive uses {ph:,.0f} of the {ALLOWANCE['Pro']:,} pod-hours in the Pro plan "
          f"({100 * ph / ALLOWANCE['Pro']:.0f} %); usage can grow {100 * (ALLOWANCE['Pro'] / ph - 1):.0f} % before overage")

    lv = pd.DataFrame({lev: ref[f"{lev} nodes"] * NODE_PRICE for lev in HOURS})
    lv.columns = [f"{c} $/h" for c in lv.columns]
    for lev in HOURS:
        lv[f"{lev} $ per million"] = lv[f"{lev} $/h"] / (RATE[lev] * 3600 / 1e6)
    show("Worker-node cost by demand level (reference workload, ready pods)", lv, ",.3f")

    ag, cp = platform("agent"), platform("controlplane")
    print("\n## PredictScale's own resource use (results/platform_usage.csv)\n")
    print(f"- agent, in the customer's cluster: {ag.cpu_mean_m:.1f}m CPU and {ag.mem_mean_mib:.1f} MiB on average = "
          f"${agent_month():.2f} per month (Assignment 2: ${A2_AGENT_MONTH}). By its CPU request of {ag.cpu_request} "
          f"it would be ${node_share_month(float(ag.cpu_request.rstrip('m')), 0):.2f}.")
    print(f"- control plane, one customer: {cp.cpu_mean_m:.1f}m CPU and {cp.mem_mean_mib:.1f} MiB on average, "
          f"{cp.mem_max_mib:.1f} MiB at most")
    print(f"- 60 such control planes: {60 * cp.cpu_mean_m / 1000:.2f} cores and {60 * cp.mem_max_mib / 1024:.1f} GiB, "
          f"against {3 * USABLE_VCPU:.1f} usable vCPU and {3 * NODE_MEM_MIB // 1024} GiB on the provider's 3 nodes; "
          f"by CPU request they need {60 * float(cp.cpu_request.rstrip('m')) / 1000:.1f} vCPU")

    rows = [{"customers": n, "revenue $": r, "cost $": c, "profit $": r - c}
            for n in (20, 30, 33, 45, 60) for r, c in [provider(n)]]
    show("Provider, recomputed from Appendix A (usage factor 1.0)", pd.DataFrame(rows).set_index("customers"))
    print(f"\nBreak-even: {break_even()} customers. With 25 % less revenue per customer: "
          f"{break_even(0.75 * REVENUE_PER_CUSTOMER)}.")
    print("\n## Assumptions\n")
    for line in ASSUMPTIONS:
        print("-", line)


if __name__ == "__main__":
    main()
