"""9.33: قراية ناقصة من التخزين لازم توقف بخطأ، مش تتحسب تخزين فاضي (كان ممكن يمسح كل حاجة في الحفظة اللي بعدها)."""
from unittest import mock

import pytest

import store


def _resp(content):
    r = mock.Mock()
    r.json.return_value = {"files": {store.FILE: {"content": content}}}
    return r


def test_broken_content_raises():
    with mock.patch.object(store.requests, "get", return_value=_resp('{"yt_workshops": [{"id"')):
        with pytest.raises(ValueError):
            store.load("t", "g")


def test_good_content_loads():
    with mock.patch.object(store.requests, "get", return_value=_resp('{"sm_workshops": [{"id": "a"}]}')):
        assert store.load("t", "g")["sm_workshops"] == [{"id": "a"}]
