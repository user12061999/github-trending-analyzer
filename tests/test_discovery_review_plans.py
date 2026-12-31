"""The review queue and report panel share the same saved trial baseline."""
import json

from src import discovery_releases as releases, discovery_workspace as workspace
from tests.storage import IsolatedStorageTestCase
from tests.test_discovery_review import ReviewFixture


class ReviewPlanTests(ReviewFixture, IsolatedStorageTestCase):
    def save_attempt(self, note, **trial):
        saved = workspace.library('save', dict(project_id=self.project, id=note, title='Tool evaluation',
            body='Evidence', trials={'S1': trial}))
        return saved['item']['sources'][0]

    def status(self, note):
        return releases.status(dict(project_id=self.project, id=note, sid='S1'))

    def test_only_current_plan_is_resumable_without_replacing_the_result(self):
        note = self.report()
        self.watch()
        first = self.status(note)
        self.save_attempt(note, version='v1.1', outcome='untried', tested_at='')
        pending = self.listing()
        plan = self.save_attempt(note, version='v2', outcome='untried', notes='Private setup steps',
                                 environment=dict(runtime='Unity 6', platform='WebGL', device='Desktop'))
        before = self.snapshot()
        result = self.listing(offset=25, snapshot=pending['snapshot'])
        self.assertEqual(result['offset'], 0)
        item, = result['items']
        status = self.status(note)
        self.assertEqual(status['trial'], first['trial'])
        self.assertEqual(status['trial']['attempt_id'], item['trial']['attempt_id'])
        self.assertEqual(status['comparison'], item['comparison'])
        self.assertEqual(status['comparison']['code'], 'different_version')
        self.assertEqual(status['plan'], dict(version='v2', attempt_id=plan['attempt_id']))
        self.assertEqual(item['plan'], status['plan'])
        self.assertNotIn('Private setup steps', json.dumps([item, status]))
        self.assertEqual(self.snapshot(), before)
        self.save_attempt(note, version='v2', outcome='success', tested_at='2026-12-21')
        completed = self.status(note)
        self.assertNotIn('plan', completed)
        self.assertEqual(completed['comparison']['code'], 'same_version')
        self.assertEqual(self.listing()['items'], [])

    def test_plan_alone_never_counts_as_a_tested_release(self):
        note = self.report(trials={'S1': dict(version='v2', outcome='untried')})
        self.watch()
        status = self.status(note)
        self.assertEqual(status['trial']['attempt_id'], 0)
        self.assertEqual(status['plan']['version'], 'v2')
        self.assertEqual(status['comparison']['code'], 'no_result')
        self.assertEqual(self.listing()['items'], [])

    def test_clearing_the_latest_plan_does_not_revive_an_older_plan(self):
        note = self.report()
        self.watch()
        self.save_attempt(note, version='v2', outcome='untried', notes='Prepare a test')
        self.save_attempt(note, version='', outcome='untried', notes='', tested_at='', environment={}, verified=False)
        current, = self.listing()['items']
        self.assertNotIn('plan', current)
        self.assertNotIn('plan', self.status(note))
        self.assertEqual(current['trial']['version'], 'v1')
