#!/usr/bin/env python3
"""Commit gate for kk-cleanup-review.

  review_gate.py hook
      PreToolUse hook: reads the hook JSON on stdin and denies a `git commit` whose
      exact content has not been reviewed and stamped.
  review_gate.py stamp -C DIR --note TEXT [--all | [--include] PATH...]
      Record what the matching commit would contain as reviewed, with a findings note.
  review_gate.py log -C DIR [-n N]
      Show recent stamps and their notes.

A commit is identified by HEAD plus the tree it would create: `git write-tree` of the
index, or of a temporary index for `git commit -a` and `git commit PATH...`. Any change
after a stamp needs a new review. Stamps and the log live in the repository's git
directory, never in the working tree; a commit's tree (`git log --format=%T`) matches
the `tree` of its log entry.

Set KK_CLEANUP_REVIEW=off in Claude Code's environment to disable the gate.
"""
import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from collections import namedtuple
from pathlib import Path

SKILL = 'kk-cleanup-review'
SCRIPT = Path(__file__).resolve()
STATE_DIR = 'kk-cleanup-review'
# mode: 'staged' (index), 'all' (-a), 'only' (PATH..., the default), 'include' (-i PATH...).
Commit = namedtuple('Commit', 'repo mode paths unsupported')

GIT_VALUE_OPTS = {'-C', '-c', '--git-dir', '--work-tree', '--namespace', '--exec-path', '--config-env'}
COMMIT_VALUE_SHORTS = set('mFCct')  # value attached or in the next word
COMMIT_ATTACHED_SHORTS = set('Su')  # optional value, attached only
COMMIT_VALUE_LONGS = {'--message', '--file', '--reuse-message', '--reedit-message', '--template',
                      '--author', '--date', '--fixup', '--squash', '--cleanup', '--trailer'}
# Builtins cannot be shadowed by aliases; anything else may be an alias for commit.
GIT_BUILTINS = set('''add am apply bisect blame branch cat-file checkout cherry-pick clean clone
    config describe diff diff-tree fetch for-each-ref format-patch fsck gc grep hash-object help
    init log ls-files ls-remote ls-tree maintenance merge merge-base mv notes pull push range-diff
    read-tree rebase reflog remote reset restore rev-list rev-parse revert rm shortlog show
    show-ref sparse-checkout stash status submodule switch symbolic-ref tag update-index var
    version worktree write-tree'''.split())
GIT_READ_ONLY = set('''blame cat-file describe diff diff-tree for-each-ref grep help log ls-files
    ls-remote ls-tree merge-base rev-list rev-parse shortlog show show-ref status var version'''.split())
# Commands that may run before a commit in the same command: they cannot change its content.
HARMLESS = {'cd', 'pushd', 'popd', 'echo', 'printf', 'pwd', 'true', 'false', ':', 'test', '[', '[[', 'export',
            'set', 'ls', 'cat', 'head', 'tail', 'grep', 'wc', 'date', 'sleep'}
KEYWORDS = {'if', 'then', 'elif', 'else', 'fi', 'while', 'until', 'do', 'done', '!', '{', '}'}
WRAPPERS = {'env', 'command', 'builtin', 'exec', 'time', 'nice', 'nohup', 'sudo', 'doas',
            'timeout', 'xargs', 'stdbuf', 'caffeinate', 'unbuffer'}
WRAPPER_VALUE_OPTS = {
    'env': {'-u', '--unset', '-C', '--chdir', '-S', '--split-string'},
    'nice': {'-n', '--adjustment'}, 'time': {'-o', '-f'}, 'caffeinate': {'-t', '-w'},
    'sudo': {'-u', '-g', '-h', '-p', '-C', '-D', '-U'}, 'doas': {'-u', '-C'},
    'timeout': {'-s', '--signal', '-k', '--kill-after'},
    'xargs': {'-I', '-n', '-L', '-P', '-d', '-E', '-s', '-a'},
}
SHELLS = {'sh', 'bash', 'zsh', 'dash', 'ksh', 'fish'}
ASSIGNMENT = re.compile(r'[A-Za-z_][A-Za-z0-9_]*=')
# Commits that finish an operation whose content was reviewed on its own branch.
IN_PROGRESS = ('MERGE_HEAD', 'CHERRY_PICK_HEAD', 'REVERT_HEAD', 'rebase-merge', 'rebase-apply')
MAX_DEPTH = 5


