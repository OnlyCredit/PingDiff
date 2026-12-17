"""Bounded provider tests. Workers never touch Tk, the database or game rules."""

from queue import SimpleQueue, Empty
from threading import Thread, Event, BoundedSemaphore
from . import firewall, probes
from time import monotonic

# A cancelled request can still be inside Windows DNS or connect(). Limit
# outstanding work across quick retries, including those in-flight calls.
_slots = BoundedSemaphore(16)


class PingRun:
    def __init__(self, hosts, preferred):
        self.deadline = monotonic() + 35
        self.stopped = Event()
        self.pending = SimpleQueue()
        self.ready = SimpleQueue()
        self.results = []
        self.total = len(hosts)
        for host, city in sorted(
            hosts.items(), key=lambda pair: preferred.get(pair[1], len(preferred))
        ):
            self.pending.put((host, city))

    def start(self):
        for _ in range(min(16, self.total)):
            Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        while not self.stopped.is_set():
            if not _slots.acquire(timeout=0.1):
                continue
            try:
                if self.stopped.is_set():
                    return
                try:
                    host, city = self.pending.get_nowait()
                except Empty:
                    return
                try:
                    test = probes.echo if host in probes.ECHO else firewall.tcp
                    samples = [v if v >= 0 else None for v in test(host, 3)]
                    item = (city, host, samples, "")
                except OSError:
                    item = (city, host, [], "Network error")
                except Exception as exc:
                    self.ready.put(exc)
                    return
                self.ready.put(item)
            finally:
                _slots.release()

    def collect(self):
        batch = {}
        while True:
            try:
                item = self.ready.get_nowait()
            except Empty:
                return batch
            if isinstance(item, Exception):
                raise item
            self.results.append(item)
            city, _, samples, _ = item
            valid = [v for v in samples if v is not None]
            batch[city] = sum(valid) / len(valid) if valid else None
