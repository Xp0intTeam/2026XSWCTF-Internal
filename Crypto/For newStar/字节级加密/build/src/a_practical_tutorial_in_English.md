# Python 3.16 Basic Syntax: From 3.9 to 3.16, in the Order It Became Standard

This guide is about **basic Python syntax**, written against **Python 3.16**. Modern Python syntax was not designed in one go: it accumulated version by version, and each feature "became standard" at a different moment. So the chapters below follow that order, starting from what every Python 3 release has always had, then walking through 3.9 builtins generics and relaxed decorators (PEP 585, PEP 614), 3.10 pattern matching and the `|` union (PEP 634, PEP 604), 3.11 exception groups (PEP 654), 3.12 f-strings in the grammar and type parameters (PEP 701, PEP 695), 3.13 async `yield from` and annotation scopes, 3.14 template strings and deferred annotations (PEP 750, PEP 649), 3.15 lazy imports, `frozendict` and comprehension unpacking (PEP 810, PEP 814, PEP 798), and 3.16 iterator updates. The two version-independent chapters open and close the timeline: chapter 1 covers the punctuation and literals every release has, and chapter 2 covers the operators, comprehensions and `with` idioms that were standard from 3.0 onwards. So chapters 1 and 2 are the parts that do not follow the date order; every chapter from 3 to 10 does, and chapter 11 is the closing checklist.

## 1. The Universal Base (Python 3.0 and later): Modules, Literals, Indentation and Punctuation

None of this belongs to a single version. It is the syntax floor that every feature in later chapters builds on, so it comes first in the timeline.

### 1.1 Modules, Indentation and Comments

Python source is plain text. A `#` starts a comment that runs to the end of the line. A string bounded by triple quotes `"""` or `'''` can span lines, and becomes a docstring when it opens a module, class or function. Blocks are delimited by indentation (4 spaces by convention), not by braces. A logical line can be continued with `\`, or it may wrap freely inside `()`, `[]` and `{}`. Several simple statements may share one line when separated by `;`, though one statement per line is clearer.

```python
#!/usr/bin/env python3
"""Show the basic conventions of module structure and indentation."""
import sys

LIMIT = 10          # inline comment: explain why, not what
def demo(x):
    if x > LIMIT:
        return "too big"
    else:
        return "ok"
```

### 1.2 Number and String Literals

Number literals include decimal ints (underscores are decoration, not part of the value: `1_000_000`), octal `0o755`, hex `0xFF`, binary `0b1010`, floats (`3.5`, `1e-9`) and complex numbers (`2 + 3j`). Strings may use single quotes `'...'` or double quotes `"..."` with identical meaning. A prefix changes the literal: `r` for a raw string (backslashes stay literal, which regexes rely on), `b` for bytes, `f` for an f-string, and since 3.14 `t` for a template string. Adjacent string literals concatenate.

```python
path = r"C:\temp\data.txt"
raw_bytes = b"\x00\x01"
greeting = "Hello, " "Python 3.16!"
```

### 1.3 Operators and Punctuation, in One Table

Operators fall into two groups. The first group has been standard since Python 3 was born: unary `+` and `-`, `+ - * / // % **`, bitwise `& | ^ ~ << >>`, comparisons `== != < > <= >=`, indexing `[]`, attribute access `.`, keyword and mapping unpacking `**`, the ellipsis `...` (the `Ellipsis` object), and the walrus operator `:=` added in 3.8 (PEP 572). The second group arrived version by version: any expression may follow `@` only since 3.9 (PEP 614); `X | Y` is a union type only since 3.10 (PEP 604); `!r`, `!s` and `!a` conversion flags became grammar in 3.12 (PEP 701); the `t"..."` prefix became standard in 3.14 (PEP 750).

