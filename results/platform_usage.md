# Resource use by component (Deliverable 3, section 3.2)

Prometheus/cAdvisor, 1.33 h window covering the Low/Normal/Peak runs (predictive policy active). `demo/app` totals are summed over all app pods.

| namespace    | container                          |   cpu_mean_m |   cpu_max_m |   mem_mean_mib |   mem_max_mib | cpu_request   | mem_request   | cpu_limit   | mem_limit   |
|:-------------|:-----------------------------------|-------------:|------------:|---------------:|--------------:|:--------------|:--------------|:------------|:------------|
| demo         | app                                |        340   |       933.4 |          172.4 |         357.3 | 200m          | 96Mi          | 200m        | 192Mi       |
| kube-system  | coredns                            |          4.7 |         8.6 |           46.8 |          48.7 | 100m          | 70Mi          | -           | 170Mi       |
| kube-system  | etcd                               |         19.8 |        31.1 |           48   |          49.2 | 100m          | 100Mi         | -           | -           |
| kube-system  | kindnet-cni                        |          1.2 |         4.2 |           33.1 |          35.8 | 100m          | 50Mi          | -           | -           |
| kube-system  | kube-apiserver                     |         52.8 |        79.3 |          309.5 |         312.8 | 250m          | -             | -           | -           |
| kube-system  | kube-controller-manager            |         13.2 |        22   |           66.6 |          74.6 | 200m          | -             | -           | -           |
| kube-system  | kube-proxy                         |          1.2 |         5.7 |           47.6 |          48.2 | -             | -             | -           | -           |
| kube-system  | kube-scheduler                     |          6.8 |        10.3 |           27   |          27.4 | 100m          | -             | -           | -           |
| kube-system  | metrics-server                     |          2.9 |         5   |           22.6 |          23.1 | 100m          | 200Mi         | -           | -           |
| monitoring   | grafana                            |          4.1 |         8.8 |           84.4 |          84.8 | 50m           | 128Mi         | -           | -           |
| monitoring   | grafana-sc-dashboard               |          0.4 |         1.6 |           71   |          71   | -             | -             | -           | -           |
| monitoring   | kube-state-metrics                 |          1.6 |         3.2 |           27   |          28.6 | -             | -             | -           | -           |
| monitoring   | prometheus-server                  |         24.4 |        85.6 |          379.5 |         403.8 | 100m          | 256Mi         | -           | -           |
| monitoring   | prometheus-server-configmap-reload |          0.1 |         0.4 |            8.2 |           8.4 | -             | -             | -           | -           |
| predictscale | agent                              |          6.6 |        18.8 |           56.6 |          88.7 | 50m           | 64Mi          | -           | 256Mi       |
| predictscale | controlplane                       |          8.1 |        89.6 |          140.6 |         195.7 | 100m          | 256Mi         | -           | 512Mi       |
