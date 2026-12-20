"""Turn the AI generated children_with_characteristics.csv into the order CSV the course worker reads."""

from __future__ import annotations

import csv
from pathlib import Path

from pydantic import BaseModel, Field

from school_portraits.paths import ROOT

RAW_CSV = ROOT / "data" / "raw" / "children_with_characteristics.csv"
ORDERS_CSV = ROOT / "data" / "orders.csv"

COLUMNS = [
    "id", "name", "age", "wishlist", "wish", "greeting", "prompt",
    "characteristics", "visible_traits",
]  # fmt: skip


class KidProfile(BaseModel):
    """Mirror of the worker's row model, so bad rows fail here and not on a paid GPU."""

    id: str
    name: str
    age: int = Field(ge=1, le=18)
    wishlist: str
    wish: str = Field(min_length=1)
    greeting: str = Field(min_length=1)
    prompt: str = Field(min_length=1)


# Add traits here that an image model cannot draw. They will stay in `characteristics`
# but are left out of the prompt and the judge's "Must show" list.
NON_VISUAL = (
    "wiggle on command",
    "turn red when embarrassed",
    "whistles when breathing",
    "cross-eyed when concentrating",
    "hiccup-shaped",
    "sticky-out belly button",  # hidden under clothes
    "permanent grass-stained knees",
    "a bruise on the shin",
    "a missing finger tip",
    "extremely long legs",
    "tall as a lamp post",
)

# (setting, noun, activities) per age band. Activities avoid anything with writing on it.
BANDS = [
    (2, "a bright daycare room with soft play mats", "toddler", [
        "stacking colorful wooden rings", "playing with big soft building blocks",
        "looking at a picture book on a beanbag", "painting with fat brushes on large paper",
    ]),
    (5, "a colorful kindergarten classroom", "child", [
        "painting at an easel", "listening to a story on the reading rug",
        "building a tower of wooden blocks", "planting a seed in a small pot",
        "shaking a tambourine", "sorting colorful buttons",
    ]),
    (12, "a bright primary school classroom", "schoolchild", [
        "reading a book in the school library", "examining a leaf with a magnifying glass",
        "drawing at a wooden desk", "playing the recorder", "feeding the class goldfish",
        "putting together a jigsaw puzzle", "building a bridge from craft sticks",
    ]),
    (18, "a modern high school classroom", "teenager", [
        "working on a small robot in the science lab", "painting in the art studio",
        "playing acoustic guitar in the music room", "reading by the library window",
        "building a model volcano", "looking through a microscope",
    ]),
]  # fmt: skip


def band(age: int) -> tuple[str, str, list[str]]:
    for upper, setting, noun, activities in BANDS:
        if age <= upper:
            return setting, noun, activities
    raise ValueError(f"age {age} is outside 1-18")


def split_traits(characteristics: str) -> list[str]:
    return [t.strip() for t in characteristics.split(",") if t.strip()]


def visible_traits(characteristics: str) -> list[str]:
    traits = split_traits(characteristics)
    drawable = [t for t in traits if not any(bad in t for bad in NON_VISUAL)]
    return drawable or traits  # never leave a child with no traits


def build_order(row: dict[str, str]) -> dict[str, str]:
    """One output row from one input row, where the same id gives the same class setting."""
    age = int(row["age"])
    setting, noun, activities = band(age)
    number = int("".join(ch for ch in row["id"] if ch.isdigit()))
    activity = activities[number % len(activities)]
    traits = visible_traits(row["characteristics"])
    prompt = (
        "A 3D animated movie still, polished family-film CGI style. "
        f"A {age}-year-old {noun} with {', '.join(traits)}, {activity}, in {setting}. "
        "A friendly, lovable expression and detailed hair. "
        "Medium close-up, the child sharp in the foreground, classmates and the room softly "
        "blurred behind. "
        "Warm cinematic light from tall windows, soft shadows, rich colors, highly detailed "
        "3D render. "
        "Plain walls."
    )
    return {
        "id": row["id"],
        "name": row["name"],
        "age": str(age),
        "wishlist": activity,
        "wish": f"Today {row['name']} is {activity}.",
        "greeting": f"Welcome to school, {row['name']}!",
        "prompt": prompt,
        "characteristics": row["characteristics"],
        "visible_traits": ", ".join(traits),
    }


def read_raw(path: Path = RAW_CSV) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def write_orders(rows: list[dict[str, str]], path: Path = ORDERS_CSV) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def validate(rows: list[dict[str, str]]) -> None:
    """Check the rows the way the worker will, plus that every id is unique."""
    for row in rows:
        KidProfile.model_validate(row)
    ids = [row["id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate order ids.")


def main() -> None:
    orders = [build_order(row) for row in read_raw()]
    validate(orders)
    write_orders(orders)
    dropped = sum(
        len(split_traits(o["characteristics"])) - len(split_traits(o["visible_traits"]))
        for o in orders
    )
    print(f"Wrote {len(orders)} orders to {ORDERS_CSV.relative_to(ROOT)}")
    print(f"Left {dropped} non-visual traits out of the prompts")


if __name__ == "__main__":
    main()
