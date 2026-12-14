import asyncio

from workplace.gate import gate
from workplace.tasks import TASKS


def test_gate_all_tasks():
    assert asyncio.run(gate(list(TASKS), seeds=2))
