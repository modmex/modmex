"""Building a model class: what is shared, what is built on first use, and that it behaves as dataclass's generated methods did."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import pytest

from modmex import BaseModel, Field, field_validator, model_validator


class Point(BaseModel):
    x: int
    y: int = 0
    label: Optional[str] = Field(default=None, repr=False)
    note: str = Field(default="", compare=False)


@dataclass(kw_only=True)
class PlainPoint:
    x: int
    y: int = 0
    label: Optional[str] = field(default=None, repr=False)
    note: str = field(default="", compare=False)


def test_repr_eq_and_hash_are_what_dataclass_generated() -> None:
    a, b = Point(x=1, y=2, label="a", note="n1"), Point(x=1, y=2, label="a", note="n2")
    plain = PlainPoint(x=1, y=2, label="a", note="n1")
    assert repr(a) == repr(plain).replace("PlainPoint", "Point")
    assert a == b  # note is not compared
    assert a != Point(x=1, y=3, label="a")
    assert a != Point(x=1, y=2, label="b")  # label is compared, only hidden from repr
    assert a.__eq__(plain) is NotImplemented and a != plain
    assert a == a
    with pytest.raises(TypeError):
        hash(a)


def test_a_subclass_gets_its_own_repr_and_eq_like_dataclass_gave_it() -> None:
    class Base(BaseModel):
        x: int

        def __repr__(self) -> str:
            return "custom"

    class Child(Base):
        y: int = 0

    assert repr(Base(x=1)) == "custom"
    assert repr(Child(x=1, y=2)) == "test_a_subclass_gets_its_own_repr_and_eq_like_dataclass_gave_it.<locals>.Child(x=1, y=2)"
    assert Child(x=1) != Base(x=1)  # another class is never equal


def test_a_model_that_defines_eq_or_hash_keeps_them() -> None:
    class Loose(BaseModel):
        x: int

        def __eq__(self, other: object) -> bool:
            return True

        def __hash__(self) -> int:
            return 7

    assert Loose(x=1) == "anything" and hash(Loose(x=1)) == 7

    class OnlyEq(BaseModel):
        x: int

        def __eq__(self, other: object) -> bool:
            return isinstance(other, OnlyEq)

    assert OnlyEq(x=1) == OnlyEq(x=2)
    with pytest.raises(TypeError):
        hash(OnlyEq(x=1))


def test_a_recursive_value_reprs_without_looping() -> None:
    class Node(BaseModel):
        name: str
        children: list = Field(default_factory=list)

    node = Node(name="a")
    node.children.append(node)
    assert repr(node) == "test_a_recursive_value_reprs_without_looping.<locals>.Node(name='a', children=[...])"


def test_the_rust_plan_and_dump_plan_are_built_on_first_use_and_kept() -> None:
    class Lazy(BaseModel):
        x: int
        y: str = "a"

    assert "core" not in (Lazy.__dict__.get("__modmex_lazy__") or {})
    assert "dump_plan" not in (Lazy.__dict__.get("__modmex_lazy__") or {})
    item = Lazy(x=1)
    assert "core" in Lazy.__dict__["__modmex_lazy__"]
    assert item.model_dump() == {"x": 1, "y": "a"}
    plan = Lazy.__modmex_dump_plan__
    assert plan is not None and Lazy.__modmex_dump_plan__ is plan


def test_a_subclass_builds_its_own_plans() -> None:
    class Parent(BaseModel):
        x: int

    class Kid(Parent):
        y: int = 0

    Parent(x=1)
    assert "core" not in (Kid.__dict__.get("__modmex_lazy__") or {})
    assert Kid(x=1, y=2).model_dump() == {"x": 1, "y": 2}
    assert Kid.__modmex_core__ is not Parent.__modmex_core__ or Kid.__modmex_core__ is None


class Tree(BaseModel):
    name: str
    kids: list[Tree] = Field(default_factory=list)


def test_a_model_that_holds_itself_validates_and_dumps() -> None:
    tree = Tree(name="root", kids=[{"name": "leaf"}])
    assert isinstance(tree.kids[0], Tree) and tree.model_dump() == {"name": "root", "kids": [{"name": "leaf", "kids": []}]}


def test_validators_are_found_once_and_still_run() -> None:
    class Shout(BaseModel):
        word: str

        @field_validator("word")
        def loud(cls, value: str) -> str:
            return value.upper()

        @model_validator(mode="before")
        def trim(cls, data: dict) -> dict:
            return {**data, "word": data["word"].strip()}

        @property
        def size(self) -> int:
            return len(self.word)

    assert Shout.__modmex_field_validators__ == (("loud", "word"),)
    assert Shout.__modmex_model_validators__ == {"before": ("trim",), "after": ()}
    assert "size" in Shout.__modmex_properties__
    assert Shout(word="  hi ").word == "HI"


def test_a_plan_set_by_hand_is_read_back_and_dropped_when_deleted() -> None:
    class Manual(BaseModel):
        x: int

    Manual.__modmex_dump_plan__ = None
    assert Manual.__modmex_dump_plan__ is None
    del Manual.__modmex_dump_plan__
    assert Manual.__modmex_dump_plan__ is not None
