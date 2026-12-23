import base64
import json
from io import BytesIO
from unittest.mock import Mock

import pytest
from kiota_abstractions.serialization import (
    Parsable,
    ParseNode,
    ParseNodeFactoryRegistry,
    SerializationWriter,
)
from kiota_serialization_json.json_parse_node_factory import JsonParseNodeFactory

from msgraph_core.models import LargeFileUploadSession
from msgraph_core.requests.batch_response_content import BatchResponseContent
from msgraph_core.requests.batch_response_item import BatchResponseItem


@pytest.fixture
def batch_response_content():
    return BatchResponseContent()


@pytest.fixture
def parsed_batch(monkeypatch):
    factory = JsonParseNodeFactory()
    monkeypatch.setitem(
        ParseNodeFactoryRegistry.CONTENT_TYPE_ASSOCIATED_FACTORIES, "application/json", factory
    )
    payload = """{
        "responses": [
            {"id": "upload", "status": 200, "headers": {"Content-Type": "application/json"},
             "body": {"nextExpectedRanges": ["42-"]}},
            {"id": "items", "status": 200,
             "body": {"value": ["O'Brien", "café", "2026-04-03", false, null]}},
            {"id": "array", "status": 200, "body": [{"id": "A"}]},
            {"id": "empty-object", "status": 200, "body": {}},
            {"id": "empty-array", "status": 200, "body": []},
            {"id": "binary", "status": 200, "body": "AP8="},
            {"id": "missing", "status": 204},
            {"id": "null", "status": 204, "body": null}
        ]
    }"""
    node = factory.get_root_parse_node("application/json", payload.encode("utf-8"))
    return node.get_object_value(BatchResponseContent)


@pytest.mark.parametrize(
    "request_id, expected", [
        ("items", {
            "value": ["O'Brien", "café", "2026-04-03", False, None]
        }),
        ("array", [{
            "id": "A"
        }]),
        ("empty-object", {}),
        ("empty-array", []),
    ]
)
def test_json_response_body_is_preserved(parsed_batch, request_id, expected):
    assert json.loads(parsed_batch.get_response_stream_by_id(request_id).read()) == expected


def test_typed_response_after_reading_stream(parsed_batch):
    stream = parsed_batch.get_response_stream_by_id("upload")
    stream.read(1)
    session = parsed_batch.get_response_by_id("upload", LargeFileUploadSession)
    assert session.next_expected_ranges == ["42-"]
    assert stream.tell() == 1


def test_typed_response_from_base64_stream(parsed_batch):
    item = parsed_batch.get_response_by_id("upload")
    body = b'{"nextExpectedRanges": ["17-"]}'
    item.body = BytesIO(base64.b64encode(body))
    session = parsed_batch.get_response_by_id("upload", LargeFileUploadSession)
    assert session.next_expected_ranges == ["17-"]
    assert item.body.read() == body


def test_binary_and_missing_response_bodies(parsed_batch):
    assert parsed_batch.get_response_stream_by_id("binary").read() == b"\x00\xff"
    assert parsed_batch.get_response_stream_by_id("missing") is None
    assert parsed_batch.get_response_stream_by_id("null") is None


def test_initialization(batch_response_content):
    assert batch_response_content.responses == {}
    assert isinstance(batch_response_content._responses, dict)


def test_responses_property(batch_response_content):
    response_item = Mock(spec=BatchResponseItem)
    batch_response_content.responses = [response_item]
    assert batch_response_content.responses == [response_item]


def test_response_method(batch_response_content):
    response_item = Mock(spec=BatchResponseItem)
    response_item.request_id = "12345"
    batch_response_content.responses = {"12345": response_item}
    assert batch_response_content.get_response_by_id("12345") == response_item


def test_get_response_stream_by_id_none(batch_response_content):
    batch_response_content.get_response_by_id = Mock(return_value=None)
    result = batch_response_content.get_response_stream_by_id('1')
    assert result is None


def test_get_response_stream_by_id_body_none(batch_response_content):
    batch_response_content.get_response_by_id = Mock(return_value=Mock(body=None))
    result = batch_response_content.get_response_stream_by_id('1')
    assert result is None


def test_get_response_stream_by_id_bytesio(batch_response_content):
    batch_response_content.get_response_by_id = Mock(
        return_value=Mock(body=BytesIO(b'Hello, world!'))
    )
    result = batch_response_content.get_response_stream_by_id('2')
    assert isinstance(result, BytesIO)
    assert result.read() == b'Hello, world!'


def test_get_response_stream_by_id_bytes(batch_response_content):
    batch_response_content.get_response_by_id = Mock(return_value=Mock(body=b'Hello, world!'))
    result = batch_response_content.get_response_stream_by_id('1')
    assert isinstance(result, BytesIO)
    assert result.read() == b'Hello, world!'


def test_get_response_status_codes_none(batch_response_content):
    batch_response_content._responses = None
    result = batch_response_content.get_response_status_codes()
    assert result == {}


def test_get_response_status_codes(batch_response_content):
    batch_response_content._responses = {
        '1': Mock(status=200),
        '2': Mock(status=404),
        '3': Mock(status=500),
    }
    result = batch_response_content.get_response_status_codes()
    expected = {
        '1': 200,
        '2': 404,
        '3': 500,
    }
    assert result == expected


def test_response_body_method(batch_response_content):
    response_item = Mock(spec=BatchResponseItem)
    response_item.request_id = "12345"
    response_item.content_type = "application/json"
    response_item.body = BytesIO(b'{"key": "value"}')
    batch_response_content.responses = [response_item]

    parse_node = Mock(spec=ParseNode)
    parse_node.get_object_value.return_value = {"key": "value"}
    registry = Mock(spec=ParseNodeFactoryRegistry)
    registry.get_root_parse_node.return_value = parse_node

    with pytest.raises(ValueError):
        batch_response_content.response_body("12345", dict)


def test_get_field_deserializers(batch_response_content):
    deserializers = batch_response_content.get_field_deserializers()
    assert isinstance(deserializers, dict)
    assert "responses" in deserializers


def test_serialize(batch_response_content):
    writer = Mock(spec=SerializationWriter)
    response_item = Mock(spec=BatchResponseItem)
    batch_response_content.responses = {"12345": response_item}
    batch_response_content.serialize(writer)
    writer.write_collection_of_object_values.assert_called_once_with('responses', [response_item])


def test_create_from_discriminator_value():
    parse_node = Mock(spec=ParseNode)
    batch_response_content = BatchResponseContent.create_from_discriminator_value(parse_node)
    assert isinstance(batch_response_content, BatchResponseContent)
