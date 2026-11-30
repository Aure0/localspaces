from app import template


def test_resolve_simple():
    assert template.resolve("{a}/x/{b}", {"a": "1", "b": "2"}) == "1/x/2"


def test_missing_variable_kept():
    assert template.resolve("{a}/{z}", {"a": "1"}) == "1/{z}"


def test_resolve_deep():
    obj = {"k": ["{a}", 3, {"n": "{b}"}]}
    out = template.resolve_deep(obj, {"a": "A", "b": "B"})
    assert out == {"k": ["A", 3, {"n": "B"}]}
