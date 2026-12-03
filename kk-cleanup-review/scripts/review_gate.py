#!/usr/bin/env python3
"""Commit gate for kk-cleanup-review.

  review_gate.py hook                  PreToolUse hook: reads the hook JSON on stdin and
                                       denies a `git commit` whose changes were not reviewed.
  review_gate.py stamp [--all] [-C D]  Record the current change set as reviewed.

A change set is identified by the SHA-256 of `git diff --cached` (or `git diff HEAD`
for `git commit -a`), so any edit after review needs a new review. The stamp lives in
the repository's git directory, never in the working tree.

Set KK_CLEANUP_REVIEW=off in Claude Code's environment to disable the gate.
"""
import argparse
import hashlib
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

SKILL = 'kk-cleanup-review'
STAMP_NAME = 'kk-cleanup-review-stamp'
# Global git options that take a separate value (`git -C dir commit`).
GIT_VALUE_OPTS = {'-C', '-c', '--git-dir', '--work-tree', '--namespace', '--exec-path', '--config-env'}
# `git commit` short options whose value follows; flags after one are part of the value.
COMMIT_VALUE_SHORTS = set('mFCctSu')
SEPARATORS = {';', '&&', '||', '|', '&', '\n', '(', ')'}
# Commits that finish an operation whose content was reviewed on its own branch.
IN_PROGRESS = ('MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'rebase-merge', 'rebase-apply')


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], input=b'', capture_output=True, check=True).stdout


def git_dir(repo):
    return Path(git(repo, 'rev-parse', '--absolute-git-dir').decode().strip())


def fingerprint(repo, include_worktree):
    """SHA-256 of what the commit would contain, or None when there is nothing to commit."""
    base = ['diff', 'HEAD'] if include_worktree else ['diff', '--cached']
    try:
        git(repo, 'rev-parse', '--verify', '--quiet', 'HEAD')
    except subprocess.CalledProcessError:
        # Unborn branch: compare against the empty tree.
        empty = git(repo, 'hash-object', '-t', 'tree', '--stdin').decode().strip()
        base = ['diff', '--cached', empty]
    diff = git(repo, *base, '--binary', '--no-color', '--no-ext-diff', '--full-index')
    return hashlib.sha256(diff).hexdigest() if diff else None


def tokenize(command):
    lexer = shlex.shlex(command, posix=True, punctuation_chars=';&|()\n')
    lexer.whitespace = ' \t\r'
    lexer.whitespace_split = True
    return list(lexer)


def find_commits(command, cwd):
    """Yield (repo_dir, include_worktree) for each `git commit` in a shell command."""
    tokens = tokenize(command)
    segment = []
    for token in tokens + [';']:
        if token not in SEPARATORS:
            segment.append(token)
            continue
        while segment and '=' in segment[0] and not segment[0].startswith('-'):
            segment.pop(0)  # FOO=bar git commit
        if len(segment) == 2 and segment[0] == 'cd':
            cwd = os.path.join(cwd, os.path.expanduser(segment[1]))
        elif segment and os.path.basename(segment[0]) == 'git':
            repo, i = cwd, 1
            while i < len(segment) and segment[i].startswith('-'):
                opt = segment[i]
                if opt in GIT_VALUE_OPTS and i + 1 < len(segment):
                    if opt == '-C':
                        repo = os.path.join(repo, os.path.expanduser(segment[i + 1]))
                    i += 1
                i += 1
            if i < len(segment) and segment[i] == 'commit':
                yield repo, commits_all(segment[i + 1:])
        segment = []


def commits_all(args):
    for arg in args:
        if arg == '--':
            return False
        if arg == '--all':
            return True
        if arg.startswith('-') and not arg.startswith('--'):
            for ch in arg[1:]:
                if ch == 'a':
                    return True
                if ch in COMMIT_VALUE_SHORTS:
                    break
    return False


def unreviewed(repo, include_worktree):
    """Return a deny reason, or None when the commit may proceed."""
    try:
        gdir = git_dir(repo)
    except (subprocess.CalledProcessError, OSError):
        return None  # Not a repository: nothing for this gate to judge.
    if any((gdir / name).exists() for name in IN_PROGRESS):
        return None
    current = fingerprint(repo, include_worktree)
    if current is None:
        return None
    stamp = gdir / STAMP_NAME
    if stamp.is_file() and stamp.read_text().strip() == current:
        return None
    flag = ' --all' if include_worktree else ''
    return (
        f'Commit blocked: these changes have not passed {SKILL}. Use the {SKILL} skill in commit '
        f'mode on `git diff {"HEAD" if include_worktree else "--cached"}` in {repo}, fix blocking '
        f'findings, then run `python3 {Path(__file__).resolve()} stamp{flag} -C {shlex.quote(str(repo))}` '
        'and retry the same commit. Any change after the stamp needs a new review.'
    )


def hook(stdin):
    if os.environ.get('KK_CLEANUP_REVIEW', '').lower() in ('off', '0', 'false'):
        return 0
    try:
        event = json.load(stdin)
        command = event['tool_input']['command']
        cwd = event.get('cwd') or os.getcwd()
    except (ValueError, KeyError, TypeError):
        return 0
    try:
        commits = list(find_commits(command, cwd))
    except ValueError:
        # Unbalanced quoting: gate in the session directory rather than let it through.
        commits = [(cwd, False)] if 'git' in command and 'commit' in command else []
    for repo, include_worktree in commits:
        try:
            reason = unreviewed(repo, include_worktree)
        except (subprocess.CalledProcessError, OSError):
            reason = None
        if reason:
            json.dump({'hookSpecificOutput': {
                'hookEventName': 'PreToolUse',
                'permissionDecision': 'deny',
                'permissionDecisionReason': reason,
            }}, sys.stdout)
            return 0
    return 0


def stamp(repo, include_worktree):
    current = fingerprint(repo, include_worktree)
    if current is None:
        print('Nothing to commit; no stamp written.')
        return 0
    (git_dir(repo) / STAMP_NAME).write_text(current + '\n')
    print(f'Reviewed change set {current[:12]} recorded.')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='cmd', required=True)
    sub.add_parser('hook')
    s = sub.add_parser('stamp')
    s.add_argument('--all', action='store_true', help='review covers `git commit -a` (tracked working-tree changes)')
    s.add_argument('-C', dest='repo', default='.', help='repository directory')
    args = parser.parse_args(argv)
    if args.cmd == 'hook':
        return hook(sys.stdin)
    try:
        return stamp(Path(args.repo), args.all)
    except subprocess.CalledProcessError as exc:
        print(exc.stderr.decode().strip() or 'git failed', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
