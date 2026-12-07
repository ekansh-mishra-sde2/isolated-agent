"""AS_OF_DATE: the 'today' used by date-based rules, pinned for evals and demos."""

from datetime import date

import pytest

from grounded_agent import config


def test_pinned_date_is_used_when_set(monkeypatch):
    monkeypatch.setenv("AS_OF_DATE", "2026-12-04")
    assert config.as_of_date() == date(2026, 12, 4)


def test_real_clock_when_unset(monkeypatch):
    monkeypatch.delenv("AS_OF_DATE", raising=False)
    assert config.as_of_date() == date.today()


def test_blank_means_real_clock(monkeypatch):
    monkeypatch.setenv("AS_OF_DATE", "  ")
    assert config.as_of_date() == date.today()


def test_malformed_date_fails_loudly(monkeypatch):
    monkeypatch.setenv("AS_OF_DATE", "04/12/2026")
    with pytest.raises(ValueError):
        config.as_of_date()


# EMBEDDING_THREADS: ONNX threads for the embedding model. Measured at 0.1 CPU (a free host):
# one thread loaded the model in 2.5 s instead of 14 s and embedded a query in 0.1-0.3 s
# instead of 3-5 s, because the default starts a thread per host core.


def test_embedding_threads_default_to_fastembeds_choice(monkeypatch):
    monkeypatch.delenv("EMBEDDING_THREADS", raising=False)
    assert config.embedding_threads() is None
    monkeypatch.setenv("EMBEDDING_THREADS", "  ")
    assert config.embedding_threads() is None


def test_embedding_threads_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("EMBEDDING_THREADS", "1")
    assert config.embedding_threads() == 1


@pytest.mark.parametrize("raw", ["0", "-2", "two"])
def test_bad_embedding_threads_fail_loudly(monkeypatch, raw):
    monkeypatch.setenv("EMBEDDING_THREADS", raw)
    with pytest.raises(ValueError):
        config.embedding_threads()