# --- git ------------------------------------------------------------------------------

def git(repo, *args, env=None):
    full_env = None if env is None else {**os.environ, **env}
    return subprocess.run(['git', '-C', str(repo), *args], input=b'', capture_output=True,
                          check=True, env=full_env).stdout.decode().strip()


def try_git(repo, *args):
    try:
        return git(repo, *args)
    except (subprocess.CalledProcessError, OSError):
        return None


def commit_tree(repo, mode, paths):
    """Return (base_tree, head, tree) for what the commit would contain, or None if nothing."""
    head = try_git(repo, 'rev-parse', '--verify', '--quiet', 'HEAD')
    base = git(repo, 'rev-parse', 'HEAD^{tree}') if head else git(repo, 'hash-object', '-t', 'tree', '--stdin')
    if mode == 'staged':
        tree = git(repo, 'write-tree')
    else:
        with tempfile.TemporaryDirectory(prefix='kk-review-') as tmp:
            index = Path(tmp) / 'index'
            real = Path(git(repo, 'rev-parse', '--path-format=absolute', '--git-path', 'index'))
            if real.exists():
                shutil.copyfile(real, index)
            env = {'GIT_INDEX_FILE': str(index)}
            if mode == 'all':
                git(repo, 'add', '-u', env=env)
            else:
                git(repo, 'add', '-u', '--', *paths, env=env)
                if mode == 'only':
                    # Everything outside the paths is committed as it is in HEAD.
                    rest = [':/', *(f':(exclude){p}' for p in paths)]
                    if head:
                        git(repo, 'reset', '-q', 'HEAD', '--', *rest, env=env)
                    else:
                        git(repo, 'rm', '--cached', '-r', '-q', '--ignore-unmatch', '--', *rest, env=env)
            tree = git(repo, 'write-tree', env=env)
    return None if tree == base else (base, head, tree)


def fingerprint(head, tree):
    return f'{head or "unborn"}:{tree}'


def state_dir(repo):
    return Path(git(repo, 'rev-parse', '--absolute-git-dir')) / STATE_DIR


# --- shell parsing --------------------------------------------------------------------

class Word(str):
    """A shell word; `dynamic` when the shell would expand it into something else."""
    dynamic = False


class Command:
    """One simple command: its words, heredoc input, and whether it redirects to a file."""

    def __init__(self):
        self.words, self.heredoc, self.writes = [], None, False


