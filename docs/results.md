# Results

On the weekly surge, the predictive floor removed the failed requests that the standard reactive HPA (50 % CPU target)
had. **A reactive HPA tuned to a 30 % CPU target was just as reliable and had lower latency, but it used 52 % more
pod-hours than predictive.** Prediction is therefore not needed for reliability on this surge. Its benefit is reaching
the same reliability with fewer pods.

Compared with the 50 % HPA, predictive used about 10 % more pod-hours. The design report estimated 24 % fewer, and
that saving was **not reproduced**. When demand was not forecast, both the 50 % HPA and predictive failed requests.

A fix for a known flaw in the fallback was also tested. It works as designed, but **it did not reduce failures**.

All traffic is synthetic and time is compressed 12x. There are 3 runs per policy on the surge day. In the burst there
are 4 predictive, 2 reactive and 2 fallback-fix runs, and the forecaster failure was run twice.

Sources: `results/runs/*/` (timelines and request statistics), summarised by `python -m analysis.summary` into
`results/summary.md` (means) and `results/per_run.csv` (single runs). Forecast errors are in
`results/forecast_cv_summary.csv`. Times are simulated unless stated otherwise.

## Comparison with the design targets

Targets are from Assignment 2, tables 17 and 18. Values are means over 3 runs on the surge day.

| Target | Fixed | Reactive 50 % | Reactive 30 % (tuned) | Predictive | Predictive meets it? |
|---|---:|---:|---:|---:|---|
| p95 latency < 300 ms (successful requests) | 21.79 ms | 304.16 ms | 63.78 ms | 123.14 ms | Yes, in all 3 runs |
| About 0 % of time under-provisioned | 0 % | 4.74 % | 0.30 % | 0 % | Yes, in all 3 runs |
| 24 % fewer pod-hours than reactive (50 %) | 60.68 | 38.61 | 64.43 | 42.37 | **No: 9.7 % more** |
| At most 2 scaling reversals per hour | 0 | 0.42 | 0.36 | 0.48 | Yes |
| Forecast MAPE at most 15 % | – | – | – | 5.76 % (F_max) | Yes on the surge day, no in the burst |

"Under-provisioned" means demand was above ready pods x 35 req/s. F_max is the highest rate in the next 15
minutes, which is the value the policy engine uses. In offline cross-validation the seasonal-naive model had
a per-minute MAPE of 4.29 %.

Failed requests were 0 % for fixed, tuned and predictive, and 0.81 % for the 50 % HPA.

## Surge day (Wednesday 09:00-14:30)

![Ready pods, latency and failures on the surge day, run 1 of 50 % reactive and predictive](../results/figures/fig_surge_day.png)

| Run | Failed requests | p95 | Minutes below capacity | Pod-hours |
|---|---:|---:|---:|---:|
| Reactive 1 | 1.29 % | 424.95 ms | 17 | 40.15 |
| Reactive 2 | 0.19 % | 176.65 ms | 12 | 39.62 |
| Reactive 3 | 0.94 % | 310.90 ms | 18 | 36.05 |
| Tuned 1 | 0 % | 57.34 ms | 0 | 64.47 |
| Tuned 2 | 0 % | 57.97 ms | 3 | 64.47 |
| Tuned 3 | 0 % | 76.04 ms | 0 | 64.35 |
| Predictive 1 | 0 % | 141.69 ms | 0 | 42.77 |
| Predictive 2 | 0 % | 137.93 ms | 0 | 42.30 |
| Predictive 3 | 0 % | 89.79 ms | 0 | 42.03 |
| Fixed reserve 1 | 0 % | 34.78 ms | 0 | 60.68 |
| Fixed reserve 2 | 0 % | 17.91 ms | 0 | 60.68 |
| Fixed reserve 3 | 0 % | 12.68 ms | 0 | 60.68 |

