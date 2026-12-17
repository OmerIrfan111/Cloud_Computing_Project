# Workload and elasticity experiment

This document covers section 3.3 of Deliverable 3: how the prototype behaves at low, normal and peak demand.

**Summary.** From low to peak, demand rose about 20 times, pods rose from 1 to 9, and no requests failed. Scaling was
automatic in both directions. Pods were ready before the weekly surge and were released after it. Response time
got slower with load but stayed well under the 300 ms target.

## Low, normal and peak demand

Each level was run twice with the predictive policy. The table shows the mean of the last 120 simulated minutes of
each run. It is copied from `results/levels_table.md`; single runs are in `results/levels_per_run.csv`.

| Performance metric | Low (2 runs) | Normal (2 runs) | Peak (2 runs) |
|---|---|---|---|
| Number of users (prototype; reference workload) | 18; 603 | 93; 3,096 | 362; 12,066 |
| Requests processed (120 sim-min window) | 5,424 (0.00 % failed) | 27,815 (0.00 % failed) | 108,834 (0.00 % failed) |
| CPU utilization (of requested CPU, app pods) | 30 % (0.06 cores) | 38 % (0.23 cores) | 43 % (0.77 cores) |
| Memory utilization (per pod, of 192 MiB limit) | 17 % (33 MiB; 33 MiB total) | 17 % (32 MiB; 97 MiB total) | 17 % (32 MiB; 291 MiB total) |
| Containers (app pods, mean and range; +2 PredictScale) | 1.0 (1-1) | 3.0 (3-3) | 9.0 (8-9) |
| Response time p50 / p95 (successful requests) | 9 / 15 ms | 8 / 32 ms | 7 / 90 ms |
| Throughput (successful requests per second) | 9.0 req/s | 46.4 req/s | 181.3 req/s |
| Estimated operating cost, prototype scale (AWS) | $0.292/h | $0.292/h | $0.292/h |
| Estimated operating cost, reference workload | $0.484/h ($0.446 per million requests) | $1.252/h ($0.225 per million requests) | $3.460/h ($0.159 per million requests) |

* **Users** are calculated, not counted: offered requests per second divided by 0.5 requests per second per user
  (Assignment 2, section 1.7). The first number is the prototype, the second the Assignment 2 workload it represents.
* **Requests** were sent over 10 minutes of real time, because time is compressed 12x.
* **Cost** covers worker nodes and the Kubernetes control plane at AWS list prices. The prototype runs on a laptop and
  has no real bill.
* **Levels** are Wednesday 01:00-03:00 (low), Thursday 11:00-13:00 (normal) and Wednesday 10:00-12:00 (peak).

## How do resources respond to more demand?

The number of pods changes; the size of each pod does not.

| | Low | Normal | Peak |
|---|---:|---:|---:|
| Demand compared with low | 1x | 5x | 20x |
| App pods | 1 | 3 | 9 |
| CPU used by all app pods (cores) | 0.06 | 0.23 | 0.77 |
| Memory used by all app pods (MiB) | 33 | 97 | 291 |

* **CPU follows demand.** Total CPU rose about 13 times. Use per pod stayed between 30 % and 43 % of the request, because
  new pods shared the load.
* **Memory follows the pod count, not demand.** Each pod used about 32 MiB at every level.

![Demand and pods on the surge day](../results/figures/fig_elasticity.png)

On the surge day, demand rises from about 50 to 180 req/s between 09:54 and 10:00. In the three predictive runs the
first extra pod was created at 09:42 or 09:43, and at least 6 pods were ready by 09:47. With the reactive HPA
(50 % CPU target) the first extra pod came at 09:57 to 10:02, and 6 pods were ready only at 10:08 to 10:14.

## Is scaling automatic?

Yes. No one changed the number of pods during any run. Two mechanisms work together:

1. **Predictive floor.** The control plane forecasts the highest demand of the next 15 minutes and converts it into a
   pod count. The agent writes that number to the HPA as its minimum.
2. **Reactive HPA.** Kubernetes adds pods above that minimum when average CPU use passes 50 %.

The event log of `level_peak_rep1` shows the first mechanism at work: every step from 3 to 9 pods has the reason
"Current number of replicas below Spec.MinReplicas" (`results/runs/level_peak_rep1/hpa_describe.txt`).

Only pods scale automatically. The number of cluster nodes was fixed at two workers, so adding nodes was not tested.

## How are resources released when demand falls?

Demand starts to fall at 13:30 and is back to about 50 req/s at 14:30. Release is automatic but deliberately slow:

| Policy (3 runs each) | First pod released | Pods at 14:30 |
|---|---|---:|
| Predictive | 13:44 to 13:47 | 5 |
| Reactive, 50 % CPU target | 13:40 to 13:57 | 4 |

The predictive floor keeps the highest target of the last 15 minutes, so a short dip does not remove pods that are
needed again. The price is a few extra pods on the way down: 5 were still running at 14:30, while the same demand
needs 3 in the normal-demand runs. The runs end at 14:30, so we did not record how long the last step takes.

## What are the bottlenecks?

* **CPU per pod is the main limit.** One pod handles about 35 req/s within the 300 ms target and saturates near 40
  ([calibration.md](calibration.md)). Memory is not a limit, at 17 % of what each pod may use.
* **Starting a pod takes time.** A new pod was ready about 2 simulated minutes (10 seconds of real time) after it was
  created. A purely reactive policy is short of capacity during that time. This is the gap the forecast closes.
* **CPU metrics arrive late.** The metrics server reports every 15 seconds of real time, or 3 simulated minutes. That
  slows the HPA more here than it would on a real cluster.
* **Overloaded pods drop out.** In the reactive runs, ready pods fell to 0 during the surge even though the pods
  existed, which made the shortage worse. See [results.md](results.md).
* **There is an upper limit of 14 pods**, about 490 req/s. Demand above that cannot be served with these settings.

## How does demand affect performance and cost?

* **Response time rises with load.** p95 went from 15 ms to 32 ms to 90 ms. The two peak runs differ a lot (58 and
  123 ms), so the peak value is approximate. The median stayed between 7 and 9 ms.
* **Throughput matched demand** at every level, with no failed requests.
* **Cost per hour rises more slowly than demand.** For the Assignment 2 workload it goes from $0.484 to $3.460, about 7
  times, while demand grows 20 times. The cost per million requests therefore falls from $0.446 to $0.159.
* **The low-demand cost is probably too high.** One pod is the minimum, and it was only 30 % busy. Scaling it up to the
  Assignment 2 workload also scales the unused part.
* **At prototype size the cost never changes.** All three levels fit on the two-node minimum, at $0.292 per hour.
  Elasticity only saves money once a workload needs more than two nodes.

## Which model set the floor?

The control plane picks the model with the lower recent error. Our Holt-Winters model is known to be unreliable
([forecasting.md](forecasting.md)), so we checked how often it was chosen in the 120-minute windows above:

| | Run 1 | Run 2 |
|---|---:|---:|
| Low | 19 % | 15 % |
| Normal | 46 % | 33 % |
| Peak | 0 % | 0 % |

This is more often than we expected. It did no visible harm: the floor was never higher than 3 pods at normal demand
with either model, and 1 pod at low demand. Both days used here are ones where its error is small outside the surge,
so this does not show that it is safe on other days.

## Limitations

* Traffic is synthetic, and there are two runs per level.
* Kubernetes itself does not speed up with the 12x clock, so its delays look longer in simulated time.
* The three levels use the predictive policy only. [results.md](results.md) compares the policies.
