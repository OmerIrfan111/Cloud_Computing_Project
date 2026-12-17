# Low / Normal / Peak demand (Deliverable 3, section 3.3)

Predictive policy (floor + reactive HPA), synthetic traffic, 12x time compression. Means over runs; last 120 simulated minutes of each run. Users = offered req/s / 0.5 (Assignment 2, section 1.7). Costs: Assignment 2 AWS prices (m5.large $0.096/h, EKS $0.10/h, at least 2 nodes), worker nodes + EKS only. Per-run values: `results/levels_per_run.csv`.

| Performance metric                                     | Low (2 runs)                           | Normal (2 runs)                        | Peak (2 runs)                          |
|:-------------------------------------------------------|:---------------------------------------|:---------------------------------------|:---------------------------------------|
| Number of users (prototype; reference workload)        | 18; 603                                | 93; 3,096                              | 362; 12,066                            |
| Requests processed (120 sim-min window)                | 5,424 (0.00 % failed)                  | 27,815 (0.00 % failed)                 | 108,834 (0.00 % failed)                |
| CPU utilization (of requested CPU, app pods)           | 30 % (0.06 cores)                      | 38 % (0.23 cores)                      | 43 % (0.77 cores)                      |
| Memory utilization (per pod, of 192 MiB limit)         | 17 % (33 MiB; 33 MiB total)            | 17 % (32 MiB; 97 MiB total)            | 17 % (32 MiB; 291 MiB total)           |
| Containers (app pods, mean and range; +2 PredictScale) | 1.0 (1-1)                              | 3.0 (3-3)                              | 9.0 (8-9)                              |
| Response time p50 / p95 (successful requests)          | 9 / 15 ms                              | 8 / 32 ms                              | 7 / 90 ms                              |
| Throughput (successful requests per second)            | 9.0 req/s                              | 46.4 req/s                             | 181.3 req/s                            |
| Estimated operating cost, prototype scale (AWS)        | $0.292/h                               | $0.292/h                               | $0.292/h                               |
| Estimated operating cost, reference workload           | $0.484/h ($0.446 per million requests) | $1.252/h ($0.225 per million requests) | $3.460/h ($0.159 per million requests) |
