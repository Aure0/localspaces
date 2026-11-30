import sys

import pytest

from app import pyver


def test_parse_requires_valid():
    clauses = pyver.parse_requires(">=3.10,<3.13")
    assert clauses == [(">=", (3, 10)), ("<", (3, 13))]


def test_parse_requires_invalid():
    with pytest.raises(ValueError):
        pyver.parse_requires("python 3.12")
    with pytest.raises(ValueError):
        pyver.parse_requires("")


def test_satisfies():
    assert pyver.satisfies((3, 12, 5), ">=3.10,<3.13")
    assert not pyver.satisfies((3, 13, 0), ">=3.10,<3.13")
    assert pyver.satisfies((3, 13, 0), ">=3.10")
    assert pyver.satisfies((3, 11, 0), ">=3.10,<3.12")
    assert not pyver.satisfies((3, 9, 9), ">=3.10")
    assert pyver.satisfies((3, 12, 0), "==3.12")
    assert not pyver.satisfies((3, 13, 0), "==3.12")


def test_discover_pythons_finds_current():
    cands = pyver.discover_pythons()
    assert cands
    assert any(c["argv"] == [sys.executable] for c in cands)
    assert all(len(c["version"]) == 3 for c in cands)


def test_find_compatible_current_python():
    cands = pyver.find_compatible(">=3.10")
    assert any(c["argv"] == [sys.executable] for c in cands)


def test_find_compatible_excludes_current():
    cands = pyver.find_compatible(">=3.10", exclude_current=True)
    assert all(c["argv"] != [sys.executable] for c in cands)


def test_pick_install_target():
    assert pyver.pick_install_target(">=3.10,<3.12") == "Python.Python.3.11"
    assert pyver.pick_install_target(">=3.10,<3.13") == "Python.Python.3.12"
    assert pyver.pick_install_target(">=3.10") == "Python.Python.3.13"