Demand climbs from about 50 to 180 req/s between 09:54 and 10:00. The predictive floor started rising at
about 09:41-09:43, so 8 or 9 pods were ready when the surge arrived. The 50 % reactive runs had created only 3 or 4
pods by 10:00, and were below capacity for most of the time until 10:08-10:13.

The 50 % reactive mean hides a wide spread: run 2 met the 300 ms target and the other two did not.

### Tuned reactive against predictive

The 30 % target is the stronger baseline, because it fixes the weakness of the 50 % HPA without any forecast.

| | Reactive 30 % (tuned) | Predictive |
|---|---:|---:|
| Failed requests | 0 % | 0 % |
| p95 latency | 63.78 ms | 123.14 ms |
| Minutes below capacity (mean) | 1.0 | 0 |
| Pod-hours | 64.43 | 42.37 |
| Pods before the surge (09:15-09:39) | about 5 | 3 |
| Pods on the plateau (10:30-13:30) | 14 | 8.9 |

* **Reliability is the same.** Neither had a failed request in any run. Tuned run 2 was below capacity for 3 minutes
  around 10:00, but no request failed.
* **Latency is better with tuning.** Both are well under the 300 ms target.
* **Cost is better with prediction.** The tuned HPA keeps about five pods instead of three on normal demand. That spare
  capacity absorbs the start of the surge, but it is paid for all day. It also used 6 % more pod-hours than the fixed
  reserve, so on this surge day it saved nothing compared with not scaling at all.
* **The tuned HPA reached its limit.** It stayed at 14 pods, the `maxReplicas` value, for the whole plateau. Average CPU
  use there was 26 % (runs 2 and 3), already below the 30 % target, so the limit probably did not hold it back for long.

Only targets of 30 % and 50 % were tested. A target in between might also avoid failures with fewer pod-hours than 30 %.
Monthly costs are in [economics.md](economics.md).

### Why the 24 % saving did not appear

* **The floor only adds pods.** It sets the HPA's `minReplicas`, so the HPA can go above it but not below. With
  the same 50 % CPU target in both policies, the floor cannot remove pods that the HPA wants.
* **Predictive and the 50 % HPA settle at the same size.** From 10:30 to 13:30 they created almost the same number of
  pod-hours: 26.8 predictive and 26.5 reactive. That plateau is most of the run, so there was little left to save.
* **Predictive pays for its lead time.** Most of the gap comes from 09:45-10:30, when predictive already has its
  pods and reactive is still catching up. Reactive is cheaper there because it is not serving the demand.

Part of the gap is also how pod-hours are counted. `pod_hours` counts *ready* pods, and the reactive runs had
many pods that existed but were not ready. Counting every *created* pod (the `replicas` column), the means are
42.63 predictive and 40.24 reactive, so predictive used 5.9 % more. The sign does not change.

Against the fixed reserve (3 runs), predictive used 30 % fewer pod-hours with no failures in either case.

A real saving over the 50 % HPA would probably need a higher HPA CPU target, with the floor covering the surge. This
was not tested.

## Unforecast burst (Thursday, x3.5 from 11:45 to 12:05)

![Ready pods and latency during the burst, run 1 of each policy](../results/figures/fig_spike.png)

| Run | Failed requests | p95 | Minutes below capacity |
|---|---:|---:|---:|
| Reactive 1 | 20.81 % | 4299.78 ms | 51 |
| Reactive 2 (repeated) | 13.64 % | 2976.04 ms | 24 |
| Predictive 1 | 8.32 % | 1517.50 ms | 14 |
| Predictive 2 | 6.50 % | 2411.62 ms | 18 |
| Predictive 3 | 7.36 % | 1406.30 ms | 9 |
| Predictive 4 | 7.31 % | 1762.60 ms | 18 |

Predictive 3 and 4 are later runs of the same policy on a newer control-plane build (`spike_predictive_cp05`), with
different random traffic. Runs 1 and 2 use the same traffic for both policies.

The reactive policy here is the 50 % HPA. The tuned HPA was not tested on the burst.