class Lexer:
    """Split shell text into simple commands, including those inside $(...) and backticks.

    Subshell boundaries appear as the strings '(' and ')' so `cd` inside one stays there.
    Raises ValueError on unterminated quotes or substitutions.
    """

    def __init__(self, text):
        self.text, self.pos, self.out = text, 0, []

    def run(self, nested=False):
        text = self.text
        command, word, pending, redirect, depth = Command(), None, [], None, 0

        def end_word():
            nonlocal word, redirect
            if word is None:
                return
            if redirect is None:
                command.words.append(word)
            elif redirect.startswith('<<') and redirect != '<<<':
                pending.append((command, str(word), redirect == '<<-'))
            elif '>' in redirect and word != '/dev/null' and not (redirect.endswith('&') and (word.isdigit() or word == '-')):
                command.writes = True
            word = redirect = None

        def end_command():
            nonlocal command
            end_word()
            if command.words or command.writes:
                self.out.append(command)
            command = Command()

        def add(chars, dynamic=False):
            nonlocal word
            joined = Word((word or '') + chars)
            joined.dynamic = dynamic or (word is not None and word.dynamic)
            word = joined

        while self.pos < len(text):
            ch, two = text[self.pos], text[self.pos:self.pos + 2]
            if two == '\\\n':
                self.pos += 2
            elif ch == '\\':
                add(two[1:])
                self.pos += 2
            elif ch == "'":
                end = text.index("'", self.pos + 1)
                add(text[self.pos + 1:end])
                self.pos = end + 1
            elif ch == '"':
                self.pos += 1
                add('')
                self.double_quoted(add)
            elif ch in '$`':
                self.expansion(add)
            elif ch == '#' and word is None:
                end = text.find('\n', self.pos)
                self.pos = len(text) if end < 0 else end
            elif two in ('<(', '>('):
                add('', dynamic=True)
                self.pos += 2
                self.substitution()
            elif ch in '<>' or two == '&>':
                if word is not None and word.isdigit():
                    word = None  # the 2 of 2>&1
                end_word()
                redirect = re.match(r'&>>?|<<<|<<-|<<|<>|>>|>\||[<>]&|[<>]', text[self.pos:self.pos + 3])[0]
                self.pos += len(redirect)
            elif ch in ';&|()\n':
                end_command()
                self.pos += 1
                if ch == '(':
                    depth += 1
                    self.out.append('(')
                elif ch == ')':
                    if nested and depth == 0:
                        return
                    depth -= 1
                    self.out.append(')')
                elif ch == '\n':
                    for owner, delimiter, strip_tabs in pending:
                        owner.heredoc = self.heredoc_body(delimiter, strip_tabs)
                    pending.clear()
            elif ch in ' \t\r':
                end_word()
                self.pos += 1
            else:
                add(ch, dynamic=ch in '*?[{')
                self.pos += 1
        if nested:
            raise ValueError('unterminated substitution')
        end_command()

    def double_quoted(self, add):
        text = self.text
        while self.pos < len(text):
            ch = text[self.pos]
            if ch == '"':
                self.pos += 1
                return
            if ch == '\\' and text[self.pos + 1:self.pos + 2] in tuple('"\\$`\n'):
                add(text[self.pos + 1].replace('\n', ''))
                self.pos += 2
            elif ch in '$`':
                self.expansion(add)
            else:
                add(ch)
                self.pos += 1
        raise ValueError('unterminated double quote')

    def expansion(self, add):
        text = self.text
        add(text[self.pos], dynamic=True)
        if text.startswith('$((', self.pos):
            self.pos = text.index('))', self.pos) + 2
        elif text.startswith('$(', self.pos):
            self.pos += 2
            self.substitution()
        elif text[self.pos] == '`':
            end = text.index('`', self.pos + 1)
            self.out += ['(', *lex(text[self.pos + 1:end]), ')']
            self.pos = end + 1
        else:
            self.pos += 1

    def substitution(self):
        self.out.append('(')
        self.run(nested=True)
        self.out.append(')')

    def heredoc_body(self, delimiter, strip_tabs):
        lines = []
        while self.pos < len(self.text):
            end = self.text.find('\n', self.pos)
            end = len(self.text) if end < 0 else end
            line = self.text[self.pos:end]
            if (line.lstrip('\t') if strip_tabs else line) == delimiter:
                self.pos = end  # leave the newline to end the line normally
                break
            lines.append(line)
            self.pos = end + 1
        return '\n'.join(lines)


def lex(text):
    lexer = Lexer(text)
    lexer.run()
    return lexer.out


def split_words(text):
    return [word for command in lex(text) if isinstance(command, Command) for word in command.words]


def join_dir(cwd, word):
    """Resolve a directory argument; None when only the shell knows where it points."""
    if cwd is None or word == '-' or getattr(word, 'dynamic', False):
        return None
    return os.path.join(cwd, os.path.expanduser(word))


