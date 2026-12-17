# Economic and revenue model validation

This document revisits the economic model of Assignment 2 using the prototype's measurements
(Deliverable 3, section 3.5).

**What changed.** Assignment 2 estimated that PredictScale would cost a customer 9.9 % less than a reactive autoscaler.
The measurements do not confirm that against the standard setting, but they show a saving against a reactive setup
that also had no failed requests:

| PredictScale compared with | Monthly cost | Same failed requests? |
|---|---|---|
| Reactive, 50 % CPU target | **8.6 % more** | No. Reactive failed 0.81 % of requests on the surge day |
| Reactive, 30 % CPU target ("tuned") | **27.6 % less** | Yes, no failed requests in either |
| Fixed reserve sized for the peak | **74.6 % less** | Yes, no failed requests in either |

So the case for PredictScale is **reliability at a lower price**, not the lowest price. The provider still breaks even at
33 customers.

## What was measured and what was not

* **Measured:** pod-hours and failed requests on the local prototype, over a 5.5-hour simulated surge day (3 runs per
  policy); pods at low, normal and peak demand; CPU and memory used by PredictScale itself.
* **Calculated:** monthly costs, by pricing those measurements with the AWS list prices in Assignment 2, Appendix A.
  The prototype runs on a laptop, so no cloud bill exists.
* **Not measured:** the provider's business. Customer numbers, staff time and most provider infrastructure are still
  Assignment 2 estimates.

Customer figures and the break-even come from `python -m analysis.cost`, which also lists every assumption. The
"reference workload" is the Assignment 2 customer: 300 to 6,000 requests per second and 25,000 users. The prototype
runs at 3 % of that demand, and its pod counts are scaled up linearly.

## Initial estimate and updated value

| Item | Assignment 2 | Updated | Why it changed |
|---|---:|---:|---|
| Predictive pod-hours per month | 13,009 | 20,207 | The estimate let predictive run pods at 75 % load. In the prototype the HPA still aims for 50 % and keeps more pods. |
| Reactive pod-hours per month | 17,199 | 19,800 | Mostly low demand: the one-pod minimum is scaled up to about 12 pods, where Assignment 2 used 6. |
| Predictive customer cost per month | $572.14 | $784.93 | More node-hours, for both reasons above. |
| Reactive customer cost per month | $635.04 | $723.02 | More node-hours at low demand. |
| Tuned reactive cost per month | not estimated | $1,084.13 | New baseline, added to test a reactive setup that does not fail. |
| Fixed reserve cost per month | $2,876.20 | $3,086.44 | The reserve is 11 prototype pods, which scale to 43 nodes. Assignment 2 used 40. |
| Agent cost per month | $7.01 | $0.48 | Measured use is 6.6m CPU and 57 MiB, far below the assumed tenth of a node. |
| Predictive saving against reactive (50 %) | 9.9 % | -8.6 % | Predictive uses slightly more nodes, and the customer also pays the fee. |
| Predictive saving against fixed reserve | 80.1 % | 74.6 % | Predictive costs more than estimated. |
| Predictive cost per million requests | $0.18 | $0.25 | Follows the monthly cost. |
| Break-even | 33 customers | 33 customers | Recomputed from the same inputs. The prototype gives no new data on them. |

The target of at least 10 % lower cost than a reactive baseline (NFR5) is **not met** against the 50 % setting that
Assignment 2 used as its baseline. It is met against the tuned setting.

## Customer view

Monthly cost for the reference workload, scaling-related costs only:

| | Fixed reserve | Reactive 50 % | Reactive 30 % (tuned) | Predictive | On-premises |
|---|---:|---:|---:|---:|---:|
| Worker nodes | $3,013.44 | $650.02 | $1,011.13 | $662.45 | – |
| Kubernetes control plane | $73.00 | $73.00 | $73.00 | $73.00 | – |
| PredictScale fee and agent | – | – | – | $49.48 | – |
| **Total** | **$3,086.44** | **$723.02** | **$1,084.13** | **$784.93** | **$1,480.00** |
| Per million requests | $1.00 | $0.23 | $0.35 | $0.25 | $0.48 |
| Per user (25,000) | $0.123 | $0.029 | $0.043 | $0.031 | $0.059 |
| Failed requests on the surge day | 0 % | 0.81 % | 0 % | 0 % | not measured |

On-premises figures are the Assignment 2 estimate. The other columns are means of three runs each.

**What the customer gets**

* **Against a standard reactive autoscaler:** it costs $61.91 more per month and removed the failed requests on the
  forecast surge. We have not put a money value on those failures, so whether that pays off depends on what a failed
  request costs the customer.
* **Against a tuned reactive autoscaler:** it saves $299.20 per month with the same number of failed requests, none. The
  tuned setup avoids failures by keeping spare pods running all day, not only during the surge. Those spare pods also made
  it faster: 95 % of requests finished within 57 to 76 ms, against 123 ms on average for predictive. The estimated $600
  onboarding cost is covered in about two months.
* **Against a fixed reserve:** it saves $2,301.51 per month, which covers onboarding in the first month.

**Cautions**

* Only the 30 % and 50 % targets were tested. A target in between might also avoid failures at a lower cost than 30 %,
  which would make the saving smaller.
* We assume the 30 % autoscaler runs one pod at low demand. The measured load there was already 30 % of a pod, so it might
  need two. That would make it more expensive, and the saving larger.
