"""Regression tests for kk-cleanup-review/scripts/review_gate.py against real temporary repositories."""
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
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


class ParseTests(unittest.TestCase):
    def found(self, command, cwd='/nonexistent-repo'):
        return [(c.repo, c.mode, c.paths) for c in gate.Scan(command, cwd).commits]

    def test_commit_arguments(self):
        parse = gate.parse_commit_args
        self.assertEqual(parse(['-m', 'x']), ('staged', (), None))
        self.assertEqual(parse(['-am', 'x']), ('all', (), None))
        self.assertEqual(parse(['-ma']), ('staged', (), None))
        self.assertEqual(parse(['--message', 'msg', 'a.gd', 'b.gd']), ('only', ('a.gd', 'b.gd'), None))
        self.assertEqual(parse(['-m', 'x', '-i', 'a.gd']), ('include', ('a.gd',), None))
        self.assertEqual(parse(['-F', 'msg', '--', '-a']), ('only', ('-a',), None))
        self.assertEqual(parse(['--author=Me <m@x>', '-S', '-m', 'x']), ('staged', (), None))
        self.assertIsNotNone(parse(['-p'])[2])
        self.assertIsNotNone(parse(['--pathspec-from-file=list'])[2])

    def test_plain_heredoc_and_directory_changes(self):
        self.assertEqual(self.found('git commit -m "x"', '/r'), [('/r', 'staged', ())])
        self.assertEqual(self.found(HEREDOC_COMMIT, '/r'), [('/r', 'staged', ())])
        self.assertEqual(self.found('git -C sub commit -m x', '/r'), [('/r/sub', 'staged', ())])
        self.assertEqual(self.found('cd sub && git commit -am x', '/r'), [('/r/sub', 'all', ())])
        self.assertEqual(self.found('git commit -m x some/file.gd', '/r'), [('/r', 'only', ('some/file.gd',))])

    def test_wrapped_commands(self):
        for command in ('env git commit -m x', 'env -u HOME FOO=1 git commit -m x', 'command git commit -m x',
                        'time git commit -m x', 'nice -n 5 git commit -m x', 'timeout 30 git commit -m x',
                        'nohup git commit -m x', 'bash -c "git commit -m x"', "sh -lc 'cd . && git commit -m x'",
                        'eval git commit -m x', 'echo x | xargs git commit -m', '/usr/bin/git commit -m x',
                        'x=$(git commit -m y)'):
            self.assertEqual(len(self.found(command, '/r')), 1, command)
        self.assertEqual(self.found('env -C sub git commit -m x', '/r'), [('/r/sub', 'staged', ())])

    def test_non_commit_commands(self):
        for command in ('git log --grep commit', 'echo "git commit"', 'git status', 'npm test',
                        'bash script.sh', 'grep -r "git commit" .', 'git status # then git commit',
                        "cat > notes.md <<'EOF'\ngit commit -m x\nEOF"):
            self.assertEqual(self.found(command), [], command)

    def test_stamp_detection(self):
        self.assertTrue(gate.Scan('python3 /x/review_gate.py stamp -C . --note n && git commit -m x', '/r').stamps)
        self.assertFalse(gate.Scan('git commit -m x', '/r').stamps)


class GateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='kk-review-gate-')
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name).resolve()
        self.git('init', '-q')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'commit.gpgsign', 'false')
        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop('KK_CLEANUP_REVIEW', None)

    def git(self, *args, cwd=None):
        return subprocess.run(['git', '-C', str(cwd or self.repo), *args], check=True,
                              capture_output=True, text=True).stdout.strip()

    def write(self, name, text):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def base_commit(self):
        self.write('a.txt', 'a\n')
        self.write('b.txt', 'b\n')
        self.git('add', '.')
        self.git('commit', '-qm', 'base')

    def run_hook(self, command, cwd=None):
        event = {'tool_name': 'Bash', 'tool_input': {'command': command}, 'cwd': str(cwd or self.repo)}
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(gate.hook(io.StringIO(json.dumps(event))), 0)
        return json.loads(out.getvalue())['hookSpecificOutput'] if out.getvalue() else None

    def denied(self, command, cwd=None):
        result = self.run_hook(command, cwd)
        return result['permissionDecisionReason'] if result else None

    def stamp(self, *args, cwd=None, note='Reviewed: no findings.'):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return gate.main(['stamp', '-C', str(cwd or self.repo), '--note', note, *args])

    def test_unreviewed_commit_is_denied_with_exact_diff_and_stamp_command(self):
        self.write('a.txt', 'one\n')
        self.git('add', 'a.txt')
        reason = self.denied('git commit -m first')
        self.assertIn('kk-cleanup-review', reason)
        self.assertIn(f'{gate.SCRIPT} stamp -C', reason)
        self.assertIn('--note', reason)
        self.assertIn('1 file changed', reason)
        self.assertIn('as its own Bash command', reason)

    def test_stamp_requires_a_note_and_allows_exact_tree_only(self):
        self.write('a.txt', 'one\n')
        self.git('add', 'a.txt')
        self.assertEqual(self.stamp(note='  '), 2)
        self.assertIsNotNone(self.denied('git commit -m first'))
        self.assertEqual(self.stamp(), 0)
        self.assertIsNone(self.run_hook('git commit -m first'))
        self.write('a.txt', 'two\n')
        self.git('add', 'a.txt')
        self.assertIsNotNone(self.denied('git commit -m first'))

    def test_path_commit_reviews_files_as_on_disk(self):
        self.base_commit()
        self.write('a.txt', 'reviewed\n')
        self.git('add', 'a.txt')
        self.stamp()
        self.write('b.txt', 'unreviewed edit\n')
        # Staged review must not cover a path commit of another, unreviewed file.
        reason = self.denied('git commit -m x b.txt')
        self.assertIn('stamp -C', reason)
        self.assertIn('-- b.txt', reason)
        self.stamp('--', 'b.txt')
        self.assertIsNone(self.run_hook('git commit -m x b.txt'))
        # An unstaged edit to a committed path invalidates the stamp.
        self.write('b.txt', 'edited again\n')
        self.assertIsNotNone(self.denied('git commit -m x b.txt'))

    def test_path_commit_matching_reviewed_staged_tree_is_allowed(self):
        self.base_commit()
        self.write('a.txt', 'reviewed\n')
        self.git('add', 'a.txt')
        self.stamp()
        self.assertIsNone(self.run_hook('git commit -m x a.txt'))

    def test_include_and_all_modes(self):
        self.base_commit()
        self.write('a.txt', 'staged\n')
        self.git('add', 'a.txt')
        self.write('b.txt', 'disk\n')
        self.assertIsNotNone(self.denied('git commit -i -m x b.txt'))
        self.stamp('--include', 'b.txt')
        self.assertIsNone(self.run_hook('git commit -i -m x b.txt'))
        self.assertIsNone(self.run_hook('git commit -am x'))  # same tree as -i b.txt here
        self.write('a.txt', 'changed after review\n')
        self.assertIsNotNone(self.denied('git commit -am x'))
        self.stamp('--all')
        self.assertIsNone(self.run_hook('git commit -am x'))

    def test_path_commit_from_subdirectory_and_unborn_branch(self):
        self.write('sub/f.txt', 'f\n')
        self.write('other.txt', 'o\n')
        self.git('add', '.')
        sub = self.repo / 'sub'
        self.assertIsNotNone(self.denied('git commit -m x f.txt', cwd=sub))
        self.stamp('--', 'f.txt', cwd=sub)
        self.assertIsNone(self.run_hook('git commit -m x f.txt', cwd=sub))
        self.assertIsNotNone(self.denied('git commit -m x'))  # the full index differs

    def test_aliases_and_wrappers_are_gated(self):
        self.write('a.txt', 'one\n')
        self.git('add', 'a.txt')
        self.git('config', 'alias.ci', 'commit -v')
        self.git('config', 'alias.save', '!git add -A && git commit')
        for command in ('git ci -m x', 'git save -m x', 'git -c alias.zz=commit zz -m x',
                        'env git commit -m x', 'bash -c "git commit -m x"'):
            self.assertIsNotNone(self.denied(command), command)

    def test_stamp_in_same_command_gets_specific_message(self):
        self.write('a.txt', 'one\n')
        self.git('add', 'a.txt')
        command = f'python3 {gate.SCRIPT} stamp -C . --note "ok" && git commit -m x'
        self.assertIn('own Bash command', self.denied(command))
        self.stamp()
        self.assertIn('own Bash command', self.denied(command))  # predictable: never in one command

    def test_anything_that_may_change_the_commit_first_is_denied(self):
        self.base_commit()
        self.write('a.txt', 'reviewed\n')
        self.git('add', 'a.txt')
        self.stamp()
        for command in ('git add -A && git commit -m x', 'echo y > b.txt; git commit -am x',
                        'sed -i s/a/b/ a.txt && git commit -am x', 'git commit -m x && git commit -am y',
                        'bash -c "git add -A" && git commit -m x', 'GIT_INDEX_FILE=i git commit -m x',
                        'git --git-dir=other commit -m x', 'git -C $S commit -m x', 'cd "$S" && git commit -m x',
                        'git commit -m x $F', "git commit -m x ':/a.txt'", 'git commit -m x {a,b}.txt',
                        'git commit -m x missing.txt', 'git commit -m "unterminated'):
            self.assertIsNotNone(self.denied(command), command)

    def test_stamped_commit_is_allowed_in_everyday_forms(self):
        self.base_commit()
        self.write('a.txt', 'reviewed\n')
        self.git('add', 'a.txt')
        forms = ('git commit -m x 2>&1 | tail -3', 'git commit -m x > /dev/null && git push',
                 "git commit -q -F - <<'EOF'\nFix; don't \"break\" (it)\nEOF\ngit log -1",
                 "git commit -m \"$(cat <<'EOF'\nSay \"hi\"; don't (stop\nEOF\n)\"", 'git commit \\\n  -m x',
                 f'cd {self.repo}\n\ngit status # don\'t stop\ngit commit -m "Fix #12"',
                 'if true; then git commit -m x; fi', '{ git commit -m x; }', '! git commit -m x',
                 '(cd /tmp && ls) && git commit -m x', "bash <<'EOF'\ngit commit -m x\nEOF")
        for command in forms:
            self.assertIn('has not been reviewed', self.denied(command) or '', command)
        self.stamp()
        for command in forms:
            self.assertIsNone(self.denied(command), command)

    def test_log_records_note_and_matches_committed_tree(self):
        self.base_commit()
        self.write('a.txt', 'two\n')
        self.git('add', 'a.txt')
        self.stamp(note='Fixed: removed debug print. Advisory: none.')
        self.git('commit', '-qm', 'second')
        entry = json.loads((self.repo / '.git/kk-cleanup-review/log.jsonl').read_text().splitlines()[-1])
        self.assertEqual(entry['tree'], self.git('log', '-1', '--format=%T'))
        self.assertEqual(entry['files'], ['M\ta.txt'])
        self.assertIn('debug print', entry['note'])
        out = io.StringIO()
        with redirect_stdout(out):
            gate.main(['log', '-C', str(self.repo)])
        self.assertIn('debug print', out.getvalue())

    def test_state_is_kept_out_of_the_working_tree(self):
        self.write('a.txt', 'one\n')
        self.git('add', 'a.txt')
        self.stamp()
        self.assertEqual(self.git('status', '--porcelain'), 'A  a.txt')

    def test_unsupported_merge_non_repository_and_switch(self):
        self.write('a.txt', 'one\n')
        self.git('add', 'a.txt')
        self.assertIn('pathspec-from-file', self.denied('git commit --pathspec-from-file=list -m x'))
        os.environ['KK_CLEANUP_REVIEW'] = 'off'
        self.assertIsNone(self.run_hook('git commit -m first'))
        del os.environ['KK_CLEANUP_REVIEW']
        (self.repo / '.git/MERGE_HEAD').write_text('0' * 40 + '\n')
        self.assertIsNone(self.run_hook('git commit --no-edit'))
        with tempfile.TemporaryDirectory() as outside:
            self.assertIsNone(self.run_hook('git commit -m x', cwd=outside))


if __name__ == '__main__':
    unittest.main()
