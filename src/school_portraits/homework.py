"""Run limits, timing, cost and the summary.json for Homework 3. Pure functions, no Nebius calls
except `job_windows`, which reads Job metadata through the course helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from school_portraits.batch_jobs import SpotBatch
from school_portraits.module2 import LLMPrice
from school_portraits.spot_resume import finished_time, job_info

Window = tuple[datetime, datetime]


@dataclass(frozen=True)
class Limits:
    """Chosen BEFORE launch. If one is hit, stop and report how far the run got."""

    budget_usd: float
    deadline_min: float
    min_pass_rate: float  # judge passes / reviewed pictures, 0-1


def stop_reason(limits: Limits, elapsed_min: float, spent_usd: float) -> str | None:
    """The reason to stop launching new work, or None to carry on."""
    if spent_usd >= limits.budget_usd:
        return f"budget: spent ${spent_usd:.2f} of ${limits.budget_usd:.2f}"
    if elapsed_min >= limits.deadline_min:
        return f"deadline: {elapsed_min:.0f} of {limits.deadline_min:.0f} minutes used"
    return None


def pass_rate_reason(limits: Limits, accepted: int, reviewed: int) -> str | None:
    if reviewed and accepted / reviewed < limits.min_pass_rate:
        return (
            f"pass rate: {accepted}/{reviewed} = {accepted / reviewed:.0%}, "
            f"below the {limits.min_pass_rate:.0%} minimum"
        )
    return None


def peak_parallel(windows: list[Window]) -> int:
    """The most Jobs that were running at the same moment (sweep line over start/end events)."""
    # at equal times, process the end (-1) before the start (+1)
    events = sorted([(start, 1) for start, _ in windows] + [(end, -1) for _, end in windows])
    running = peak = 0
    for _, step in events:
        running += step
        peak = max(peak, running)
    return peak


def job_windows(
    batch: SpotBatch, jobs: dict[str, str], *, interrupted_label: str
) -> dict[str, Window]:
    """Create-to-finish time of every Job. Includes waits, as the homework asks."""
    windows = {}
    for label, job_id in jobs.items():
        job = job_info(job_id)
        created = datetime.fromisoformat(job["metadata"]["created_at"])
        fallback = "before-resume.json" if label == interrupted_label else None
        windows[label] = (created, finished_time(batch, label, job, fallback_key=fallback))
    return windows


def elapsed_minutes(windows: dict[str, Window], now: datetime | None = None) -> float:
    """Minutes since the first Job was created, counting every wait (for the deadline limit)."""
    start = min(s for s, _ in windows.values())
    return ((now or datetime.now(UTC)) - start).total_seconds() / 60


def wall_minutes(windows: dict[str, Window]) -> float:
    start = min(s for s, _ in windows.values())
    end = max(e for _, e in windows.values())
    return round((end - start).total_seconds() / 60, 2)


def gpu_cost_usd(windows: dict[str, Window], spot_rate: float) -> float:
    """One GPU per Job, billed for its whole create-to-finish time. Includes the interrupted Job."""
    hours = sum((end - start).total_seconds() for start, end in windows.values()) / 3600
    return round(hours * spot_rate, 4)


def judge_cost_usd(reviews: list[dict[str, Any]], price: LLMPrice) -> float:
    return round(sum(price.cost(r.get("tokens_in", 0), r.get("tokens_out", 0)) for r in reviews), 6)


SUMMARY_KEYS = [
    "records", "completed_records", "outcome", "job_ids", "peak_parallel_jobs", "actual_wall_min",
    "total_cost_usd", "accepted_illustrations", "reviewed_illustrations",
    "completed_before_interruption", "generated_on_resume", "regenerated_count",
]  # fmt: skip


def build_summary(
    *,
    records: int,
    completed_records: int,
    outcome: str,
    job_ids: list[str],
    peak_parallel_jobs: int,
    actual_wall_min: float,
    total_cost_usd: float,
    accepted_illustrations: int,
    reviewed_illustrations: int,
    completed_before_interruption: list[str],
    generated_on_resume: list[str],
) -> dict[str, Any]:
    """The homework's summary.json. A redraw is any id on both interruption lists."""
    regenerated = set(completed_before_interruption) & set(generated_on_resume)
    summary = {
        "records": records,
        "completed_records": completed_records,
        "outcome": outcome,
        "job_ids": job_ids,
        "peak_parallel_jobs": peak_parallel_jobs,
        "actual_wall_min": actual_wall_min,
        "total_cost_usd": round(total_cost_usd, 4),
        "accepted_illustrations": accepted_illustrations,
        "reviewed_illustrations": reviewed_illustrations,
        "completed_before_interruption": sorted(completed_before_interruption),
        "generated_on_resume": sorted(generated_on_resume),
        "regenerated_count": len(regenerated),
    }
    assert list(summary) == SUMMARY_KEYS
    return summary
