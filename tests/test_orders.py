import pytest

from school_portraits import orders


@pytest.fixture(scope="module")
def built():
    return [orders.build_order(r) for r in orders.read_raw()]


def test_two_hundred_unique_valid_orders(built):
    assert len(built) == 200
    orders.validate(built)  # raises on a bad row or duplicate id


def test_original_ids_are_kept_in_order(built):
    assert [o["id"] for o in built][:3] == ["k01", "k02", "k03"]
    assert built[-1]["id"] == "k200"


def test_prompt_contains_visible_traits_only(built):
    whistle = next(o for o in built if "whistles when breathing" in o["characteristics"])
    assert "whistles" not in whistle["prompt"]
    assert "whistles" in whistle["characteristics"]  # kept for reference
    for o in built:
        for trait in orders.split_traits(o["visible_traits"]):
            assert trait in o["prompt"]


def test_every_child_keeps_at_least_one_trait(built):
    assert all(orders.split_traits(o["visible_traits"]) for o in built)


@pytest.mark.parametrize(
    ("age", "setting_word", "noun"),
    [(1, "daycare", "toddler"), (4, "kindergarten", "child"),
     (9, "primary", "schoolchild"), (18, "high school", "teenager")],
)  # fmt: skip
def test_setting_matches_age(age, setting_word, noun):
    row = {"id": "k07", "name": "Test", "age": str(age), "characteristics": "red hair"}
    prompt = orders.build_order(row)["prompt"]
    assert setting_word in prompt and noun in prompt


def test_same_id_gives_same_scene():
    row = {"id": "k42", "name": "Test", "age": "9", "characteristics": "red hair"}
    assert orders.build_order(row) == orders.build_order(row)


def test_prompts_use_3d_style_and_keep_walls_plain(built):
    # The worker sends no negative prompt, so "no text" is done by asking for plain walls.
    for o in built:
        assert o["prompt"].startswith("A 3D animated movie still")
        assert "Plain walls" in o["prompt"]
        assert "watercolor" not in o["prompt"]