The first reactive run 2 was excluded and repeated. Its HPA ran with `minReplicas` = 3, left over from an earlier
predictive run, so it was not a pure reactive baseline. The repeated result is close to it (13.64 % against 13.93 %).
The original data and the reason are in `results/runs_excluded/`.

Both policies fail here. Predictive failed fewer requests (7.38 % on average over 4 runs, against
17.22 % over 2), but the timelines
do not show that the forecast caused this:

* **The forecast fell at first.** It dropped from about 47 req/s to 13 in run 1 and 28 in the others during the burst.
  The observed rate counts served requests, so it falls when pods are overloaded.
* **The HPA reacted before the floor.** It asked for more pods 4 to 7 minutes into the burst. The floor rose after 15
  to 20 minutes in runs 1, 3 and 4, and did not rise at all in run 2. It was never above what the HPA already wanted.
* **Reactive run 1 was already in trouble.** The HPA had scaled down to 1 pod, too few for the normal load of about
  48 req/s, and 701 requests failed before the burst began. In the predictive runs the floor kept 3 pods.

With so few runs, the difference could be chance. We do not have a confirmed explanation for it.

### Known flaw: the fallback resets the floor when it is needed

When the rolling forecast error passes 25 %, the policy engine assumes the forecast is bad and resets the floor to
1 pod. An unexpected rise in demand also causes a high error, so the floor can disappear under load:

* **Burst run 1:** the reset came 18 minutes into the 20-minute burst, after the floor had finally reached 6.
* **Burst run 2:** the reset came 25 minutes after the burst started, which is 5 minutes after it ended.
* **Surge-day predictive run 3:** the floor dropped from 9 to 1 at about 10:10, during the surge, and recovered
  about 7 minutes later. The HPA kept enough pods running, so no requests failed.

### The fix did not reduce failures

The fix holds the floor while demand is *above* the forecast. It is a separate variant (`hold`), and the default policy is
unchanged. Each run uses the same traffic as the default run in the same row:

| Burst | Failed, default | Failed, with fix | p95, default | p95, with fix |
|---|---:|---:|---:|---:|
| Run 1 | 8.32 % | 6.84 % | 1517.50 ms | 1811.19 ms |
| Run 2 | 6.50 % | 12.45 % | 2411.62 ms | 2827.57 ms |

One run improved and the other got worse, so there is **no evidence of a benefit**. The timelines show why:

* **The fix did what it should.** The floor was no longer reset during the burst. It rose to 4 and 5 and was released
  15 to 26 minutes after the burst ended.
* **But it acted too late to matter.** The floor rose 17 minutes into the burst in run 1, and 6 minutes after it had ended
  in run 2. The HPA had already asked for more pods by then, and at least 99 % of the failures had already happened.
* **It has a cost afterwards.** In run 2 the held floor kept 5 pods running after the burst, where the default run
  went back to 3.

On the surge day the variant was run once (`predictive_hold`): 2 of 243,908 requests failed, with 45.12 pod-hours. Its
overall p95 was low (47.70 ms), but p95 was above 300 ms for 10 minutes in a row at the start of the surge (09:54 to
10:03), and two container restarts were recorded at 10:01 and 10:06. None of the three default runs had such a period. The fix was not
active then, only briefly at 09:24-09:30, so this run does not show an effect of the fix in either direction. The 4
minutes below capacity were at the start of the run, before the surge.

The fix corrects the fallback logic, but the larger problem is that the forecast uses *served* requests, which fall when
pods are overloaded. Measuring offered demand instead might help. This was not tested.

### Which model was used in the burst

The control plane picks the model with the lower recent error. In the four burst runs that recorded the choice, it used
Holt-Winters for 18 % to 40 % of the whole run.

## Forecaster failure (control plane stopped at 09:30)

![Pods and HPA minimum after the control plane is stopped](../results/figures/fig_failure.png)

In both runs the HPA minimum was back at 1 within about one minute, inside the 2-minute limit. The HPA then
scaled alone: 1.07 % of requests failed on average, with 20.5 minutes below capacity. The system loses the benefit
of the forecast but keeps scaling.