def parse_commit_args(args):
    """Return (mode, paths, unsupported) for the arguments after `git commit`."""
    flags, paths, unsupported, i = set(), [], None, 0
    while i < len(args):
        arg = args[i]
        if arg == '--':
            paths.extend(args[i + 1:])
            break
        if arg.startswith('--'):
            name = arg.split('=', 1)[0]
            if name in ('--all', '--include', '--only'):
                flags.add(name[2])
            elif name in ('--interactive', '--patch'):
                unsupported = f'`git commit {name}` is interactive'
            elif name == '--pathspec-from-file':
                unsupported = '`--pathspec-from-file` hides which paths are committed'
            elif name in COMMIT_VALUE_LONGS and '=' not in arg:
                i += 1
        elif arg.startswith('-') and arg != '-':
            for pos, ch in enumerate(arg[1:], start=1):
                if ch in 'aio':
                    flags.add(ch)
                elif ch == 'p':
                    unsupported = '`git commit -p` is interactive'
                elif ch in COMMIT_VALUE_SHORTS:
                    if pos == len(arg) - 1:
                        i += 1  # value is the next word
                    break
                elif ch in COMMIT_ATTACHED_SHORTS:
                    break
        else:
            paths.append(arg)
        i += 1
    if any(getattr(p, 'dynamic', False) or p.startswith((':', '~')) for p in paths):
        unsupported = 'a path uses shell expansion or pathspec magic'
    if paths:
        mode = 'include' if 'i' in flags else 'only'
    else:
        mode = 'all' if 'a' in flags else 'staged'
    return mode, tuple(map(str, paths)), unsupported


class Scan:
    """Find commits in a shell command, in order, with what ran before each of them."""

    def __init__(self, command, cwd):
        self.commits, self.stamps, self.earlier = [], False, None
        self.run(command, cwd, 0)

    def run(self, text, cwd, depth):
        if depth > MAX_DEPTH:
            raise ValueError('nested too deeply')
        stack = []
        for command in lex(text):
            if command == '(':
                stack.append(cwd)
            elif command == ')':
                cwd = stack.pop() if stack else cwd
            else:
                cwd = self.simple(command, cwd, depth)

    def simple(self, command, cwd, depth):
        """Process one simple command and return the directory after it."""
        words, run_dir, redirected = unwrap(command.words, cwd)
        name = os.path.basename(words[0]) if words else ''
        if any(w.endswith('review_gate.py') and words[k + 1:k + 2] == ['stamp'] for k, w in enumerate(words)):
            self.stamps = True
        harmless = not words or name in HARMLESS
        if name in ('cd', 'pushd', 'popd'):
            target = [w for w in words[1:] if w not in ('--', '-P', '-L')]
            cwd = join_dir(cwd, target[0]) if len(target) == 1 else None
        elif name in SHELLS or name == 'eval':
            script = ' '.join(words[1:]) if name == 'eval' else shell_script(words[1:])
            if script is None and len(words) == 1:
                script = command.heredoc
            if script is not None:
                self.run(script, run_dir, depth + 1)
                harmless = True  # its own commands were judged one by one
        elif name == 'git':
            harmless = self.git(words[1:], run_dir, redirected, depth)
        if command.writes or not harmless:
            self.earlier = self.earlier or ' '.join(words[:2]) or 'a redirect'
        return cwd

    def git(self, args, cwd, redirected, depth):
        """Process a git command; return whether it leaves the index and files alone."""
        repo, inline_config, i = cwd, {}, 0
        while i < len(args) and args[i].startswith('-'):
            opt = args[i].split('=', 1)[0]
            redirected = redirected or opt in ('--git-dir', '--work-tree')
            if args[i] in GIT_VALUE_OPTS and i + 1 < len(args):
                value = args[i + 1]
                if opt == '-C':
                    repo = join_dir(repo, value)
                elif opt == '-c' and '=' in value:
                    key, val = value.split('=', 1)
                    inline_config[key.lower()] = val
                i += 1
            i += 1
        if i >= len(args):
            return True
        sub, rest = args[i], args[i + 1:]
        if sub == 'commit':
            mode, paths, unsupported = parse_commit_args(rest)
            if self.earlier:
                unsupported = f'`{self.earlier}` runs first in the same command and may change what is committed'
            elif redirected:
                unsupported = 'the git directory, work tree or index is overridden'
            self.commits.append(Commit(repo, mode, paths, unsupported))
            return False
        if sub in GIT_READ_ONLY:
            return True
        if sub in GIT_BUILTINS:
            return False
        alias = inline_config.get(f'alias.{sub.lower()}') or try_git(repo or '.', 'config', '--get', f'alias.{sub}')
        if not alias:
            return False
        if alias.startswith('!'):
            self.run(' '.join([alias[1:], *map(shlex.quote, rest)]), repo, depth + 1)
            return True  # its own commands were judged one by one
        if depth >= MAX_DEPTH:
            raise ValueError('alias loop')
        return self.git([*split_words(alias), *rest], repo, redirected, depth + 1)


