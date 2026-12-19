import pytest
from demo import costs


@pytest.fixture(autouse=True)
def clear_rates(monkeypatch):
    for k in ("INPUT","OUTPUT","EMBED"):
        monkeypatch.delenv(k+"_USD_PER_MILLION",raising=False)


def test_multi_step():
    stats={}
    for _ in range(2):
        costs.record_chat(stats,"gpt-6-luna",dict(input_tokens=1000, output_tokens=200,
            input_tokens_details=dict(cached_tokens=500,cache_write_tokens=100)))
    costs.record_embedding(stats,"text-embedding-3-small",1000)
    assert stats["usd"] == pytest.approx(0.000335)
    assert not stats["unpriced"]


def test_ada_and_unknown():
    stats={}
    costs.record_embedding(stats,"text-embedding-ada-002",1000)
    assert stats["usd"] == pytest.approx(.0001)
    costs.record_chat(stats,"unknown",dict(input_tokens=12,output_tokens=2))
    assert stats["unpriced"] and "usd" not in stats


def test_long_and_override(monkeypatch):
    stats={}
    costs.record_chat(stats,"gpt-6-luna",dict(input_tokens=300000,output_tokens=1000))
    assert stats["usd"] == pytest.approx(.06075)
    monkeypatch.setenv("INPUT_USD_PER_MILLION","1")
    monkeypatch.setenv("OUTPUT_USD_PER_MILLION","2")
    stats={}
    costs.record_chat(stats,costs.DEFAULT,dict(input_tokens=1000,output_tokens=1000))
    assert stats["usd"] == pytest.approx(.003)
