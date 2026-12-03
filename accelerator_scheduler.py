"""Isolated local DAG scheduler candidate. No provider calls, deployment or persistence."""
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from dataclasses import dataclass, field
from typing import Callable, Any, Mapping
from types import MappingProxyType

@dataclass(frozen=True)
class Task:
    id: str
    run: Callable[[Mapping[str, Any]], Any]
    dependencies: tuple[str, ...] = ()
    # Retries are permitted only when caller attests idempotence.
    idempotent: bool = False
    max_retries: int = 0

@dataclass
class Report:
    values: dict = field(default_factory=dict)
    failures: dict = field(default_factory=dict)
    skipped: dict = field(default_factory=dict)
    attempts: dict = field(default_factory=dict)


def validate(tasks):
    nodes = {}
    for t in tasks:
        if not isinstance(t.id, str) or not t.id or t.id in nodes:
            raise ValueError('empty or duplicate task ID')
        if not callable(t.run) or len(set(t.dependencies)) != len(t.dependencies):
            raise ValueError(f'invalid task: {t.id}')
        if type(t.max_retries) is not int or not 0 <= t.max_retries <= 3 or (t.max_retries and not t.idempotent):
            raise ValueError(f'unsafe retry configuration: {t.id}')
        nodes[t.id] = t
    for t in nodes.values():
        if any(d not in nodes for d in t.dependencies):
            raise ValueError(f'unknown dependency: {t.id}')
    # Kahn topological validation before any task runs.
    remaining = {k: set(t.dependencies) for k, t in nodes.items()}
    while remaining:
        roots = [k for k, deps in remaining.items() if not deps]
        if not roots:
            raise ValueError('dependency cycle')
        for k in roots:
            del remaining[k]
        for deps in remaining.values():
            deps.difference_update(roots)
    return nodes


def execute(tasks, max_workers=5):
    if type(max_workers) is not int or not 1 <= max_workers <= 5:
        raise ValueError('max_workers must be an integer from 1 to 5')
    nodes = validate(tasks)
    report = Report()
    pending = dict(nodes)
    running = {}
    def invoke(t, inputs):
        for attempt in range(1, t.max_retries + 2):
            try:
                return True, t.run(inputs), attempt
            except Exception as exc:
                if attempt == t.max_retries + 1:
                    # Never include potentially sensitive exception messages.
                    return False, type(exc).__name__, attempt
    if not nodes:
        return report
    if all(not t.dependencies for t in nodes.values()):
        # Independent tasks need no dependency polling. Each invocation still
        # enforces the same retry, isolation, and worker-count rules.
        inputs = MappingProxyType({})
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            for k, (ok, value, count) in zip(nodes, pool.map(lambda t: invoke(t, inputs), nodes.values())):
                report.attempts[k] = count
                (report.values if ok else report.failures)[k] = value
        return report
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        while pending or running:
            changed = True
            while changed:
                changed = False
                for k, t in list(pending.items()):
                    if any(d in report.failures or d in report.skipped for d in t.dependencies):
                        report.skipped[k] = 'dependency failed'
                        del pending[k]
                        changed = True
            for k, t in list(pending.items()):
                if len(running) >= max_workers:
                    break
                if all(d in report.values for d in t.dependencies):
                    inputs = MappingProxyType({d: report.values[d] for d in t.dependencies})
                    running[pool.submit(invoke, t, inputs)] = k
                    del pending[k]
            if not running:
                if pending:
                    raise RuntimeError('scheduler stalled after graph validation')
                break
            done, _ = wait(running, return_when=FIRST_COMPLETED)
            for f in done:
                k = running.pop(f)
                ok, value, count = f.result()
                report.attempts[k] = count
                (report.values if ok else report.failures)[k] = value
    return report
