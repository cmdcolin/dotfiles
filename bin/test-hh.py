#!/usr/bin/env python3
"""Tests for hh. Run: bin/test-hh.py"""
import argparse
import importlib.machinery
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HH = Path(__file__).resolve().parent / '.local/bin/hh'
sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader('hh', str(HH))
hh = importlib.util.module_from_spec(importlib.util.spec_from_loader('hh', loader))
loader.exec_module(hh)


def proc(ticks, reaped=0, parent='1', started=0):
    return hh.Proc(ticks, 0, '/', 'x', reaped, parent, started)


class CpuTicks(unittest.TestCase):
    """Keys are (pid, start time), and `since` is 100 throughout."""

    def used(self, old, new, owed=()):
        return hh.cpu_ticks(old, new, 100, owed)

    def test_running(self):
        a = '10', '0'
        self.assertEqual(self.used({a: proc(50)}, {a: proc(80)}), ({a: 30}, []))

    def test_new_process_counts_in_full_but_one_missed_earlier_does_not(self):
        a, b = ('10', '150'), ('11', '50')
        used, _ = self.used({}, {a: proc(7, started=150), b: proc(900, 400, started=50)})
        self.assertEqual(used, {a: 7, b: 0})

    def test_reused_pid_is_another_process(self):
        old, new = ('10', '0'), ('10', '150')
        used, _ = self.used({old: proc(500)}, {new: proc(3, started=150)})
        self.assertEqual(used, {new: 3})

    def test_reaped_child_is_not_counted_twice(self):
        shell, job = ('10', '0'), ('11', '0')
        old = {shell: proc(5), job: proc(1000, parent='10')}
        self.assertEqual(self.used(old, {shell: proc(5, reaped=1020)}), ({shell: 20}, []))

    def test_parent_and_child_die_together(self):
        top, mid, job = ('10', '0'), ('11', '0'), ('12', '0')
        old = {top: proc(0), mid: proc(10, parent='10'), job: proc(1000, parent='11')}
        self.assertEqual(self.used(old, {top: proc(0, reaped=1030)}), ({top: 20}, []))

    def test_orphan_reaped_by_init(self):
        init, job = ('1', '0'), ('12', '0')
        old = {init: proc(0, parent='0'), job: proc(1000, parent='11')}
        self.assertEqual(self.used(old, {init: proc(0, reaped=1005, parent='0')}), ({init: 5}, []))

    def test_late_reaping_is_taken_off_next_time_only(self):
        shell, job = ('10', '0'), ('11', '0')
        first = {shell: proc(0)}
        used, owed = self.used({shell: proc(0), job: proc(1000, parent='10')}, first)
        self.assertEqual((used, owed), ({shell: 0}, [1000]))
        second = {shell: proc(0, reaped=1010)}
        self.assertEqual(self.used(first, second, owed), ({shell: 10}, []))
        self.assertEqual(self.used(first, first, owed), ({shell: 0}, []))


