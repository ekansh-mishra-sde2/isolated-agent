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
