"""Check a JSON-shaped dict against a dataclass, with plain reasons.

Standard library only. Runs on Python 3.9, so annotations use typing.Optional,
typing.Union, typing.List and typing.Dict, never `X | Y`.

`check(cls, data)` returns the object and no problems, or None and every
problem. A problem has a kind (`missing` or `invalid`), a location (field names
and list indexes), the value as given, and one reason:

    missing, "null, a value is required", not a number, not a finite number, not a whole number,
    not above N, above N, below N, not one of <values>, not text, not an object, not a list,
    needed with <field>

Field types the checker reads: float, int, str, a str-valued Enum, Dict[str, X],
List[X], a dataclass, and Optional[X] of any of these. Limits are declared with
`limits(gt=..., ge=..., le=..., one_of=..., each=...)` and run after the type check, on the
stored value. `one_of` works on a text field (not on a text Enum) and also on an int field.
`each=` puts limits on every value of a Dict field. Keys the class does not
declare are ignored. A NaN, Infinity or -Infinity in any number field gets "not a finite
number" before any limit is read.

A class may declare `TOGETHER: ClassVar[Tuple[Tuple[str, str], ...]]`, pairs of fields that go
together. When exactly one of a pair is given (present and not null), the other gets the
problem `needed with <field>`. A pair whose field already has a problem adds nothing.

A `null` counts as not given: a field with a default takes its default, and a required field
gets `null, a value is required`.

`read_json_input(path)` reads the JSON from the file at `path`, else from stdin, and exits
with code 1 on a read or JSON error; `checked_input(cls, data)` checks it and exits with code
3, `EXIT_INPUTS`, on a refused input.
"""

import dataclasses
import enum
import json
import math
import re
import sys
import typing
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Type, TypeVar, Union

T = TypeVar("T")

CHECKS: Tuple[str, ...] = ("gt", "ge", "le", "one_of", "each")

MISSING: Any = dataclasses.MISSING

Loc = Tuple[Union[str, int], ...]


def limits(
    *,
    gt: Optional[float] = None,
    ge: Optional[float] = None,
    le: Optional[float] = None,
    one_of: Optional[Tuple[Union[str, int], ...]] = None,
    each: Optional[Dict[str, float]] = None,
    default: Any = MISSING,
) -> Any:
    """A dataclass field carrying only the limits given."""
    given = {"gt": gt, "ge": ge, "le": le, "one_of": one_of, "each": each}
    return dataclasses.field(
        default=default, metadata={k: v for k, v in given.items() if v is not None}
    )


@dataclasses.dataclass(frozen=True)
class Problem:
    kind: str
    loc: Loc
    value: Any
    reason: str


CUT = 80
CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def plain(text: str) -> str:
    """The text with each control character as \\xNN, cut to CUT characters and `...`."""
    text = CONTROL.sub(lambda m: f"\\x{ord(m.group()):02x}", text)
    return text if len(text) <= CUT else text[:CUT] + "..."


def show(value: Any) -> str:
    """The value as JSON text: 120, -1234567, 100.00004, true, "500M".

    A JSON NaN or Infinity prints as nan or inf. The text goes through `plain`.
    """
    if isinstance(value, float) and value.is_integer():
        return plain(str(int(value)))
    if isinstance(value, float):
        return plain(repr(value))
    if isinstance(value, int) and not isinstance(value, bool):
        return plain(str(value))
    try:
        return plain(json.dumps(value))
    except RecursionError:
        return plain(_json_head(value, CUT + 1))


def _json_head(value: Any, size: int) -> str:
    """The first `size` characters (or more) of json.dumps(value), with no recursion.

    For a value too deep for json.dumps: the text is the same as its JSON, up to the cut.
    """
    out: List[str] = []
    length = 0
    todo: List[Any] = [value]
    while todo and length < size:
        item = todo.pop()
        if isinstance(item, _Text):
            part = item.text
        elif isinstance(item, list):
            part = "["
            todo.append(_Text("]"))
            for i in range(len(item) - 1, -1, -1):
                todo.append(item[i])
                if i:
                    todo.append(_Text(", "))
        elif isinstance(item, dict):
            part = "{"
            todo.append(_Text("}"))
            pairs = list(item.items())
            for i in range(len(pairs) - 1, -1, -1):
                todo.append(pairs[i][1])
                todo.append(_Text(json.dumps(str(pairs[i][0])) + ": "))
                if i:
                    todo.append(_Text(", "))
        else:
            part = json.dumps(item)
        out.append(part)
        length += len(part)
    return "".join(out)


