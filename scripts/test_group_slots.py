"""Simulate successful native joint reads and run the actual server up to its BGEN command."""

import itertools
import os
import queue
import sys
import threading
from pathlib import Path

if len(sys.argv) != 3 or sys.argv[2] not in ("base", "fixed") or not __debug__:
    raise SystemExit(f"Run with assertions enabled: python3 {sys.argv[0]} SOURCE_DIR base|fixed")
src = Path(sys.argv[1]).resolve()
fixed = sys.argv[2] == "fixed"
sys.path.insert(0, str(src))
from serve.engine.process import AdmissionQueue
from serve.engine.errors import EngineError
from serve.tests.test_parallel import PickSlot

os.environ["BASALT_COHORT61"] = "0"  # staged entries below, no wall-clock coalescing or GPU


class Done(Exception):
    pass


def engine(n=3072, ids=(0, 1), long=False, foreign=False):
    e = PickSlot().engine(4)
    e.gen = 1
    e._yielded = None
    e._prepared_slots = {}
    e.slot_cancelled = [False] * 4
    e.slot_owner = {j: "old" + str(j) for j in range(4)}
    if foreign:
        e.slot_owner.clear()
    e.slot_used = [10.0, 1.0, 2.0, 3.0]
    e.slot_held = [n] * 4
    e.ctl = threading.Lock()
    e.slot_cv = threading.Condition()
    e.slot_ends = 0
    e.ctl_epoch = 0
    e.waiting = 0
    e.wait_lens = []
    e.admitting = 0
    e.admission = AdmissionQueue()
    e.slot_q = [queue.Queue() for _ in range(4)]
    e.slot_live = [None] * 4
    e.max_context = 1048576
    e.info = {"slot0_solo": 1, "continuous": 1}
    e.alive = lambda: True
    e.eos_ids = lambda: set()
    e._group61 = {}
    e._waiting77 = {}
    e.ids = ids
    e.n = n
    e.members = list(range(11, 11 + len(ids)))
    e.by = {}
    e.nonce = 0
    e.commits = []
    e.first = True
    e.commands = []
    e.flags = {h: threading.Event() for h in range(11, 16)}
    for h in e.members:
        if long:
            e._waiting77[(1, h)] = (f"s{h}", e.flags[h], n)
        else:
            e._group61[(1, h)] = (f"s{h}", e.flags[h])
    if long:
        e.slot_busy[0] = True

    def send(line):
        e.commands.append(line)
        if line.startswith("BGEN "):
            b = int(line.split()[1])
            h = int(line.split()[-1][1:])
            e.commits.append((h, b, e.by.get(b) == h))
            e.by.pop(b, None)
            raise Done

    def match(tag, born=None):
        line = e.commands[-1]
        h = int(line.split()[1])
        post = ""
        if e.first:
            assert h == 11 and " pack61=" in line, line
            e.first = False
            for b, member in zip(e.ids, e.members):
                e.by[b] = member
            post = (
                (" slots61=" + ",".join(map(str, ids)) if fixed else "")
                + " g61=25,"
                + ",".join(map(str, e.members))
            )
        pairs = []
        for b in range(4):
            length = n - 3 if b in e.by else e.slot_held[b]
            pairs.append(f"{length if e.by.get(b) == h else 0}:{length}")
        return f"PMATCH {h} " + " ".join(pairs) + post

    e._hold_prompt = lambda v, emb: (v[0], n)
    e._send = send
    e._drain_control = match
    return e


def run(e, h, session=None):
    try:
        list(e.generate_batched([h], 64, {}, e.flags[h], session=session or f"s{h}"))
    except Done:
        pass
    else:
        raise AssertionError(("BGEN missing", e.commands))
    assert not e.ctl.locked()
    b = e.commits[-1][1]
    e.slot_busy[b] = True
    return b


