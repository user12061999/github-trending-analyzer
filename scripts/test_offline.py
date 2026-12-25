"""Run the unittest suite with external Python socket requests blocked."""
import gc
import ipaddress
from pathlib import Path
import sys
import unittest
import warnings


ROOT = Path(__file__).resolve().parents[1]


def is_local(host):
    if isinstance(host, bytes):
        host = host.decode('ascii', errors='replace')
    if host == 'localhost':
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class NetworkGuard:
    def __init__(self):
        self.current = 'test discovery'
        self.blocked = []

    def __call__(self, event, args):
        if event in ('socket.getaddrinfo', 'socket.gethostbyname', 'socket.gethostbyaddr'):
            host = args[0]
        elif event in ('socket.connect', 'socket.sendto', 'socket.sendmsg', 'socket.getnameinfo'):
            address = args[-1]
            if not isinstance(address, tuple):  # Unix socket or no explicit destination
                return
            host = address[0]
        else:
            return
        if not is_local(host):
            self.blocked.append((self.current, event))
            raise OSError('External network disabled during offline tests')


def main():
    sys.path.insert(0, str(ROOT))
    guard = NetworkGuard()
    sys.addaudithook(guard)

    class Result(unittest.TextTestResult):
        def startTest(self, test):
            guard.current = test.id()
            super().startTest(test)

        def stopTest(self, test):
            super().stopTest(test)
            guard.current = 'between tests'

    warnings.simplefilter('always', ResourceWarning)
    suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'))
    result = unittest.TextTestRunner(resultclass=Result).run(suite)
    gc.collect()
    for test, event in sorted(set(guard.blocked)):
        print(f'Blocked: {test} ({event})', file=sys.stderr)
    print(f'External network operations blocked: {len(guard.blocked)}', file=sys.stderr)
    return int(bool(guard.blocked) or not result.wasSuccessful() or not result.testsRun)


if __name__ == '__main__':
    sys.exit(main())
