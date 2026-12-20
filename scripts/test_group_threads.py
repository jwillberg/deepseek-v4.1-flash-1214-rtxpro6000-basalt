"""Exercise the actual Python ProcessEngine with the upstream CPU subprocess fixture.
A simulated group reads two heads. A third handle is admitted before the second.
The model is not executed and no inference speed can be derived from this fixture.
"""

import concurrent.futures as cf
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from unittest.mock import patch

if len(sys.argv) != 3 or sys.argv[2] not in ("base", "fixed") or not __debug__:
    raise SystemExit(f"Run with assertions enabled: python3 {sys.argv[0]} SOURCE_DIR base|fixed")
src = Path(sys.argv[1]).resolve()
fixed = sys.argv[2] == "fixed"
sys.path.insert(0, str(src))
from serve.tests.test_parallel import FAKE_BATCH, ProcessEngine

os.environ["BASALT_COHORT61"] = "1"
os.environ["BASALT_HOT_PREFILL"] = "0"


def edit(old, new):
    global FAKE_BATCH
    assert FAKE_BATCH.count(old) == 1, old
    FAKE_BATCH = FAKE_BATCH.replace(old, new)


edit("held_slot = {}       #", "held_slot = {b:[20+b]*3072 for b in range(4)}       #")
edit(
    "        pids = prompts[int(line.split()[1])]",
    """        pids = prompts[int(line.split()[1])]
        suffix = ""
        if " pack61=" in line and not active and not set(held_slot).difference(range(4)):
            leader=int(line.split()[1])
            second=int(line.split(" pack61=")[1].split()[0])
            for b,h in enumerate((leader,second)):
                held_slot[b]=prompts[h][:-3]
            suffix = """
    + repr(" slots61=0,1" if fixed else "")
    + """ + f" g61=10,{leader},{second}"
            log.write(f"MEMBERS {leader} {second}\\n")
            log.flush()""",
)
edit(
    'print(f"PMATCH {line.split()[1]} {pairs}".rstrip(),',
    'print(f"PMATCH {line.split()[1]} {pairs}{suffix}".rstrip(),',
)
edit(
    "            held_slot.pop(slot, None)             # the run overwrites what the slot held",
    """            log.write(f"ASSIGN {hh} {slot} {match(slot, [int(x) for x in ids])}\\n")
            log.flush()
            held_slot.pop(slot, None)""",
)


def replay(j):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "fake.py"
        path.write_text(FAKE_BATCH)
        log = Path(d) / "use"
        real = subprocess.Popen
        with patch.object(
            subprocess, "Popen", lambda cmd, **kw: real([sys.executable, str(path), *cmd[1:]], **kw)
        ):
            e = ProcessEngine(
                "basalt",
                ["--max-running", "4", "--log", str(log), "--continuous", "--slot0solo", "--ready", "8192"],
            )
        try:
            e.slot_held = [3072] * 4
            e.slot_owner = {j: "old" + str(j) for j in range(4)}
            e.slot_used = [10.0, 1.0, 2.0, 3.0]
            ready = threading.Barrier(4, timeout=8)
            start = [threading.Event() for i in range(5)]
            start[0].set()
            loc = threading.local()
            hold = e._hold_prompt
            take = e._take_control
            release = e._release_control

            def wrapped_hold(*args):
                h, n = hold(*args)
                loc.h = h
                return h, n

            def controlled(*args, **kw):
                if not hasattr(loc, "index"):
                    ready.wait()
                    with e.slot_cv:
                        order = [h for g, h in e._group61]
                        order[1], order[2] = order[2], order[1]
                        loc.index = order.index(loc.h)
                    assert start[loc.index].wait(8)
                return (yield from take(*args, **kw))

            def after():
                release()
                start[loc.index + 1].set()

            e._hold_prompt = wrapped_hold
            e._take_control = controlled
            e._release_control = after

            def one(i):
                return [
                    t
                    for t in e.generate_batched(
                        [65 + i] * 3072, 64, {}, threading.Event(), session="s" + str(i)
                    )
                    if t is not None
                ]

            with cf.ThreadPoolExecutor(4) as pool:
                results = list(pool.map(one, range(4), timeout=15))
            assert all(len(x) > 0 and x == results[0] for x in results)
            lines = [s.split() for s in log.read_text().splitlines()]
            groups = [x[1:] for x in lines if x[0] == "MEMBERS"]
            assignments = [x[1:] for x in lines if x[0] == "ASSIGN"]
            assert len(groups) == 1 and len(assignments) == 4, (lines, results)
            selected = [int(m) for h, b, m in assignments if h in groups[0]]
            assert not any(e.slot_busy) and not getattr(e, "_prepared_slots", {})
            print(j, groups, assignments, "prepared reused", sum(selected), flush=True)
            assert selected == ([3069, 3069] if fixed else [3069, 0]), selected
        finally:
            e.unload()


for j in range(1, 4):
    replay(j)
