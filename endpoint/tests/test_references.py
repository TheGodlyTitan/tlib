"""Covers reading back which model a decoded generic value was made for."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Annotated, Any, Literal
import json

import msgspec
import pydantic
import pytest

from endpoint import (
    DefinitionError,
    MsgspecAdapter,
    PydanticAdapter,
    StdlibAdapter,
    type_argument,
)


LINK = {"url": "/2"}


@dataclass
class Link[T]:
    url: str


@dataclass(frozen=True)
class FrozenLink[T]:
    url: str


@dataclass(slots=True)
class SlotLink[T]:
    url: str


class ModelLink[T](pydantic.BaseModel):
    url: str


class StructLink[T](msgspec.Struct):
    url: str


@dataclass
class NamedLink[T](Link[T]):
    """Passes its own parameter on."""


@dataclass
class ManyLink[T](Link[list[T]]):
    """Wraps its own parameter."""


@dataclass
class Post:
    author: Link[User]
    frozen: FrozenLink[User]
    named:  NamedLink[User]
    many:   ManyLink[User]
    either: Link[User | Post]
    loose:  Link[Any]
    slots:  SlotLink[User]
    bare:   Link


@dataclass
class User:
    posts: list[Link[Post]]


class ModelUser(pydantic.BaseModel):
    posts: list[ModelLink[ModelPost]]


class ModelUserLink(ModelLink[ModelUser]):
    """A Pydantic subclass, whose base is a class Pydantic made."""


class ModelPost(pydantic.BaseModel):
    author: ModelLink[ModelUser]
    named:  ModelUserLink


ModelUser.model_rebuild()


class StructPostLink(StructLink["StructPost"]):
    """Names a struct defined further down."""


class StructUser(msgspec.Struct):
    posts: list[StructPostLink]
    plain: StructLink[int]


class StructPost(msgspec.Struct):
    title: str


class LostLink(StructLink["Nowhere"]):  # noqa: F821
    """Names nothing."""


@pytest.fixture
def post():
    names = Post.__dataclass_fields__
    return StdlibAdapter().decode(
        json.dumps(dict.fromkeys(names, LINK)).encode(), Post,
    )


@pytest.mark.parametrize("name, generic, model", [
    ("author", Link, User),
    ("frozen", FrozenLink, User),
    ("named", Link, User),
    ("named", NamedLink, User),
    ("many", Link, list[User]),
    ("many", ManyLink, User),
    ("either", Link, User | Post),
    ("loose", Link, Any),
])
def test_a_dataclass_keeps_what_fills_it(post, name, generic, model):
    assert type_argument(getattr(post, name), generic) == model


def test_models_that_link_to_each_other():
    user = StdlibAdapter().decode(b'{"posts": [{"url": "/1"}]}', User)
    assert type_argument(user.posts[0], Link) is Post


def test_remembering_changes_nothing_else(post):
    assert post.author == Link("/2")
    assert repr(post.author) == "Link(url='/2')"
    assert StdlibAdapter().encode(post.author) == b'{"url": "/2"}'


def test_a_pydantic_model_keeps_it():
    adapter = PydanticAdapter()
    post    = adapter.convert({"author": LINK, "named": LINK}, ModelPost)
    user    = adapter.convert({"posts": [LINK]}, ModelUser)
    assert type_argument(post.author, ModelLink)   is ModelUser
    assert type_argument(post.named, ModelLink)    is ModelUser
    assert type_argument(user.posts[0], ModelLink) is ModelPost


def test_a_struct_needs_a_subclass():
    user = MsgspecAdapter().convert(
        {"posts": [LINK], "plain": LINK}, StructUser,
    )
    assert type_argument(user.posts[0], StructLink) is StructPost
    with pytest.raises(DefinitionError, match=r"StructLink\[T\].*subclass"):
        type_argument(user.plain, StructLink)


@pytest.mark.parametrize("name, generic", [
    ("slots", SlotLink), ("bare", Link),
])
def test_a_value_that_kept_nothing_is_refused(post, name, generic):
    with pytest.raises(DefinitionError, match="does not say what fills"):
        type_argument(getattr(post, name), generic)


def test_a_name_that_leads_nowhere_is_refused():
    with pytest.raises(DefinitionError, match="Nowhere"):
        type_argument(LostLink("/1"), StructLink)


@pytest.mark.parametrize("name", [
    "sys.Nowhere", "int.Nowhere", "int[str]",
])
def test_a_name_that_cannot_be_evaluated_is_refused(name):
    with pytest.raises(DefinitionError, match="cannot be resolved"):
        type_argument(Link[name](url="/1"), Link)


@pytest.mark.parametrize("value, generic", [
    ("text", Link), (User([]), User),
])
def test_a_value_with_no_such_parameter_is_refused(value, generic):
    with pytest.raises(DefinitionError, match="one type parameter"):
        type_argument(value, generic)


@dataclass
class Pair[A, B]:
    a: int = 0


def test_a_class_with_two_parameters_is_refused():
    with pytest.raises(DefinitionError, match="one type parameter"):
        type_argument(Pair[int, str](), Pair)


def test_a_target_written_as_text_reads_as_one_that_is_not():
    noted = Annotated[ModelUser, "note"]
    assert type_argument(Link["Annotated[ModelUser, 'note']"]("/1"), Link) == noted
    assert type_argument(Link[noted]("/1"), Link) == noted


class Owner:
    """Shares its name with the type parameter of `Shadowing`."""


@dataclass
class Shadowing[Owner]:
    url: str


def test_a_target_written_as_text_is_not_the_classs_own_parameter():
    assert type_argument(Shadowing["Owner"]("/1"), Shadowing) is Owner


@dataclass
class Named:
    x: int


@pytest.mark.parametrize("written, target", [
    (list["Named"], list[Named]),
    (dict[str, "Named"], dict[str, Named]),
    (dict[str, list["Named"]], dict[str, list[Named]]),
    (Link["Named"], Link[Named]),
    (Annotated[list["Named"], "note"], Annotated[list[Named], "note"]),
])
def test_a_target_naming_a_model_as_text_one_level_down_is_resolved(written, target):
    assert type_argument(Link[written]("/1"), Link) == target
    assert type_argument(Link[target]("/1"), Link) == target


def test_a_model_named_as_text_one_level_down_is_built():
    model = type_argument(Link[list["Named"]]("/1"), Link)
    for adapter in (StdlibAdapter(), PydanticAdapter()):
        assert adapter.decode(b'[{"x": 1}]', model) == [Named(1)]


def test_a_name_one_level_down_that_does_not_exist_is_refused():
    with pytest.raises(DefinitionError, match="cannot be resolved at runtime"):
        type_argument(Link[list["Nowhere"]]("/1"), Link)  # noqa: F821


@pytest.mark.parametrize("target", [
    Literal["Nowhere"], list[Literal["Nowhere"]], Annotated[int, "Nowhere"],
])
def test_text_that_names_no_type_is_left_as_it_is(target):
    assert type_argument(Link[target]("/1"), Link) == target


@dataclass
class Shaded:
    """Shares its name with the type parameter of `Shading`."""


@dataclass
class Shading[Shaded]:
    url: str


def test_text_one_level_down_is_not_the_classs_own_parameter():
    found = type_argument(Shading[list["Shaded"]]("/1"), Shading)
    assert found == list[Shaded]
