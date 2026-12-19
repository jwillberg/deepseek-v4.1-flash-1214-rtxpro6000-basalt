"""Exercise the actual Python PMATCH selection without a GPU or a server."""
import ast
import threading
from pathlib import Path
from types import SimpleNamespace


tree = Path(Path(".build/r11-compact-source").read_text().strip())
source = tree / "serve/engine/process_slots.py"
method = next(n for n in ast.walk(ast.parse(source.read_text()))
              if isinstance(n, ast.FunctionDef) and n.name == "_meet")
scope = {}
exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), "exec"), scope)


class Sent(Exception):
    pass


def capture(message):
    raise Sent(message)


def select(busy=1, hot=0, repeat=False, gen=1, diff=1, cancel=0, count=3):
    waiting = {}
    for i in range(count):
        flag = threading.Event()
        if cancel == i + 1:
            flag.set()
        key = (1 if i == 0 else gen, 700 + i)
        waiting[key] = (1 if repeat else i + 1, flag, 100000 + (diff if i else 0))
    fake = SimpleNamespace(_waiting77=waiting, _hot_active=hot, slot_cv=threading.Condition(),
                           slot_busy=[i < busy for i in range(4)], _send=capture)
    try:
        scope["_meet"](fake, 700, 1)
    except Sent as e:
        return str(e)
    raise AssertionError("no selection")


one = "PMATCH 700"
full = one + " pack61=701 702"
assert select() == full
assert select(count=1) == one and select(count=2) == one
assert select(count=4) == full
assert select(diff=1024) == full and select(diff=1025) == one
assert select(cancel=2) == one
for opts in [dict(hot=1), dict(repeat=True), dict(gen=2), dict(cancel=1)]:
    assert select(**opts) == one
for occupied in (0, 2, 3, 4):
    assert select(busy=occupied) == one
print("15 full-group selection cases passed")
