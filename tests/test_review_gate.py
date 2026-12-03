"""Regression tests for kk-cleanup-review/scripts/review_gate.py against real temporary repositories."""
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / 'kk-cleanup-review/scripts/review_gate.py'
spec = importlib.util.spec_from_file_location('review_gate', SCRIPT)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)

HEREDOC_COMMIT = '''git add a.txt && git commit -m "$(cat <<'EOF'
Fix it; don't && break
EOF
)"'''


class FindCommitsTests(unittest.TestCase):
    def found(self, command):
        return list(gate.find_commits(command, '/repo'))

    def test_detects_plain_and_heredoc_commits(self):
        self.assertEqual(self.found('git commit -m "x"'), [('/repo', False)])
        self.assertEqual(self.found(HEREDOC_COMMIT), [('/repo', False)])

    def test_follows_directory_changes(self):
        self.assertEqual(self.found('git -C sub commit -m x'), [('/repo/sub', False)])
        self.assertEqual(self.found('cd sub && git commit -m x'), [('/repo/sub', False)])

    def test_detects_all_flag_only_outside_option_values(self):
        self.assertEqual(self.found('git commit -am x'), [('/repo', True)])
        self.assertEqual(self.found('git commit --all -m x'), [('/repo', True)])
        self.assertEqual(self.found('FOO=1 git -c a=b commit -ma'), [('/repo', False)])
        self.assertEqual(self.found('git commit -F msg -- -a'), [('/repo', False)])

    def test_ignores_non_commit_commands(self):
        for command in ('git log --grep commit', 'echo "git commit"', 'git status', 'npm test'):
            self.assertEqual(self.found(command), [], command)


class GateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='kk-review-gate-')
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.git('init', '-q')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'commit.gpgsign', 'false')
        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop('KK_CLEANUP_REVIEW', None)

    def git(self, *args):
        subprocess.run(['git', '-C', str(self.repo), *args], check=True, capture_output=True)

    def write(self, name, text):
        (self.repo / name).write_text(text)

    def run_hook(self, command, cwd=None):
        event = {'tool_name': 'Bash', 'tool_input': {'command': command}, 'cwd': str(cwd or self.repo)}
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(gate.hook(io.StringIO(json.dumps(event))), 0)
        return json.loads(out.getvalue())['hookSpecificOutput'] if out.getvalue() else None

    def stamp(self, *flags):
        with redirect_stdout(io.StringIO()):
            gate.main(['stamp', '-C', str(self.repo), *flags])

    def test_unreviewed_commit_is_denied_with_stamp_command(self):
        self.write('a.txt', 'one\n')
        self.git('add', 'a.txt')
        result = self.run_hook('git commit -m first')
        self.assertEqual(result['permissionDecision'], 'deny')
        self.assertIn('kk-cleanup-review', result['permissionDecisionReason'])
        self.assertIn(f'{SCRIPT} stamp', result['permissionDecisionReason'])

    def test_stamp_allows_exact_change_set_only(self):
        self.write('a.txt', 'one\n')
        self.git('add', 'a.txt')
        self.stamp()
        self.assertIsNone(self.run_hook('git commit -m first'))
        self.write('a.txt', 'two\n')
        self.git('add', 'a.txt')
        self.assertEqual(self.run_hook('git commit -m first')['permissionDecision'], 'deny')

    def test_commit_all_needs_working_tree_review(self):
        self.write('a.txt', 'one\n')
        self.git('add', 'a.txt')
        self.git('commit', '-qm', 'base')
        self.write('a.txt', 'two\n')
        self.assertIsNone(self.run_hook('git commit -m nothing-staged'))
        self.assertEqual(self.run_hook('git commit -am x')['permissionDecision'], 'deny')
        self.stamp('--all')
        self.assertIsNone(self.run_hook('git commit -am x'))

    def test_stamp_is_kept_out_of_the_working_tree(self):
        self.write('a.txt', 'one\n')
        self.git('add', 'a.txt')
        self.stamp()
        status = subprocess.run(['git', '-C', str(self.repo), 'status', '--porcelain'],
                                capture_output=True, text=True, check=True).stdout
        self.assertEqual(status.strip(), 'A  a.txt')

    def test_merge_in_progress_and_non_repository_are_allowed(self):
        self.write('a.txt', 'one\n')
        self.git('add', 'a.txt')
        (self.repo / '.git/MERGE_HEAD').write_text('0' * 40 + '\n')
        self.assertIsNone(self.run_hook('git commit --no-edit'))
        with tempfile.TemporaryDirectory() as outside:
            self.assertIsNone(self.run_hook('git commit -m x', cwd=outside))

    def test_environment_switch_disables_gate(self):
        self.write('a.txt', 'one\n')
        self.git('add', 'a.txt')
        os.environ['KK_CLEANUP_REVIEW'] = 'off'
        self.assertIsNone(self.run_hook('git commit -m first'))


if __name__ == '__main__':
    unittest.main()
