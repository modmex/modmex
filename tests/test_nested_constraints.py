"""A nested model built from a dict keeps its own field constraints, wherever it sits: a field, a list, a dict or an optional."""
from __future__ import annotations

from typing import Optional

import pytest

import modmex.rust_backend as rust_backend
from modmex import BaseModel, Field
from modmex.errors import ValidationError


class Point(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class Plain(BaseModel):
    name: str


class One(BaseModel):
    point: Point


class Many(BaseModel):
    points: list[Point]


class ByName(BaseModel):
    points: dict[str, Point]


class Maybe(BaseModel):
    point: Optional[Point] = None


class Deep(BaseModel):
    route: list[Many]


class WithPlain(BaseModel):
    items: list[Plain]


@pytest.mark.parametrize(
    "build",
    [
        lambda: One(point={"lat": 200, "lng": 0}),
        lambda: Many(points=[{"lat": 10, "lng": 0}, {"lat": 200, "lng": 0}]),
        lambda: ByName(points={"a": {"lat": 0, "lng": 500}}),
        lambda: Maybe(point={"lat": -91, "lng": 0}),
        lambda: Deep(route=[{"points": [{"lat": 200, "lng": 0}]}]),
    ],
    ids=["field", "list", "dict", "optional", "nested-list"],
)
def test_a_nested_model_from_a_dict_is_held_to_its_constraints(build) -> None:
    with pytest.raises(ValidationError):
        build()


def test_valid_nested_models_still_build_and_unconstrained_ones_keep_the_fast_path() -> None:
    many = Many(points=[{"lat": 32.7, "lng": -96.8}])
    assert isinstance(many.points[0], Point) and many.points[0].lat == 32.7
    assert Maybe().point is None and One(point=Point(lat=1, lng=2)).point.lng == 2
    assert WithPlain(items=[{"name": "a"}]).items[0].name == "a"
    if rust_backend.rust_core_available():
        assert WithPlain.__modmex_core__ is not None   # no constraints inside: still built in Rust
        assert Many.__modmex_core__ is None            # Point has constraints: Python builds and checks it


class Home(BaseModel):
    by_weekday: Optional[int] = Field(default=None, ge=0, le=6)
    name: Optional[str] = Field(default=None, max_length=10)


class Rules(BaseModel):
    home: Optional[Home] = None


def test_an_optional_constrained_field_without_a_value_is_left_alone() -> None:
    assert Rules(home={"by_weekday": None, "name": None}).home.by_weekday is None
    assert Home().name is None and Home(by_weekday=3).by_weekday == 3
    with pytest.raises(ValidationError):
        Rules(home={"by_weekday": 9})