| Symbol | Meaning and typical use | Standard since |
| --- | --- | --- |
| `+` `-` | Addition and subtraction; `+5` and `-5` are unary; `->` annotates a return value | 3.0 (`->` via PEP 3107) |
| `*` | Multiplication; `*args` collects positional arguments; `[x, *rest]` unpacks; `*Ts` is a variadic type parameter | 3.0 (variadic type params 3.12) |
| `/` `//` | True division (`7 / 2` is `3.5`) and floor division (`7 // 2` is `3`); a lone `/` marks the end of positional parameters | 3.8 (positional marker) |
| `%` | Modulo (`7 % 2` is `1`); percent formatting `"%s" % value`, now superseded by f-strings | 3.0 |
| `**` | Power (`2 ** 10`); `**kwargs` collects keyword arguments; `{**a, **b}` merges dicts | 3.5 (PEP 448) |
| `@` | Decorator syntax; matrix multiplication (`A @ B`) | 3.9 (arbitrary expressions, PEP 614) |
| `==` `!=` | Equality and inequality; a single `=` is assignment only | 3.0 |
| `<` `>` `<=` `>=` | Ordering, including chained comparisons such as `0 < x < 10` | 3.0 |
| `&` `\|` `^` `~` `<<` `>>` | Bitwise and, or, xor, invert and shifts; set intersection, union and symmetric difference | 3.0 (`int \| None` union in 3.10) |
| `:=` | Walrus operator: assign while testing | 3.8 (PEP 572) |
| `()` `[]` `{}` | Grouping, calls, tuples; indexing and slicing, list displays; dicts and sets; an empty `{}` is a dict | 3.0 |
| `:` `,` `;` | A colon opens a suite, separates slices and mapping keys; commas separate items; semicolons separate statements | 3.0 |
| `...` | The `Ellipsis` literal, often a placeholder such as `x[...]` | 3.0 |
| `#` `\` `_` | Comment marker; line continuation and escapes; a wildcard in `case _:` or a digit separator | 3.0 |
| `f` prefix, `!` | f-string interpolation and `!r`, `!s`, `!a` conversion flags | 3.12 (PEP 701) |
| `t` prefix | Template string literal | 3.14 (PEP 750) |

The takeaway is simple: almost every `SyntaxError` comes from one wrong or missing symbol, so knowing each symbol's job turns debugging from guessing into diagnosis.

## 2. Logic Operators, Comprehensions and `with` (Python 3.0)

Stepping back to the starting point of the timeline, `and`, `or`, `not` and the conditional expression have been standard since Python 3 was born. They are not new, yet they run through every later chapter, so they belong here next to the punctuation table. `and` returns its first falsy operand (the last when all are truthy); `or` returns its first truthy operand (the last when all are falsy); `not` always returns a `bool`.

```python
label = name and name.strip() or "anonymous"           # classic, but hazardous
label = name.strip() if name and name.strip() else "anonymous"   # the explicit form

def is_ready(user):
    return bool(user) and user.active and not user.locked
```

The first line shows the trap: when `name.strip()` is empty, `or` quietly takes `"anonymous"`, so the conditional expression with `else` is safer. Why do conditional expressions use `if` and `else` instead of `? :`? Because both keywords are already reserved, and one obvious spelling is easier to learn than two, so the borrowed `&&`, `||` and `?:` forms never entered the grammar.

Precedence matters in practice: `not` binds more tightly than comparisons, comparisons more tightly than `and`, and `and` more tightly than `or`, so `not a and b` means `(not a) and b`. Thanks to short-circuit evaluation, `and` and `or` evaluate only what they need, so `users and users[0]` never indexes an empty list, and such a guard often replaces an `if` statement. Remember that `bool` is a subclass of `int`, so `True + True` is `2`: legal but surprising, so avoid relying on it, and parenthesise any mix of `and` and `or`.

Comprehensions and generator expressions are another cross-version base: `[x * x for x in range(5) if x % 2]`, `{k: v for k, v in pairs}`, `(x for x in items)` and `{x for x in items}` express steps and filters on one line. Since 3.12 comprehensions are inlined (PEP 709), so their target does not leak into local variables, and since 3.15 `*` unpacking flattens several iterables in one go.

```python
squares = [x * x for x in range(5) if x % 2]
pairs = [(k, v) for k, v in {"a": 1}.items()]
flatten = [x for row in [[1, 2], [3, 4]] for x in row]
```

The `with` statement is base syntax too: several context managers may share one line, or wrap inside parentheses since 3.10, and resources close on exit.

```python
with open("data.txt", encoding="utf-8") as src, open("log.txt", "w", encoding="utf-8") as log:
    log.write(src.read())

with (
    open("data.txt", encoding="utf-8") as f,
    open("log.txt", "w", encoding="utf-8") as g,
):
    g.write(f.read())
```

## 3. Python 3.9: Builtin Generics, Dict Merging and Relaxed Decorators

3.9 retired the old LL(1) parser in favour of a PEG parser (PEP 617), which made a few grammar relaxations possible, and those spellings are now the standard.

- Builtin collections take type arguments directly: `list[int]`, `dict[str, int]`, so `List` and `Dict` from `typing` are no longer needed (PEP 585).
- Dictionaries gained merge and update operators: `a | b` builds a new dict and `a |= b` updates in place (PEP 584).
- Any expression may follow `@`, not just a dotted name plus one call (PEP 614).

```python
def greet_all(names: list[str]) -> None:
    for name in names:
        print("Hello", name)

DEFAULTS = {"retry": 3, "timeout": 5}
settings = DEFAULTS | {"timeout": 30}     # merge; the right side wins
DEFAULTS |= {"debug": False}              # update in place

def quark(fn):
    return fn
def zebra(n):
    return lambda f: f