def unwrap(words, cwd):
    """Strip keywords, assignments and wrappers; return (words, cwd, git env overridden)."""
    redirected = False
    while words:
        if ASSIGNMENT.match(words[0]):
            redirected = redirected or words[0].startswith(('GIT_DIR=', 'GIT_WORK_TREE=', 'GIT_INDEX_FILE='))
            words = words[1:]
            continue
        name = os.path.basename(words[0])
        if name in KEYWORDS:
            words = words[1:]
            continue
        if name not in WRAPPERS:
            break
        words, value_opts = words[1:], WRAPPER_VALUE_OPTS.get(name, set())
        while words and words[0].startswith('-'):
            opt, words = words[0], words[1:]
            if opt == '--':
                break
            key = opt.split('=', 1)[0]
            if key in value_opts and '=' not in opt and words:
                value, words = words[0], words[1:]
                if name == 'env' and key in ('-C', '--chdir'):
                    cwd = join_dir(cwd, value)
                elif name == 'env' and key in ('-S', '--split-string'):
                    words = split_words(value) + words
        if name == 'timeout' and words:
            words = words[1:]  # duration
    return words, cwd, redirected


def shell_script(args):
    """The command string of `bash -c '...'` (also -lc, -ec), or None."""
    for i, arg in enumerate(args):
        if not arg.startswith('-'):
            return None
        if not arg.startswith('--') and 'c' in arg[1:]:
            return args[i + 1] if i + 1 < len(args) else None
    return None


# --- gate -----------------------------------------------------------------------------

def stamp_args(commit):
    if commit.mode == 'all':
        return ' --all'
    if commit.mode in ('only', 'include'):
        flag = ' --include' if commit.mode == 'include' else ''
        return flag + ' -- ' + ' '.join(map(shlex.quote, commit.paths))
    return ''


