"""Fakes that record every effect they perform into a shared effect log."""


def claim(log, effect):
    for entry in log:
        if entry["effect"] == effect:
            entry["claimed"] = True


class FakeStore:
    def __init__(self, log):
        self._log = log
        self.data = {}

    def write(self, key, value):
        self._log.append({"effect": "store.write " + key, "claimed": False})
        self.data[key] = value

    def read(self, key):
        return self.data.get(key)


class FakeClock:
    def __init__(self, now=0):
        self._now = now

    def now(self):
        return self._now


class FakeNotifier:
    def __init__(self, log):
        self._log = log

    def notify(self, event, value):
        self._log.append({"effect": "notifier.notify " + event, "claimed": False})
