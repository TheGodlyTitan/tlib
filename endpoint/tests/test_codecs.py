"""Covers each built-in codec at its edges."""
from __future__ import annotations
from datetime import datetime
from enum import Enum

import pytest

from endpoint import (
    ResponseDecodingError,
    RequestEncodingError,
    FormCodec,
    CSVCodec,
    XMLCodec,
)
from endpoint.codecs import (
    DEFAULT_CODECS,
    find_codec,
    csv_codec,
)


def test_a_media_type_is_looked_up_exactly_then_by_its_last_suffix():
    own, family = XMLCodec(lists=("entry",)), XMLCodec()
    codecs      = {"application/atom+xml": own, "+xml": family}
    assert find_codec(codecs, "application/atom+xml") is own
    assert find_codec(codecs, "application/a+b+xml")  is family


@pytest.mark.parametrize("media", ["text/csv", "application/csv"])
def test_both_csv_types_have_a_codec(media):
    assert isinstance(find_codec(DEFAULT_CODECS, media), CSVCodec)


def test_a_form_is_read_back_as_text():
    sent = FormCodec().encode({"a": 1, "b": {"c": [True, None]}, "d": "é &"})
    assert FormCodec().decode(sent) == {
        "a": "1", "b[c][0]": "true", "b[c][1]": "", "d": "é &",
    }
    assert FormCodec().decode(b"a=1&a=2&b=") == {"a": "2", "b": ""}


class Op(Enum):
    GTE = "gte"


@pytest.mark.parametrize("key, text", [
    (Op.GTE, "gte"), (True, "true"), (datetime(2026, 1, 2), "2026-01-02T00:00:00"),
    (1, "1"), ("a b", "a b"),
])
def test_a_form_key_is_written_the_same_at_any_depth(key, text):
    body = {key: 1, "a": {key: 1}}
    sent = FormCodec().encode(body)
    assert FormCodec().decode(sent) == {text: "1", f"a[{text}]": "1"}
    assert FormCodec().encode({key: [1]}) == FormCodec().encode({text: [1]})


@pytest.mark.parametrize("key", [None, ("a", "b"), b"a"])
def test_a_form_key_with_no_text_form_is_refused(key):
    for body in ({key: 1}, {"a": {key: 1}}):
        with pytest.raises(RequestEncodingError, match="no text form"):
            FormCodec().encode(body)


def test_rows_survive_a_round_trip():
    rows = [{"id": "1", "note": 'a, "b"\nc'}, {"id": "2", "note": ""}]
    assert CSVCodec().decode(CSVCodec().encode(rows)) == rows
    assert CSVCodec().encode([]) == b""


def test_a_csv_cell_is_written_as_a_query_writes_it():
    encoded = CSVCodec().encode([{"a": True, "b": False, "c": None, "d": 1.5}])
    assert encoded == b"a,b,c,d\r\ntrue,false,,1.5\r\n"


def test_a_csv_cell_that_is_text_needs_no_conversion(monkeypatch):
    class Loud(str):
        def __str__(self):
            return self.upper()

    seen  = []
    write = csv_codec.query_scalar
    monkeypatch.setattr(
        csv_codec, "query_scalar", lambda value: seen.append(value) or write(value),
    )
    rows = [{"a": 'say "h\u00e9"', "b": "", "c": Loud("x"), "d": 1}]
    sent = 'a,b,c,d\r\n"say ""h\u00e9""",,X,1\r\n'
    assert CSVCodec().encode(rows) == sent.encode()
    assert seen == ["x", 1]


def test_a_csv_is_headed_by_the_keys_of_every_row():
    encoded = CSVCodec().encode([{"a": 1}, {"a": 2, "b": 3}, {"c": 4}])
    assert encoded == b"a,b,c\r\n1,,\r\n2,3,\r\n,,4\r\n"


@pytest.mark.parametrize("value", [[1], [], {"k": None}, {1}, b"x", object()])
def test_a_csv_cell_with_no_text_form_is_refused(value):
    with pytest.raises(RequestEncodingError, match="no text form"):
        CSVCodec().encode([{"a": value}])


@pytest.mark.parametrize("body", [{}, "", b"", bytearray(), {"a": 1}, "a\r\n1"])
def test_a_csv_body_that_is_not_a_list_is_refused(body):
    with pytest.raises(RequestEncodingError, match="list of mappings"):
        CSVCodec().encode(body)


@pytest.mark.parametrize("rows", [[{"a": "\ud800"}], [{"\ud800": 1}]])
def test_a_csv_cell_utf8_cannot_hold_is_refused(rows):
    with pytest.raises(RequestEncodingError, match="cannot write CSV"):
        CSVCodec().encode(rows)


