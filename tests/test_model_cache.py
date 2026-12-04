"""get_model loads the embedding model from a persistent cache and downloads it only when it is missing."""

import sys
import types

import pytest

import tm_rag.index as index


class _FakeEmbedding:
    calls: list[dict] = []
    cached = True

    def __init__(self, model_name, cache_dir=None, **kwargs):
        type(self).calls.append({"model_name": model_name, "cache_dir": cache_dir, **kwargs})
        if kwargs.get("local_files_only") and not type(self).cached:
            raise ValueError(f"Could not load model {model_name} from any source.")


@pytest.fixture()
def fake_fastembed(monkeypatch):
    _FakeEmbedding.calls = []
    monkeypatch.setitem(sys.modules, "fastembed", types.SimpleNamespace(TextEmbedding=_FakeEmbedding))
    monkeypatch.setattr(index, "_model", None)
    monkeypatch.delenv("FASTEMBED_CACHE_PATH", raising=False)
    return _FakeEmbedding


def test_cached_model_loads_without_network(fake_fastembed):
    fake_fastembed.cached = True
    index.get_model()
    assert fake_fastembed.calls == [
        {"model_name": index.MODEL_NAME, "cache_dir": str(index.ROOT / ".fastembed_cache"), "local_files_only": True}
    ]


def test_missing_model_is_downloaded_once(fake_fastembed):
    fake_fastembed.cached = False
    model = index.get_model()
    assert [c.get("local_files_only") for c in fake_fastembed.calls] == [True, None]
    assert index.get_model() is model
    assert len(fake_fastembed.calls) == 2


def test_cache_path_can_be_overridden(fake_fastembed, monkeypatch, tmp_path):
    monkeypatch.setenv("FASTEMBED_CACHE_PATH", str(tmp_path))
    index.get_model()
    assert fake_fastembed.calls[0]["cache_dir"] == str(tmp_path)