@dataclasses.dataclass(frozen=True)
class _Text:
    """A piece of JSON text in the work list of `_json_head`."""

    text: str


def format_problem(p: Problem) -> str:
    """One line for a problem: `<location>[ = <value>]: <reason>`."""
    where = ""
    for part in p.loc:
        if isinstance(part, int):
            where += f"[{part}]"
        else:
            where += f".{plain(part)}" if where else plain(part)
    shown = "" if p.value is None else f" = {show(p.value)}"
    return f"{where or 'input'}{shown}: {p.reason}"


class _Bad:
    """Marks a value that failed its check; the problem is already recorded."""


BAD = _Bad()


def _optional_inner(t: Any) -> Optional[Any]:
    """X for Optional[X], else None."""
    if typing.get_origin(t) is Union:
        rest = [a for a in typing.get_args(t) if a is not type(None)]
        if len(rest) == 1 and len(typing.get_args(t)) == 2:
            return rest[0]
    return None


def _is_text_enum(t: Any) -> bool:
    return isinstance(t, type) and issubclass(t, enum.Enum) and issubclass(t, str)


def _require_supported(t: Any, owner: str) -> None:
    """Raise TypeError for a field type the checker does not read."""
    inner = _optional_inner(t)
    if inner is not None:
        _require_supported(inner, owner)
        return
    origin, args = typing.get_origin(t), typing.get_args(t)
    if origin is list and len(args) == 1:
        _require_supported(args[0], owner)
        return
    if origin is dict and len(args) == 2 and args[0] is str:
        _require_supported(args[1], owner)
        return
    if t in (float, int, str) or _is_text_enum(t) or dataclasses.is_dataclass(t):
        return
    raise TypeError(f"unsupported field type {t!r} for {owner}")


def _whole_in_64_bits(value: float) -> bool:
    """True when the float is whole and strictly inside the signed 64-bit range, +-2**63."""
    return value.is_integer() and -(2**63) < value < 2**63


def _limit_reason(value: Any, meta: Any) -> Optional[str]:
    """The reason a stored number breaks its limits, or None.

    `le` is read first, then `ge`, then `gt`. A NaN or an infinity never gets here:
    `_convert` refuses it first.
    """
    if "le" in meta and not (value <= meta["le"]):
        return f"above {meta['le']}"
    if "ge" in meta and not (value >= meta["ge"]):
        return f"below {meta['ge']}"
    if "gt" in meta and not (value > meta["gt"]):
        return f"not above {meta['gt']}"
    return None


def _convert(t: Any, value: Any, loc: Loc, meta: Any, problems: List[Problem]) -> Any:
    """The stored value for `value` as type `t`, or BAD after recording why."""

    def bad(reason: str) -> _Bad:
        problems.append(Problem("invalid", loc, value, reason))
        return BAD

    inner = _optional_inner(t)
    if inner is not None:
        return None if value is None else _convert(inner, value, loc, meta, problems)

    origin, args = typing.get_origin(t), typing.get_args(t)
    if origin is list:
        if not isinstance(value, list):
            return bad("not a list")
        items = [_convert(args[0], v, loc + (i,), {}, problems) for i, v in enumerate(value)]
        return BAD if any(v is BAD for v in items) else items
    if origin is dict:
        if not isinstance(value, dict):
            return bad("not an object")
        each = meta.get("each", {})
        pairs = {k: _convert(args[1], v, loc + (k,), each, problems) for k, v in value.items()}
        return BAD if any(v is BAD for v in pairs.values()) else pairs
    if dataclasses.is_dataclass(t):
        obj, found = check(t, value, loc)
        problems.extend(found)
        return BAD if found else obj
    if _is_text_enum(t):
        values = [m.value for m in t]
        if isinstance(value, str) and value in values:
            return t(value)
        return bad("not one of " + ", ".join(values))
    if t is str:
        if "one_of" in meta:
            if isinstance(value, str) and value in meta["one_of"]:
                return value
            return bad("not one of " + ", ".join(meta["one_of"]))
        return value if isinstance(value, str) else bad("not text")

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return bad("not a number")
    if isinstance(value, float) and not math.isfinite(value):
        return bad("not a finite number")
    if t is int:
        if isinstance(value, float) and not _whole_in_64_bits(value):
            return bad("not a whole number")
        stored: Union[int, float] = int(value)
        if "one_of" in meta and stored not in meta["one_of"]:
            return bad("not one of " + ", ".join(str(v) for v in meta["one_of"]))
    else:
        try:
            stored = float(value)
        except OverflowError:
            return bad("not a number")
    reason = _limit_reason(stored, meta)
    return bad(reason) if reason else stored