class Names(unittest.TestCase):
    def test_command(self):
        for args, want in [
            (['/usr/bin/node', '--inspect', '/a/b/server.mjs', '--port', '1'], 'node server.mjs --port 1'),
            (['python3', '-m', 'http.server'], 'python3 -m http.server'),
            (['bash', '-c', 'python /a/b.py'], 'bash -c python /a/b.py'),
            (['/usr/bin/sort', '/a/b.txt'], 'sort /a/b.txt'),
            (['ssh: /home/u/.ssh/cm-u@host:22 [mux]'], 'ssh: /home/u/.ssh/cm-u@host:22 [mux]'),
            (['npm run dev'], 'npm run dev'),
            (['/opt/chrome/chrome --type=renderer'], 'chrome --type=renderer'),
            ([''], 'kswapd0'),
        ]:
            with self.subTest(args):
                self.assertEqual(hh.command(args, 'kswapd0'), want)

    def test_locate(self):
        for cwd, want in [
            (hh.HOME, '~'),
            ('/', '/'),
            ('/r/repo/.claude/worktrees/topic/src', 'repo:topic'),
            ('/tmp/claude-1001/s/401382642456/scratchpad', 'scratch:642456'),
            ('/tmp/claude-1001/s/401382642456 (deleted)', 'scratch:642456'),
            (f'{hh.HOME}/snap/code/12', 'code'),
            ('/var/snap/firmware-updater/293', 'firmware-updater'),
            ('/snap/code/12', 'code'),
            ('/tmp/Rtmpdmp5bB/file2ed217469cbd66', '(Rtmp)'),
            ('/tmp/tmpab12cd34', '(tmp)'),
            ('/@alice', '@alice'),
        ]:
            with self.subTest(cwd):
                self.assertEqual(hh.locate(cwd)[0], want)

    def test_locate_finds_the_repo_above(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(f'{d}/repo/.git')
            os.makedirs(f'{d}/repo/a/b')
            self.assertEqual(hh.locate(f'{d}/repo/a/b'), ('repo', f'{d}/repo'))

    def test_account(self):
        people = {
            1002: ('alice', '/bin/zsh'), 1003: ('ftp', '/usr/sbin/nologin'), 65534: ('nobody', '/bin/sh'),
            33: ('www-data', '/bin/sh'), 584788: ('bob', '/bin/bash'),
        }

        def getpwuid(uid):
            name, shell = people[uid]
            return mock.Mock(pw_name=name, pw_shell=shell)

        hh.account.cache_clear()
        with mock.patch.object(hh.pwd, 'getpwuid', getpwuid):
            got = {uid: hh.account(uid) for uid in [*people, 99999]}
        hh.account.cache_clear()
        other = '(other users)'
        self.assertEqual(got, {1002: '@alice', 1003: other, 65534: other, 33: other, 584788: '@bob', 99999: other})


def row(**changes):
    return {'cpu': 0, 'rss': 2**20, 'swap': 0, 'name': 'proj', 'path': '/proj', 'gone': False,
            'pid': '1', 'cmd': 'python3 x.py', **changes}


def plain(text):
    return re.sub(r'\033\[[\d;]*m', '', text)


class Render(unittest.TestCase):
    def render(self, data, columns=80, rows=14, tty=True, processes=False):
        opts = argparse.Namespace(memory=False, processes=processes)
        with (mock.patch.object(hh, 'COLOR', True),
              mock.patch.object(hh.shutil, 'get_terminal_size', lambda *_: (columns, rows)),
              mock.patch.object(hh.sys, 'stdout', mock.Mock(isatty=lambda: tty))):
            return [plain(text) for text in hh.render(data, opts)]

    def test_nothing_is_wider_than_the_screen(self):
        data = [row(cmd='python3 ' + '日本' * 60), row(name='プロジェクト' * 9), row(cmd='e\u0301' * 200),
                row(name='repo:' + 't' * 60, gone=True), row(cmd='a\tb\033[31mc\x9b31m' * 30, swap=2**31)]
        for columns in (10, 40, 79, 80, 200):
            for processes in (False, True):
                for text in self.render(data, columns, processes=processes):
                    self.assertLessEqual(hh.cells(text), columns, text)
                    self.assertNotRegex(text, r'[\x00-\x1f\x7f-\x9f]')

    def test_columns_line_up(self):
        lines = self.render([row(name='日本'), row(), row(gone=True)], 200)
        starts = {hh.cells(text[:text.index('python3')]) for text in lines[3:]}
        self.assertEqual(starts, {hh.cells(lines[2][:lines[2].index('COMMAND')])})

    def test_gone_rows_stay_on_screen(self):
        for processes in (False, True):
            data = [row(cpu=50, name=f'busy{i}') for i in range(50)] + [row(name='left', gone=True)]
            lines = self.render(data, processes=processes)
            self.assertEqual(len(lines), 13)
            self.assertIn('left gone', lines[-1])

    def test_piped_output_has_every_row(self):
        self.assertEqual(len(self.render([row() for _ in range(500)], tty=False)), 503)

    def test_swap_column_only_when_there_is_some(self):
        self.assertNotIn('SWAP', self.render([row(swap=2**20)])[2])
        lines = self.render([row(cpu=9, swap=3 * 2**30), row(swap=2**20)])
        self.assertIn('SWAP', lines[2])
        self.assertIn('3.0G', lines[3])
        self.assertEqual(lines[4].count('M'), 1)


class Program(unittest.TestCase):
    def test_print_once(self):
        done = subprocess.run([HH, '-1', '-p'], capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stderr), (0, ''))
        self.assertIn('hh -1 -p', done.stdout)

    def test_closed_pipe_is_quiet(self):
        done = subprocess.run(f'"{HH}" -1 -p | true', shell=True, capture_output=True, text=True)
        self.assertEqual(done.stderr, '')


if __name__ == '__main__':
    unittest.main()
