"""A synchronous injected guard for tests of unrelated policy/menu behavior."""
class ReadyInputGuard:
    def __init__(self):
        self.state = 'released'

    def step(self, mode):
        self.state = {'block': 'blocked', 'home': 'home'}.get(mode, 'released')
        return self.snapshot()

    def snapshot(self):
        return {'state': self.state, 'ready': True, 'grabbed': 0, 'error': ''}
