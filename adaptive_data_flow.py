"""Bounded process-local optimization of authorized provider metadata.
No prompt/response caching, paid calls, background traffic, or carrier access.
"""
import hashlib
import math
import threading
import time

class CatalogCache:
    def __init__(self, ttl=30, clock=time.monotonic):
        self.ttl = ttl
        self.clock = clock
        self.lock = threading.Lock()
        self.scope = None
        self.value = ()
        self.expiry = 0
        self.hits = 0
        self.loads = 0

    def get(self, credential, load):
        scope = hashlib.sha256(credential.encode()).digest()
        # Single flight: concurrent callers share one fresh catalog lookup.
        with self.lock:
            if self.scope == scope and self.clock() < self.expiry:
                self.hits += 1
                return list(self.value)
            self.scope, self.value, self.expiry = None, (), 0
            self.loads += 1
            models = tuple(sorted(set(load())))
            if models:
                self.scope, self.value = scope, models
                self.expiry = self.clock() + self.ttl
            return list(models)

class AdaptiveRouter:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = threading.Lock()
        self.stats = {}
        self.calls = 0

    def observe(self, model, seconds, ok):
        if not math.isfinite(seconds) or seconds < 0:
            return
        with self.lock:
            old = self.stats.get(model, (seconds, 0., 0))
            self.stats[model] = (.75*old[0]+.25*seconds,
                                 .75*old[1]+.25*(not ok), self.clock())
            if len(self.stats) > 256:
                self.stats.pop(min(self.stats, key=lambda m:self.stats[m][2]))

    def choose(self, models, count):
        with self.lock:
            self.calls += 1
            now = self.clock()
            def score(m):
                s = self.stats.get(m)
                return 2. if not s or now-s[2] > 900 else s[0]+12*s[1]
            ranked = sorted(set(models), key=lambda m:(score(m),m))
            if self.calls % 10 == 0:
                ranked.sort(key=lambda m:self.stats.get(m,(0,0,0))[2])
            chosen, families = [], set()
            for m in ranked:
                family = m.split("/",1)[0]
                if family not in families:
                    chosen.append(m)
                    families.add(family)
                if len(chosen) == count:
                    return chosen
            chosen.extend(m for m in ranked if m not in chosen)
            return chosen[:count]

catalog_cache = CatalogCache()
router = AdaptiveRouter()
