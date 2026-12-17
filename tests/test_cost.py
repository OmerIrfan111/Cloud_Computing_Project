"""Tests for analysis/cost.py: it must reproduce Assignment 2 when given Assignment 2 inputs."""
import pytest

from analysis import cost


def test_requests_per_month_match_table_23():
    # $2,876.20 per month at $0.93 per million requests
    assert 2876.20 / (cost.requests_per_month() / 1e6) == pytest.approx(0.93, abs=0.005)


def test_nodes_are_whole_with_a_minimum_of_two():
    assert cost.nodes_for([0, 6, 7, 120], 3).tolist() == [2, 2, 3, 40]


def test_month_reproduces_table_32_when_the_window_holds_no_extra_pods():
    steady = {"low": 2, "normal": 11, "peak": 40}
    window = 3.5 * 40 + 2.0 * 11                    # 5.5 h: 3.5 h at peak, 2 h at normal
    assert cost.month(5.5, window, steady) == pytest.approx(5854.6)


def test_month_adds_the_window_excess_once_per_surge():
    steady = {"low": 2, "normal": 11, "peak": 40}
    window = 3.5 * 40 + 2.0 * 11
    assert cost.month(5.5, window + 10, steady) - cost.month(5.5, window, steady) == pytest.approx(80)


@pytest.mark.parametrize("n, revenue, total", [(30, 1473.18, 1565.91), (33, 1620.50, 1617.24),
                                              (36, 1767.82, 1668.58), (60, 2946.36, 2079.29)])
def test_provider_reproduces_table_35(n, revenue, total):
    r, c = cost.provider(n)
    assert r == pytest.approx(revenue, abs=0.02) and c == pytest.approx(total, abs=0.02)


def test_break_even_matches_assignment_2():
    assert cost.break_even() == 33
    assert cost.break_even(cost.REVENUE_PER_CUSTOMER * 0.75) > 33


def test_fixed_reserve_pod_hours_are_constant_all_month():
    fixed = cost.customer("ready", reference=False).loc["fixed"]
    assert fixed["pod-hours"] == pytest.approx(cost.FIXED_PODS * cost.MONTH_H)


def test_agent_cost_uses_the_larger_share():
    month = cost.NODE_PRICE * cost.MONTH_H
    assert cost.node_share_month(160, 0) == pytest.approx(0.1 * month)          # CPU: 160m of 1.6 vCPU
    assert cost.node_share_month(160, 4096) == pytest.approx(0.5 * month)       # memory: 4 of 8 GiB
    assert 0 < cost.agent_month() < cost.A2_AGENT_MONTH


def test_steady_level_costs_match_the_levels_table():
    # analysis/levels.py prices the same pod counts on its own, including $0.10/h for the control plane
    lv = cost.pd.read_csv(cost.ROOT / "results/levels_per_run.csv").groupby("level").cost_ref_per_h.mean()
    ref = cost.customer("ready", reference=True).loc["predictive"]
    for level in ("Low", "Normal", "Peak"):
        hourly = ref[f"{level.lower()} nodes"] * cost.NODE_PRICE + cost.EKS_PRICE
        assert hourly == pytest.approx(lv[level], rel=0.02)
