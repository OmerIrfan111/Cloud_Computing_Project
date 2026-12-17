# Operational feasibility

This document covers section 3.4 of Deliverable 3. We ran three operational scenarios on the cluster while it was
serving traffic: a software update with rollback, a control-plane restart and a node drain.

**The app stayed available in all three.** At most 2 of 16,705 requests failed. The main weakness is the control
plane: Kubernetes restarts it within seconds, but it loses its state and makes no forecasts until an operator
initialises it again.

| Scenario | Type | Requests | Failed | Time to complete | Highest p95 in any second |
|---|---|---:|---:|---:|---:|
| Rolling update 0.2 to 0.3 | Software update | 16,705 (whole run) | 0 during the update | 24.4 s | 152.0 ms (whole run) |
| Rollback 0.3 to 0.2 | Software update | same run | 2 during the rollback | 24.5 s | same run |
| Control-plane restart | Failure | 14,329 | 0 | 91 s until forecasting again | 93.6 ms |
| Node drain | Infrastructure change | 16,705 | 1 | 13.5 s | 167.6 ms |

p95 stayed below the 300 ms target in every second of all three runs.

**Source:** `results/ops/<scenario>/` (`summary.json`, `events.csv` and a per-second `timeline.csv`), recorded by
`python -m experiments.ops <scenario>`. Each scenario was run once. Times are real seconds. Only the control-plane
scenario uses traffic compressed 12x.

## 1. Software update and rollback

**Setup.** Four pods at a steady 70 req/s, with autoscaling switched off so that only the update changes the pods.
Version 0.3 adds a `/version` endpoint. The commands were `kubectl set image` and later `kubectl rollout undo`.

| Time | What happened |
|---:|---|
| 45.0 s | Update started. New pods are added and old ones removed in steps. |
| 69.4 s | Update complete. `GET /version` returned `0.3`. |
| 150.0 s | Rollback started. |
| 174.5 s | Rollback complete, all pods on 0.2. |

* **Capacity.** Kubernetes kept at least 3 of the 4 pods ready. Three pods can serve 105 req/s (35 each), so 70 req/s fitted.
* **Failures.** None during the update and 2 during the rollback, at 162 s and 174 s. Old pods were being removed at about
  those times. The app has no delay before shutdown, so a request can reach a pod that is closing. This is a likely
  cause, but we did not confirm it.
* **Target.** The design asks for zero-downtime updates (NFR11). The service was never down, but the rollback was not
  completely free of errors.

## 2. Control-plane restart

**Setup.** Predictive mode with three pods, on an ordinary Thursday morning without a surge. The control-plane pod was
deleted at 90 s.

| Time | What happened |
|---:|---|
| 90.0 s | Control-plane pod deleted. The floor (`minReplicas`) was 2. |
| about 92 s | The agent had reset the floor to 1, the normal minimum. |
| 180.0 s | Operator initialises the new control plane. |
| 181.2 s | Control plane is working again. |
| about 183 s | The floor is back at 2. It rose to 3 at about 223 s, as demand grew. |

* **The app was not affected.** No request failed, and all three pods stayed ready. The reactive HPA works without the
  control plane, as NFR1 requires.
* **The fallback was fast.** The floor was reset in about 2 s, or about 24 s of simulated time. The target is 2 minutes (NFR2).
* **Recovery was not automatic.** The state is only in memory, so the new pod started empty. There was no forecast for
  91 s, until the script initialised it, as an operator would. How long this takes in practice depends on how soon someone
  notices.
* **`restart_to_ready_s` (0.6 s) is not the recovery time.** The control plane has no readiness probe, so this
  only shows that a new container had started.

There was no surge in this run. When the control plane was stopped *before* a surge, 1.07 % of requests failed on average,
because the HPA then worked alone (see [results.md](results.md)).

## 3. Node drain

**Setup.** Six pods on two worker nodes at a steady 70 req/s, with autoscaling switched off. `kubectl drain` removed all
pods from one worker, as before maintenance or replacement.

| Time | What happened |
|---:|---|
| 45.0 s | Drain started. Ready pods fell from 6 to 3 at once. One request failed. |
| 58.5 s | Six pods ready again, all on the other worker. |
| 180.0 s | The drained worker was returned to service. |
| 240 s | End of the run. All six pods were still on one worker. |

* **Half the capacity left at the same moment.** There is no rule (`PodDisruptionBudget`) that limits how many pods a drain
  may remove at once. The remaining three pods can serve 105 req/s, so 70 req/s fitted. At a higher load, requests would
  probably have failed.
* **Most of the 13.5 s is start-up.** The sample app waits 10 s before it reports ready.
* **Pods did not move back.** Kubernetes does not rebalance running pods, so a failure of the second worker would then
  have stopped the whole app.
* **Latency was higher on one node.** The typical one-second p95 rose from about 12 ms before the drain to about 113 ms
  after it. We did not look for the cause.

## What this means

**Availability**

* Updates, control-plane failures and planned node maintenance can be done while the app is serving traffic.
* This depends on spare pods. With a single pod, which is what the app runs at low demand, a drain would stop the service
  until a new pod is ready.

**Reliability**

* Control-plane failure is safe, because scaling falls back to the normal HPA. The price is that surges are no longer
  prepared for.
* The rollback took as long as the update, so a bad release can be reversed in about 25 s.

**Security**

* Updates without downtime mean that security patches do not have to wait for a maintenance window.
* The agent can only read and change autoscalers and read deployments, in one namespace. It cannot update or
  delete the app. Updates and drains need a separate administrator account.
* The control plane accepts requests without authentication or encryption. It is only reachable inside the cluster, but
  any pod there could change the forecast or reset it. The design asks for mutual TLS (NFR9), which the prototype does not have.

**Cost**

* The update needed one extra pod for about 25 s, which fits on the existing nodes.
* A drain needs enough free room on the other nodes. On AWS one m5.large holds 8 of our pods, so the 6 pods here would
  fit on one node. At peak demand (9 pods) a replacement node would be needed first, at $0.096 per hour.
* Keeping a third node all the time for this would cost about $70 per month.

## Recommended changes

None of these has been implemented or tested.

| Change | Problem it addresses |
|---|---|
| Store the control plane's state in a database, as the design planned | Manual initialisation after a restart |
| Add a readiness probe and an alert for a control plane without forecasts | A restarted but empty control plane looks healthy |
| Add a `PodDisruptionBudget` and spread pods over nodes | Half the pods removed at once; all pods on one node |
| Add a short delay before pods shut down | Possible cause of the failed requests during the rollback |
| Add authentication and TLS between agent and control plane | Any pod in the cluster can change the floor |

## Limitations

* Each scenario was run once, at moderate load. The results show that the operations work, not how often they fail.
* The update and the drain ran with a fixed number of pods, without the HPA or PredictScale.
* A drain is planned. We did not test a node that crashes, which Kubernetes takes longer to notice.
* Everything ran on one laptop, so the nodes are containers that share the same hardware.
* Backup and recovery were not tested. The recovery targets in NFR10 (15 minutes of data, 1 hour to recover) are therefore
  not validated.