* The saving depends on a surge that can be forecast. In the burst that was not forecast, predictive failed requests too
  ([results.md](results.md)), and on a real web trace our forecast was worse than a simple one
  ([nasa-trace.md](nasa-trace.md)).

**Why a lower fee would not make it the cheapest.** Even with no fee and no agent cost, predictive uses $12.43 more in
nodes than reactive at 50 %. Going below that would need the HPA to run pods at a higher load between surges, which we
have not tested.

### Cost at low and peak demand

Measured with the predictive policy and scaled to the reference workload (`results/levels_table.md`). Includes nodes and
the Kubernetes control plane, but not the PredictScale fee:

| | Low | Normal | Peak |
|---|---:|---:|---:|
| Cost per hour | $0.484 | $1.252 | $3.460 |
| Cost per million requests | $0.446 | $0.225 | $0.159 |

Worker-node cost per hour for each policy, from the surge-day runs at normal and peak demand. The peak figure for
predictive differs slightly from the table above because it comes from different runs (8.9 pods on average instead of 9):

| Demand | Fixed reserve | Reactive 50 % | Reactive 30 % (tuned) | Predictive |
|---|---:|---:|---:|---:|
| Low (300 req/s) | $4.128 | $0.384 | $0.384 | $0.384 |
| Normal (1,600 req/s) | $4.128 | $1.147 | $1.952 | $1.152 |
| Peak (6,000 req/s) | $4.128 | $3.292 | $5.280 | $3.335 |

* The fixed reserve costs the same at all times, so each request is about 20 times more expensive at low demand than
  at peak. With any autoscaler the cost follows demand.
* At peak the tuned autoscaler costs more than the fixed reserve, because it runs at its 14-pod limit.
* Low demand was measured for predictive only. We assume the other autoscalers also run one pod there. The low figure is
  probably too high for all three, because the spare part of that single pod is scaled up too.

### At prototype scale

A customer as small as the prototype (3 % of the reference demand) would fit on the two-node minimum under every
policy. Nodes and control plane would cost $213.16 per month each time, and predictive would add $19.48 for the
Starter plan and agent. **Autoscaling saves nothing at this size**, so PredictScale only suits larger workloads.

## Provider view

### Operating cost

Monthly cost from Assignment 2, table 33, grouped by type:

| | 20 customers | 60 customers | 120 customers |
|---|---:|---:|---:|
| Compute (Kubernetes and nodes) | $283.24 | $283.24 | $423.40 |
| Database and storage | $58.41 | $72.59 | $100.76 |
| Network | $90.40 | $96.07 | $113.25 |
| Logs and security | $33.00 | $39.00 | $48.00 |
| Card fees | $28.60 | $88.39 | $190.34 |
| Staff | $900.00 | $1,500.00 | $2,400.00 |
| **Total** | **$1,393.64** | **$2,079.29** | **$3,275.75** |

Staff is the largest cost at every size (65 % to 73 %), and it is an assumption. Infrastructure matters much less, so
errors in the cloud prices would change the result only a little.

**Measured resource use.** The prototype runs one control plane per customer. It used 8.1m CPU and 141 MiB on average, and
196 MiB at most (`results/platform_usage.md`). For 60 customers that is about 0.5 CPU cores and 11.5 GiB, which fits on
the three nodes Assignment 2 planned (4.8 usable cores, 24 GiB). Two points need care:

* The prototype *reserves* 100m CPU per control plane, or 6 cores for 60 customers. That would not fit, so the
  reservation would have to be lowered towards the measured use.
* Memory, not CPU, would limit how many customers fit on a node.

The CPU figure is probably high, because the forecast runs 12 times more often in compressed time.

### Pricing and revenue

| Plan | Monthly fee | Included pod-hours | Customers (of 60) |
|---|---:|---:|---:|
| Starter | $19 | 3,650 | 33 |
| Pro | $49 | 21,900 | 21 |
| Enterprise | $199 | – | 6 |

| | 20 customers | 60 customers | 120 customers |
|---|---:|---:|---:|
| Revenue | $953.33 | $2,946.36 | $6,344.67 |
| Operating cost | $1,393.64 | $2,079.29 | $3,275.75 |
| **Profit** | **-$440.31** | **$867.07** | **$3,068.92** |

Revenue at 20 and 120 customers is worked back from the 3 % card fee in table 33. Usage per customer differs between
the three cases, as in Assignment 2.

The measured usage does not change revenue, but it leaves little room. The reference customer needs 20,207 pod-hours a
month, not the 13,000 assumed. That is 92 % of the Pro allowance, so usage can grow by only about 8 % before the customer
pays extra.

### Break-even and payback

* **Break-even is 33 customers**, the same as in Assignment 2.
* **It is sensitive to revenue.** If each customer paid 25 % less on average, for example through discounts,
  break-even would rise to 53 customers.
* **Payback of the $23,980 initial investment** would take about 28 months at a steady 60 customers, or about 8 months
  at 120. The time needed to reach those numbers is not included.

The larger risk is demand. Customers who accept a few failed requests during surges can use the free autoscaler built into
Kubernetes for less. The market is customers with predictable surges who need reliability and now pay for it with a
fixed reserve or a low CPU target. We have no data on how many there are.

## Limitations

* The month is built from one type of surge day, with 8 surges, and the same prices and demand levels as Assignment 2.
* Scaling from the prototype to the reference workload is assumed to be linear and was not tested.
* Traffic is synthetic and time is compressed 12x. See [results.md](results.md) for the effect on the measurements.
* PredictScale's own use was measured over 1.33 hours of real time, with one customer.