def check(commit, stamped_in_command):
    """Return a deny reason, or None when the commit may proceed."""
    if commit.repo is None:
        return (f'Commit blocked by {SKILL}: the repository directory uses shell expansion, so the gate '
                'cannot tell what it would commit. Use a literal path.')
    try:
        sdir = state_dir(commit.repo)
    except (subprocess.CalledProcessError, OSError):
        sdir = None
    if sdir and any((sdir.parent / name).exists() for name in IN_PROGRESS):
        return None
    if stamped_in_command:
        return (f'Commit blocked by {SKILL}: this hook checks a command before any part of it runs, '
                'so a stamp in the same command cannot count. Run the stamp as its own Bash command, '
                'then retry the commit as a separate command.')
    if commit.unsupported:
        return (f'Commit blocked by {SKILL}: {commit.unsupported}, so the gate cannot tell what it would '
                'commit. Stage the changes in one Bash command, then run a plain `git commit` in another.')
    if sdir is None:
        return None  # Not a repository: nothing for this gate to judge.
    try:
        result = commit_tree(commit.repo, commit.mode, commit.paths)
    except subprocess.CalledProcessError as exc:
        return (f'Commit blocked by {SKILL}: git could not work out what this would commit '
                f'({exc.stderr.decode().strip()}). Stage the changes and commit without paths.')
    if result is None:
        return None
    base, head, tree = result
    stamp = sdir / 'stamp'
    if stamp.is_file() and stamp.read_text().strip() == fingerprint(head, tree):
        return None
    repo = shlex.quote(str(commit.repo))
    size = git(commit.repo, 'diff', '--shortstat', base, tree) or 'binary or mode changes only'
    return (
        f'Commit blocked by {SKILL}: this commit has not been reviewed ({size}). It would commit '
        f'exactly `git -C {repo} diff {base[:12]} {tree[:12]}` (use --stat first; this covers -a and '
        f'path commits). Review it with the {SKILL} skill in commit mode and fix blocking findings. '
        f'Then, as its own Bash command, run `python3 {SCRIPT} stamp -C {repo} --note "<findings>"'
        f'{stamp_args(commit)}` and retry the same commit as a separate command. Any change after '
        'the stamp needs a new review.'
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
    if 'git' not in command:
        return 0  # Every commit path, wrappers and aliases included, names git.
    try:
        scan = Scan(command, cwd)
        commits, stamped = scan.commits, scan.stamps
    except ValueError as exc:
        # Unreadable shell: refuse anything that looks like a commit rather than let it through.
        looks_like_commit = re.search(r'\bgit\b[^\n]*\bcommit\b', command)
        commits = [Commit(cwd, 'staged', (), f'the command could not be parsed ({exc})')] if looks_like_commit else []
        stamped = False
    for commit in commits:
        reason = check(commit, stamped)
        if reason:
            json.dump({'hookSpecificOutput': {
                'hookEventName': 'PreToolUse',
                'permissionDecision': 'deny',
                'permissionDecisionReason': reason,
            }}, sys.stdout)
            return 0
    return 0


def stamp(repo, mode, paths, note):
    note = note.strip()
    if not note:
        print('A findings note is required: what was reviewed, what was fixed, what was left.', file=sys.stderr)
        return 2
    result = commit_tree(repo, mode, paths)
    if result is None:
        print('Nothing to commit; no stamp written.')
        return 0
    base, head, tree = result
    sdir = state_dir(repo)
    sdir.mkdir(exist_ok=True)
    files = git(repo, 'diff', '--name-status', '--no-renames', base, tree).splitlines()
    entry = {'time': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'head': head, 'tree': tree,
             'mode': mode, 'paths': list(paths), 'files': files, 'note': note}
    with open(sdir / 'log.jsonl', 'a') as log:
        log.write(json.dumps(entry) + '\n')
    (sdir / 'stamp').write_text(fingerprint(head, tree) + '\n')
    print(f'Reviewed tree {tree[:12]} ({len(files)} files) recorded.')
    return 0


def show_log(repo, count):
    path = state_dir(repo) / 'log.jsonl'
    lines = path.read_text().splitlines()[-count:] if path.is_file() else []
    for line in lines:
        entry = json.loads(line)
        print(f"{entry['time']}  tree {entry['tree'][:12]}  {len(entry['files'])} files  {entry['mode']}")
        print('  ' + entry['note'].replace('\n', '\n  '))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='cmd', required=True)
    sub.add_parser('hook')
    s = sub.add_parser('stamp')
    s.add_argument('-C', dest='repo', default='.', help='repository directory (the commit\'s cwd)')
    s.add_argument('--note', required=True, help='findings: what was reviewed, fixed and left')
    s.add_argument('--all', action='store_true', help='for `git commit -a`')
    s.add_argument('--include', action='store_true', help='for `git commit -i PATH...`')
    s.add_argument('paths', nargs='*', help='for `git commit PATH...`')
    lg = sub.add_parser('log')
    lg.add_argument('-C', dest='repo', default='.')
    lg.add_argument('-n', type=int, default=10)
    args = parser.parse_args(argv)
    if args.cmd == 'hook':
        return hook(sys.stdin)
    try:
        if args.cmd == 'log':
            return show_log(Path(args.repo), args.n)
        mode = ('include' if args.include else 'only') if args.paths else ('all' if args.all else 'staged')
        return stamp(Path(args.repo), mode, tuple(args.paths), args.note)
    except subprocess.CalledProcessError as exc:
        print(exc.stderr.decode().strip() or 'git failed', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