@zebra(2)                                 # any expression works as a decorator
def work(): ...
```

Since 3.9, annotations on builtin collections no longer drag along `from typing import List`: the standard collections parametrise themselves.

## 4. Python 3.10: Pattern Matching and Union Types

3.10 turned two of the widest-reaching syntax changes into standards: the `match` statement (PEP 634) and `X | Y` union types (PEP 604).

```python
match command:
    case ["go", direction]:                    # sequence pattern
        move(direction)
    case [x, y, *rest]:                        # starred sequence pattern
        pair(x, y, rest)
    case {"name": str(name), **extra}:           # mapping pattern
        print(name, extra)
    case Point(x=0, y=0):                       # class pattern
        print("origin")
    case Point(x=int() | float() as value):        # or-pattern with capture
        print(value)
    case str() if command:                      # guard clause
        print(command)
    case _:                                      # wildcard
        pass
```

Using `as` inside or-patterns, adding guards such as `case n if n > 0:`, and describing data by its attributes removes long `isinstance` chains. A capture name in a class pattern binds rather than refers to an outer variable; to match an outer constant, write it as a dotted name such as `Color.RED`.

Union types come from the same generation:

```python
def square(number: int | float) -> int | float:
    return number ** 2

name: str | None = None          # no typing.Optional needed
isinstance(1, int | str)         # True: isinstance accepts unions too
```

3.10 also legalised parenthesised multi-line `with` statements, and added friendlier messages such as `SyntaxError: '{' was never closed`; that is not new syntax, yet it quickly makes daily debugging easier.

## 5. Python 3.11: Exception Groups with `except*`, Exception Notes and Precise Error Locations

3.11 introduced exception groups (`ExceptionGroup`, `BaseExceptionGroup`) and `except*` to match their subgroups (PEP 654). Exceptions may now carry context notes via `add_note()` (PEP 678), and tracebacks point at the exact failing expression (PEP 657).

```python
try:
    raise ExceptionGroup("work failed", [ValueError("bad"), KeyError("missing")])
except* ValueError as eg:
    print("value problems:", [str(e) for e in eg.exceptions])
except* KeyError as eg:
    print("key problems:", [str(e) for e in eg.exceptions])
```

A plain `except:` may not be mixed with `except*` in the same `try`. Each handler receives a new group holding only the exceptions it matched, and the unhandled remainder is re-raised automatically. Notes make diagnosis clearer:

```python
try:
    open("flag", "w").write("{{ FLAG_PLACEHOLDER }}")
except OSError as exc:
    exc.add_note("fail to generate flag")
    raise
```

## 6. Python 3.12: f-Strings in the Grammar, Type Parameters and `type` Aliases

3.12 matters to every Python user for two reasons: f-strings became part of the grammar (PEP 701), so quotes may be reused, expressions may span lines and backslashes are allowed; and type parameters plus the `type` statement arrived (PEP 695).

```python
songs = ["Take me back to Eden", "Alkaline"]
print(f"This is the playlist: {", ".join(songs)}")     # quote reuse since 3.12

message = f"""result: {", ".join(
    str(n) for n in [1, 2, 3]     # multi-line expressions and comments work
)}"""
```

```python
type Money = float                          # the type statement (3.12)

class Box[T]:                               # generic class: parameters in brackets
    def __init__(self, value: T) -> None:
        self.value = value

def first[T](values: list[T]) -> T | None:   # generic function
    return values[0] if values else None

type IntFunc[**P] = Callable[P, int]         # variadic ParamSpec
type LabeledTuple[*Ts] = tuple[str, *Ts]      # variadic TypeVarTuple
```

The `|` union (3.10) plus bracketed parameters (3.12) mean signatures rarely need `typing` wrappers any more. The old `TypeVar` and `Generic` spellings still work, they are just noisier.

## 7. Python 3.13: Async `yield from` and Annotation Scopes

3.13 let async generators use `yield from` and `return value` (an extension of PEP 525), and made type parameters and `type` statements evaluate annotations in an annotation scope (PEP 695 semantics).

```python
async def chunks(source):
    async for item in source:
        yield item

async def relay(source):
    yield from chunks(source)      # async generators support yield from since 3.13
    return 0                      # and may return a value at the end
```

The annotation scope is subtler: a type parameter declared in a class body or function body is visible only inside its declaration and nested scopes, never outside.

```python
class Builder[T]:
    alias = list[T]               # T is visible only inside this class body

def make() -> list[int]:          # the annotation on the right is evaluated on demand
    return []
```

## 8. Python 3.14: Template Strings and Deferred Annotations

The headline syntax of 3.14 is the template string, written with a `t` prefix (PEP 750). Instead of joining text immediately, it produces a `Template` object that keeps literal fragments and interpolated values apart, handing them to a renderer.

```python
from string.templatelib import Interpolation, Template

