import unittest

from scripts.test_offline import NetworkGuard


class OfflineGuardTests(unittest.TestCase):
    def test_local_dashboard_is_allowed(self):
        guard = NetworkGuard()
        for host in ['127.0.0.1', '::1', b'localhost']:
            guard('socket.getaddrinfo', (host, 8766, 0, 0, 0))
            guard('socket.connect', (None, (host, 8766)))
        self.assertEqual(guard.blocked, [])

    def test_caught_errors_still_count_without_recording_destinations(self):
        guard = NetworkGuard()
        guard.current = self.id()
        for event, args in [('socket.getaddrinfo', ('private.example', 443, 0, 0, 0)),
                            ('socket.connect', (None, ('192.0.2.1', 443))),
                            ('socket.sendto', (None, ('2001:db8::1', 53)))]:
            with self.assertRaises(OSError):
                guard(event, args)
            self.assertEqual(guard.blocked[-1], (self.id(), event))
        self.assertEqual(len(guard.blocked), 3)
