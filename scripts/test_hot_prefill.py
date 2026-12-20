"""Run without a GPU, after scripts/runtime-source.sh."""
import runpy
import threading
from pathlib import Path
from types import SimpleNamespace


tree = Path(Path(".build/runtime-source").read_text().strip())
mod = runpy.run_path(str(tree / "serve/engine/hot_prefill.py"))
plan, remember = mod["plan"], mod["remember"]
engine = SimpleNamespace(gen=1, slot_cv=threading.Condition(),
                         _run=SimpleNamespace(prefill_epoch=0, prefill_hints={}))
text = "a" * 150000 + "b" * 5000
key, cost, _ = plan(engine, 1, text, 100000, "one")
assert cost == 100000
remember(engine, key, 100000)
assert plan(engine, 1, text + " next", 100072, "one")[1] == 328
assert plan(engine, 1, text, 100000, "two")[1] == 100000
assert plan(engine, 1, text[:90000] + "z" + text[90001:], 100000, "one")[1] == 100000
assert plan(engine, 1, text[:-4096], 99000, "one")[1] == 99000
assert plan(engine, 1, text, 109000, "one")[1] == 109000
assert plan(engine, 2, text, 100000, "one")[1] == 100000
engine._run.prefill_hints[key] = (100000, -10000)
assert plan(engine, 1, text, 100000, "one")[1] == 100000
for i in range(40):
    remember(engine, plan(engine, 1, text, 100000, str(i))[0], 100000)
assert len(engine._run.prefill_hints) == 32
engine.gen = 2
old = dict(engine._run.prefill_hints)
remember(engine, key, 100000)
assert old == engine._run.prefill_hints
print("Scheduling hints passed")