name = "Ada"
language = "Python"
template = t"Hello, {name}! You are writing {language} code."
print(template.strings)          # ('Hello, ', '! You are writing ', ' code.')
print(template.values)           # ('Ada', 'Python')

def render_html(template: Template) -> str:
    parts = []
    for part in template:
        if isinstance(part, Interpolation):
            parts.append(escape_html(str(part.value)))
        else:
            parts.append(part)
    return "".join(parts)
```

Unlike an f-string, a t-string is not rendered at once: it is data describing text and interpolations, so an HTML, SQL, shell or translation renderer can each escape values for its own target.

The same release established deferred evaluation of annotations (PEP 649, PEP 749). Annotations on functions, classes and modules are no longer evaluated at definition time, so forward references need not be quoted. The `annotationlib` module reads them in `VALUE`, `FORWARDREF` or `STRING` format.

```python
def func(arg: Undefined):      # no error at definition time
    pass

from annotationlib import get_annotations, Format
get_annotations(func, format=Format.FORWARDREF)   # {'arg': ForwardRef('Undefined')}
```

3.14 also confirms that `return`, `break` and `continue` inside `finally` are not supported (PEP 765, which warned from 3.8 and became an error here), so a `finally` block may no longer change control flow.

## 9. Python 3.15: Lazy Imports, `frozendict`, `sentinel` and Unpacking in Comprehensions

3.15 made several builtins standard: explicit lazy imports with the `lazy` soft keyword (PEP 810), the immutable `frozendict` (PEP 814), unique sentinel values from `sentinel()` (PEP 661), and `*` or `**` unpacking inside comprehensions and generator expressions (PEP 798).

```python
lazy import json
lazy from pathlib import Path

print("Starting up...")                    # json and pathlib are not loaded yet
data = json.loads('{"key": "value"}')        # the first use imports the module

MISSING = sentinel("MISSING")               # a unique sentinel value
config = frozendict(x=1, y=2)
config["z"] = 3                             # TypeError: frozendict is immutable

lists = [[1, 2], [3, 4], [5]]
flat = [*L for L in lists]                  # [1, 2, 3, 4, 5]
merged = {**d for d in [{"a": 1}, {"b": 2}]}   # {'a': 1, 'b': 2}
```

The `lazy` keyword works only at module scope: using it inside a function, a class body or a `try` block raises `SyntaxError`, and star imports or `__future__` imports cannot be lazy. 3.15 also made UTF-8 the default encoding (PEP 686), so `open()` no longer depends on the locale, which turns omitting `encoding` from a bug into predictable behaviour.

## 10. Python 3.16: Iterator Updates for `iter`, `aiter` and `anext`

3.16 is still in development: the 3.16.0a1 alpha shipped in October 2025, and the final release follows the yearly cycle in autumn 2026. Its language changes are mostly small iterator improvements. `iter()` accepts a `stop_exception` parameter and renamed its second parameter to `stop_value`, which may now be passed by keyword; `aiter()` accepts the same two parameters.

```python
lines = iter(input, None)                                 # stop at None
def read_until_marker(fh):
    return iter(fh.readline, "", "marker line")               # stop at a marker string

async for chunk in aiter(read_stream, stop_value=b""):
    process(chunk)                                        # stop at an empty chunk
```

3.16 also allows casting a multidimensional F-contiguous view to one dimension and adds an `order` parameter to `memoryview.cast()`; `order='F'` returns a zero-copy column-major view, which helps when interfacing with column-major libraries. Frame objects now support weak references, so a debugger may attach extra data to a live frame without keeping the whole chain alive. None of this is a new statement; each makes existing syntax useful in more places. Names such as `zoneinfo` or `zeta` are nothing special here: an identifier may mix ASCII letters, digits and underscores, and the compiler does not care whether you write `Zeta` or `alpha`.

## 11. Closing Checklist

- Prefer f-strings for simple formatting, and t-strings (3.14) when values must be escaped or translated.
- Use `match` (3.10) when shape matters, and plain `if` when the condition is simple.
- Keep logical conditions shallow, and parenthesise any mix of `and` and `or`.
- Use `except*` (3.11) only together with exception groups.
- Keep annotations accurate: since 3.14 they are evaluated on demand, and the runtime does not check types.
- Use builtin generics such as `list[int]` since 3.9, and prefer `def f[T]` plus the `type` statement over `TypeVar` and `Generic` since 3.12.
- Consider `lazy import` (3.15) at the top of a module, remembering it works only at module scope.
- Keep one statement per line unless several tiny statements are genuinely related.
- When migrating, treat `SyntaxWarning` and `FutureWarning` as errors, and read the official What's New page.
- Remember that a price such as `$5` is just text, while `x`, `Y`, `Z` and `J` are ordinary identifiers: syntax is about symbols, not about the letters you pick for names.
