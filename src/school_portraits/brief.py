"""The judge's checklist for a school scene (replaces the lessons' Christmas checklist)."""

from school_portraits.batch_jobs import Order
from school_portraits.orders import split_traits

MAX_TRAITS = 3  # the judge fails a picture for any missing "Must show" item, so keep it short


def school_brief(order: Order) -> str:
    traits = ", ".join(split_traits(order["visible_traits"])[:MAX_TRAITS])
    return (
        f"3D animated scene: {order['prompt']}\n"
        f"Must show: one child, clearly visible, in a school setting, with these features: {traits}.\n"
        "Must not show: clear logos."
    )
