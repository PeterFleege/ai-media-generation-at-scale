from datetime import datetime, timedelta

from school_portraits.batch_jobs import Order
from school_portraits.brief import school_brief
from school_portraits.homework import (
    SUMMARY_KEYS,
    Limits,
    build_summary,
    elapsed_minutes,
    gpu_cost_usd,
    judge_cost_usd,
    pass_rate_reason,
    peak_parallel,
    stop_reason,
)
from school_portraits.module2 import LLMPrice

T0 = datetime(2026, 12, 20, 10, 0)


def at(minutes: float) -> datetime:
    return T0 + timedelta(minutes=minutes)


LIMITS = Limits(budget_usd=10.0, deadline_min=120, min_pass_rate=0.5)


def test_stop_reason_budget_deadline_and_ok():
    assert stop_reason(LIMITS, 30, 2.0) is None
    assert str(stop_reason(LIMITS, 30, 10.0)).startswith("budget")
    assert str(stop_reason(LIMITS, 120, 2.0)).startswith("deadline")


def test_pass_rate_reason():
    assert pass_rate_reason(LIMITS, 5, 10) is None
    assert str(pass_rate_reason(LIMITS, 4, 10)).startswith("pass rate")
    assert pass_rate_reason(LIMITS, 0, 0) is None  # nothing reviewed yet


def test_peak_parallel_counts_overlap_and_back_to_back():
    assert peak_parallel([(at(0), at(10)), (at(10), at(20))]) == 1  # sequential
    assert peak_parallel([(at(0), at(10)), (at(5), at(15))]) == 2
    assert peak_parallel([(at(0), at(30)), (at(5), at(15)), (at(6), at(8))]) == 3


def test_gpu_cost_is_elapsed_hours_times_rate():
    windows = {"a": (at(0), at(60)), "b": (at(60), at(90))}  # 1.5 GPU-hours in total
    assert gpu_cost_usd(windows, 0.85) == 1.275


def test_judge_cost_sums_tokens():
    reviews = [{"tokens_in": 1_000_000, "tokens_out": 0}, {"tokens_in": 0, "tokens_out": 1_000_000}]
    assert judge_cost_usd(reviews, LLMPrice(input_per_m=0.10, output_per_m=0.30)) == 0.4


def test_summary_matches_homework_template_and_counts_redraws():
    summary = build_summary(
        records=200, completed_records=200, outcome="", job_ids=["j1", "j2"],
        peak_parallel_jobs=1, actual_wall_min=95.5, total_cost_usd=3.21,
        accepted_illustrations=120, reviewed_illustrations=200,
        completed_before_interruption=["k03", "k01", "k02"],
        generated_on_resume=["k04", "k05", "k03"],
    )  # fmt: skip
    assert list(summary) == SUMMARY_KEYS
    assert summary["regenerated_count"] == 1  # k03 is on both lists
    assert summary["completed_before_interruption"] == ["k01", "k02", "k03"]


def test_brief_uses_only_a_few_visible_traits():
    order: Order = {
        "prompt": "A scene.",
        "visible_traits": "red hair, glasses, freckles, braces, a hat",
    }
    brief = school_brief(order)
    assert "red hair, glasses, freckles" in brief and "braces" not in brief
    assert "Must not show: clear logos." in brief


def test_elapsed_minutes_counts_from_first_job():
    windows = {"a": (at(5), at(20)), "b": (at(30), at(40))}
    assert elapsed_minutes(windows, now=at(65)) == 60