def check(cls: Type[T], data: Any, loc: Loc = ()) -> Tuple[Optional[T], List[Problem]]:
    """The object and [], or None and every problem, in field order, depth first."""
    if not isinstance(data, dict):
        return None, [Problem("invalid", loc, data, "not an object")]
    hints = typing.get_type_hints(cls)
    fields = dataclasses.fields(cls)
    for f in fields:
        _require_supported(hints[f.name], f"{cls.__name__}.{f.name}")
        for held in (f.metadata, f.metadata.get("each", {})):
            if "ge" in held and "gt" in held:
                raise TypeError(f"both ge and gt on {cls.__name__}.{f.name}")
        held_type = _optional_inner(hints[f.name]) or hints[f.name]
        if "one_of" in f.metadata and _is_text_enum(held_type):
            raise TypeError(f"one_of on a text Enum field: {cls.__name__}.{f.name}")
        if "one_of" in f.metadata and held_type not in (str, int):
            raise TypeError(
                f"one_of on a field that is not text or a whole number: {cls.__name__}.{f.name}"
            )
        if "each" in f.metadata and typing.get_origin(held_type) is not dict:
            raise TypeError(f"each on a field that is not a mapping: {cls.__name__}.{f.name}")

    problems: List[Problem] = []
    values: Dict[str, Any] = {}
    for f in fields:
        where = loc + (f.name,)
        t = hints[f.name]
        has_default = f.default is not MISSING or f.default_factory is not MISSING
        if f.name not in data:
            if not has_default:
                problems.append(Problem("missing", where, None, "missing"))
            continue
        value = data[f.name]
        if value is None and _optional_inner(t) is None:
            if not has_default:
                problems.append(Problem("missing", where, None, "null, a value is required"))
            continue
        stored = _convert(t, value, where, f.metadata, problems)
        if stored is not BAD:
            values[f.name] = stored

    for first, second in getattr(cls, "TOGETHER", ()):
        if any(p.loc[: len(loc) + 1] in ((*loc, first), (*loc, second)) for p in problems):
            continue
        given = [data.get(n) is not None for n in (first, second)]
        if given[0] != given[1]:
            gave, lacks = (first, second) if given[0] else (second, first)
            problems.append(Problem("invalid", loc + (lacks,), None, f"needed with {gave}"))

    if problems:
        return None, problems
    return cls(**values), []


def build(cls: Type[T], **values: Any) -> T:
    """check(cls, values); raise ValueError naming every problem."""
    obj, problems = check(cls, values)
    if problems:
        named = "; ".join(f"{'.'.join(map(str, p.loc))}: {p.reason}" for p in problems)
        raise ValueError(f"{cls.__name__}: {named}")
    return typing.cast(T, obj)


EXIT_INPUTS = 3  # the input was read but refused


def checked_input(cls: Type[T], data: Any) -> T:
    """The checked input, or one plain line per problem on stderr and exit 3."""
    obj, problems = check(cls, data)
    if problems:
        print("Error: Invalid input data:", file=sys.stderr)
        for p in problems:
            print(f"- {format_problem(p)}", file=sys.stderr)
        raise SystemExit(EXIT_INPUTS)
    return typing.cast(T, obj)


def read_json_input(path: Optional[Path], *, label: Optional[str] = None) -> Any:
    """The JSON read from `path`, else from stdin, or one line on stderr and exit 1.

    With `label`, each line names the file as `the <label> <path>`.
    """
    try:
        if path is not None:
            return json.loads(path.read_text(encoding="utf-8"))
        return json.loads(sys.stdin.buffer.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError) as e:
        source = "standard input" if path is None else path
        why = getattr(e, "strerror", None) or e
        if label is not None:
            print(f"Error: the {label} {source} cannot be read: {why}", file=sys.stderr)
        else:
            print(f"Error: cannot read {source}: {why}", file=sys.stderr)
        sys.exit(1)
    except (ValueError, RecursionError) as e:
        if label is not None:
            source = "standard input" if path is None else path
            print(f"Error: the {label} {source} is not valid JSON: {e}", file=sys.stderr)
        else:
            print(f"Error: Invalid JSON input: {e}", file=sys.stderr)
        sys.exit(1)