# Count attempts separately from successful reads. Waiting for the control
# channel alone must not disable grouping. A live slot or KV ticket can
# claim a slot without that lock, so it blocks a new group in the fixed build.
for size, ids in ((3072, (0, 1)), (100000, (1, 2, 3))):
    for condition in ("idle", "control_waiters", "slot_ticket", "kv_wait", "reserved"):
        e = engine(size, ids, long=size > 65536)
        if condition == "control_waiters":
            e.waiting = 3
        elif condition == "slot_ticket":
            e.admission.join()
        elif condition == "kv_wait":
            e.admission.room_refused(e.admission.arrive(), 0)
        elif condition == "reserved":
            e._prepared_slots[ids[0]] = (1, 99)
        e._drain_control = lambda *a, **kw: "PMATCH 11 0:0 0:0 0:0 0:0"
        e._meet(11, e.gen)
        offered = " pack61=" in e.commands[-1]
        assert offered == (not fixed or condition in ("idle", "control_waiters")), (size, condition)
print("Short and long joint read eligibility passed for five queue states each")

total = lost = 0
for order in itertools.permutations((1, 2, 3)):
    e = engine()
    e.slot_used = [10.0, *order]
    assert run(e, 11) == 0
    run(e, 13)
    run(e, 12)
    total += 1
    lost += not e.commits[-1][2]
    print("order", order, "actual BGEN (handle,slot,reuse)", e.commits)
assert total == 6 and lost == (0 if fixed else 2), (total, lost)
print("six orderings, lost", lost, "/", total)
# A prepared prompt in an old session's slot competes with an unowned slot, no racing arrival.
e = engine(ids=(2, 3))
e.slot_owner = {2: "old2", 3: "old3"}
run(e, 11)
print("unowned alternative, leader", e.commits)
assert e.commits[-1][2] == fixed
if not fixed:
    sys.exit(0)
checks = 0
for size, idslist in [
    (3072, itertools.permutations(range(4), 2)),
    (4096, itertools.permutations(range(4), 2)),
    (100000, itertools.permutations([1, 2, 3])),
]:
    for ids in idslist:
        for unowned in (0, 1):
            for order in itertools.permutations((12, 13, 14) if size < 65536 else (12, 13)):
                e = engine(size, ids, long=size >= 65536, foreign=unowned)
                for h in [11, *order]:
                    run(e, h)
                    if h in e.members:
                        assert e.commits[-1][2], e.commits
                assert not e._prepared_slots and len({b for _, b, _ in e.commits}) == len(order) + 1
                checks += 1
print("position and order variations passed", checks)
# Owner already prefilled can claim its exact slot even when all other slots are taken.
e = engine()
run(e, 11)
e.slot_busy[2:] = [True, True]
ticket = e.admission.join()
assert e.pick_slot([0] * 4, 3072) is None
assert run(e, 12) == 1
assert e.admission.waiters == [ticket]
# Cancelled member cannot strand a reservation, even when cancellation is mid-read.
e = engine()
read = e._drain_control


def cancel_read(*a, **kw):
    e.flags[12].set()
    return read(*a, **kw)


e._drain_control = cancel_read
run(e, 11)
assert not e._prepared_slots and not e._time61
e = engine()
run(e, 11)
assert e._prepared_slots == {1: (1, 12)}
e._take_control = lambda *args: iter(())
assert not list(e.generate_batched([12], 64, {}, e.flags[12]))
assert not e._prepared_slots and not e._time61
# Old generation cleanup cannot release a reused handle.
e = engine()
e._prepared_slots = {1: (2, 12)}
with e.slot_cv:
    e._forget_prepared((1, 12))
assert e._prepared_slots == {1: (2, 12)}
# PMATCH with no new metadata remains backwards compatible, bad ids fail closed.
for meta in ("", " slots61=2,2", " slots61=0,4", " slots61=0", " slots61=-1,2", " slots61=bad,2"):
    e = engine()
    e._drain_control = lambda *args, **kw: "PMATCH 11 3069:3069 0:3069 0:0 0:0" + meta + " g61=22.3,11,12"
    try:
        e._meet(11, 1)
    except EngineError:
        assert meta
    else:
        assert not meta and e._time61[(1, 12)] == 22.3
    assert not e._prepared_slots
print("FIFO owner, cancellation, generation isolation, legacy replies and malformed slot claims passed")