@pytest.mark.parametrize("content", [b"a,a\n1,2\n", b'id,"id"\n'])
def test_a_csv_column_named_twice_is_refused(content):
    with pytest.raises(ResponseDecodingError, match="twice"):
        CSVCodec().decode(content)


def test_a_csv_header_may_end_in_unnamed_columns():
    assert CSVCodec().decode(b"a,,\n1,,\n") == [{"a": "1", "": ""}]
    assert CSVCodec().decode(b"id,,\n\n1,,3\n") == [{"id": "1", "": "3"}]
    assert CSVCodec().decode(b"id,\n1,2\n") == [{"id": "1", "": "2"}]


@pytest.mark.parametrize("content", [
    b"id,,\n1,,3\n\n1,2,3\n", b",id,\n1,,\n1,2,\n", b'id,,\n1,,\n1,"\n",\n',
])
def test_a_csv_value_in_an_unnamed_column_is_not_dropped(content):
    with pytest.raises(ResponseDecodingError, match="column with no name"):
        CSVCodec().decode(content)


@pytest.mark.parametrize("content", [
    b'a,b\n1,"x\n2,y\n3,z\n', b'a,b\n1,"x', b'a,"b\n1,2', b'a\n"', b'a\n"end',
])
def test_a_csv_quote_never_closed_is_refused(content):
    with pytest.raises(ResponseDecodingError, match="never closed"):
        CSVCodec().decode(content)


@pytest.mark.parametrize("content", [
    b'a,b\n1,"x\n2,y\n3,"z"\n4,w\n', b'a,b\r\n1,"x\r\n2,y\r\n3,"z"\r\n',
    b'a,b\n1,"x\n2,y\n3",z\n4,"w\nv"q\n',
])
def test_a_csv_quote_closed_by_a_later_cell_is_refused(content):
    with pytest.raises(ResponseDecodingError, match="not valid CSV"):
        CSVCodec().decode(content)


@pytest.mark.parametrize("content, cell", [
    (b'a\n"x\ny"', "x\ny"),
    (b'a\r\n"x\r\ny, ""z"""\r\n', 'x\r\ny, "z"'),
    (b'a\n"x" \n', "x "),
    (b'a\n"x"y\n', "xy"),
    (b'a\n5" pipe\n', '5" pipe'),
    (b'a\n""""', '"'),
    (b'a\nend\n', "end"),
])
def test_a_csv_quote_that_swallows_nothing_is_read(content, cell):
    assert CSVCodec().decode(content) == [{"a": cell}]


@pytest.mark.parametrize("codec", [CSVCodec(), FormCodec()])
def test_text_is_read_in_the_named_charset(codec):
    for charset in ("utf-8", "no-such-charset"):
        with pytest.raises(ResponseDecodingError, match=charset):
            codec.decode(b"a=\xff", charset)
    assert "ÿ" in str(codec.decode(b"a=\xff\nb=\xff", "latin-1"))


@pytest.mark.parametrize("content", [b"a,b\n1\n", b"a,b\n1,2\nTotal\n"])
def test_a_csv_row_shorter_than_its_header_is_refused(content):
    with pytest.raises(ResponseDecodingError, match="fewer cells"):
        CSVCodec().decode(content)


def test_a_long_csv_row_is_refused_wherever_it_is():
    with pytest.raises(ResponseDecodingError, match="row 2 has more cells"):
        CSVCodec().decode(b"a\n1\n1,2\n")


@pytest.mark.parametrize("content", [
    b"\na\n1\n", b"\r\n\r\na\r\n1\r\n",
])
def test_a_blank_line_before_a_csv_header_is_named(content):
    with pytest.raises(ResponseDecodingError, match="header is a blank line"):
        CSVCodec().decode(content)


def test_a_blank_csv_line_and_an_empty_cell_are_not_a_short_row():
    rows = CSVCodec().decode(b"a,b\n\n1,\n")
    assert rows == [{"a": "1", "b": ""}]


def test_a_byte_order_mark_is_not_part_of_the_first_name():
    assert CSVCodec().decode(b"\xef\xbb\xbfid\n1\n") == [{"id": "1"}]


def test_a_third_element_of_one_name_joins_the_list():
    xml = b"<r><a>1</a><a>2</a><a>3</a></r>"
    assert XMLCodec().decode(xml) == {"a": ["1", "2", "3"]}


def test_xml_is_not_written():
    with pytest.raises(RequestEncodingError, match="as bytes"):
        XMLCodec().encode({"a": 1})


def test_an_unknown_xml_charset_is_a_decoding_error():
    with pytest.raises(ResponseDecodingError):
        XMLCodec().decode(b"<a/>", "no-such-charset")


def test_entities_are_never_expanded():
    xml = b'<!DOCTYPE a [<!ENTITY x "xx">]><a>&x;</a>'
    with pytest.raises(ResponseDecodingError, match="document type"):
        XMLCodec().decode(xml)