The 52.4 % forecast error listed for this scenario in `summary.md` is not a model result. It compares demand
with the last forecast made before the shutdown.

## Forecast quality

| Model (offline cross-validation) | MAPE | F_max error |
|---|---:|---:|
| Seasonal-naive | 4.29 % | 3.56 % |
| SARIMA (fewer origins) | 8.76 % | 9.40 % |
| Daily Holt-Winters | 30.69 % | 29.99 % |

The Holt-Winters error does not come from missing the surge. The model forecast 3.1 to 4.6 times **too much** during it.
The cause is our implementation: the daily shape is never updated (gamma = 0), so the forecast compares different
weekdays. See [forecasting.md](forecasting.md).

**Real traffic.** We also tried the seasonal-naive model offline on the NASA web trace, where it was worse than assuming
that the last 15 minutes continue:

| F_max error | July 1995 | August 1995 |
|---|---:|---:|
| Seasonal-naive | 24.28 % | 29.80 % |
| Last 15 minutes continue | 17.57 % | 25.36 % |

**PredictScale was not validated on real traffic.** The autoscaler never ran on this trace. See
[nasa-trace.md](nasa-trace.md).

## Ready pods dropping to 0

In every 50 % reactive, burst and failure run, ready pods fell to 0 for part of the overload while the pods still
existed. This makes the shortfall worse, because the remaining traffic has nowhere to go. It did not happen in the
tuned, predictive or fixed runs on the surge day.

**Cause.** The app answers health probes from the same single-threaded process as the requests, so overloaded pods answer
too slowly. The five burst runs that recorded restarts all show the same order:

| Burst run | All pods unready from | First container restart | Restarts by 12:06 |
|---|---:|---:|---:|
| Reactive 2 (repeated) | 11:47 | 11:51 | 7 |
| Predictive 3 | 11:47 | 11:52 | 3 |
| Predictive 4 | 11:47 | 11:51 | 10 |
| With fix 1 | 11:46 | 11:51 | 4 |
| With fix 2 | 11:47 | 11:52 | 7 |

* **First, pods stop being ready.** This happened 1 to 2 minutes into the burst, with no restart yet. So the first drop is
  not caused by restarts.
* **Then containers restart,** about 5 minutes later (about 20 seconds of real time). That takes away more capacity.
  The steady-demand, fixed and tuned runs that recorded restarts had none.

**Separate tests on a different machine** point to the probes as the cause. They are not part of `results/`, there was
only one run per setting (two for the original), and failure rates varied too much to compare. They used a reactive surge
of 45 simulated minutes, and the pod events showed readiness timeouts first and liveness restarts after them:

| Probe settings | Time with 0 ready pods (real time) | Container restarts |
|---|---:|---|
| Original (1 s timeout) | 31 s and 80 s | Yes |
| Liveness relaxed | 1 s | No |
| Liveness and readiness relaxed | 0 s | No |

The 80 s run was disturbed by other jobs on that machine. We have not shown that relaxed probes reduce failed requests.

## Limitations

* **Synthetic traffic.** The weekly surge is built to repeat, which suits a seasonal model. Real traffic will be
  harder to forecast.
* **Compressed time.** Kubernetes control loops do not speed up with the 12x clock. HPA delay is therefore longer
  in simulated time than on a real cluster, which favours the predictive policy.
* **Few runs.** There are 1 to 4 per scenario, so we report no significance tests.
* **Two reactive settings.** Only CPU targets of 30 % and 50 % were tested, and the 30 % one not on the burst.
* **CPU use is not available for every run.** It was recorded properly only from the follow-up runs onward (fixed 2 and
  3, tuned 2 and 3, the repeated reactive burst run, the demand-level runs and all runs on the newer build). We therefore do not compare CPU use between
  predictive and the 50 % HPA.
* **Small setup.** One stateless app, with pods of 200m CPU, on a local cluster that shares a laptop with the load
  generator.
