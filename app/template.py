import re
from typing import Any

_PATTERN = re.compile(r"\{([a-zA-Z_]\w*)\}")


def resolve(text: Any, variables: dict) -> Any:
    if not isinstance(text, str):
        return text
    return _PATTERN.sub(lambda m: str(variables.get(m.group(1), m.group(0))), text)


def resolve_deep(obj: Any, variables: dict) -> Any:
    if isinstance(obj, dict):
        return {k: resolve_deep(v, variables) for k, v in obj.items()}
    if isinstance(obj, list):
        return [resolve_deep(v, variables) for v in obj]
    return resolve(obj, variables)
