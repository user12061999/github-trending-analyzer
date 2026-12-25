"""Bounded, per-dashboard record of outbound model requests."""
from collections import deque
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
import sys
from threading import Lock
from urllib.parse import urlsplit


_current = ContextVar('dashboard_activity', default=None)


class Activity:
    def __init__(self):
        self.events = deque(maxlen=100)
        self.lock = Lock()
        self.total = 0

    @contextmanager
    def track(self, action):
        token = _current.set((self, action))
        try:
            yield
        finally:
            _current.reset(token)

    def snapshot(self):
        with self.lock:
            return {'total': self.total, 'events': [dict(event) for event in self.events]}


@contextmanager
def outbound(provider, endpoint):
    context = _current.get()
    if context is None:
        yield
        return
    activity, action = context
    event = dict(time=datetime.now().astimezone().isoformat(timespec='seconds'), action=action,
                 provider=provider, host=urlsplit(endpoint).hostname, status='pending')
    with activity.lock:
        activity.total += 1
        activity.events.appendleft(event)
    print(event['time'], action, provider, event['host'], file=sys.stderr, flush=True)
    status = 'error'
    try:
        yield
        status = 'received'
    finally:
        with activity.lock:
            event['status'] = status
