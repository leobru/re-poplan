#!/usr/bin/env python3
"""Exercise PROGRAM/PERSO through the historical Monitor Dubna in DISPAK.

Saved runs and the status summary belong in artifacts/, outside make clean.
No C++ backend takes part in these comparisons.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
adapter = runpy.run_path(str(ROOT / 'tools/poplan-dubna.py'))
LATIN = adapter['LATIN']


def program_output(text: str) -> str:
    """Discard session framing and the printer margin, keeping program text."""
    banner = re.search(r'ПОПЛАН 2\.1[^\n]*\n', text)
    assert banner, 'POPLAN greeting missing'
    text = text[banner.end():]
    text = re.split(r'(?m)^ВЫХОД\s', text)[0]
    return '\n'.join(line.strip().lstrip(':').strip() for line in text.splitlines()
                     if line.strip().strip(':')) + '\n'


def results(text: str) -> list[str]:
    return [value.strip() for value in
            re.findall(r'(?m)^[ \t:]*\*\*(?!\*)[ \t]*([^\r\n]+)', text)]


class Tests:
    def __init__(self, args):
        self.output = args.output.resolve() / args.mode
        self.output.mkdir(parents=True, exist_ok=True)
        (self.output / 'status.json').unlink(missing_ok=True)
        self.library = args.library.resolve()
        self.reference_library = args.reference_library.resolve()
        self.summary = []
        self.source_hashes = {name: adapter['sha'](path)
                              for name, path in adapter['source_volumes']().items()}

    def run(self, name, cards, terminal=None, *, expected=None, oracle=False,
            printer_marker=None, diagnostic=None, listing=True, reference_source=None,
            oracle_layout=False, library=None):
        directory = self.output / name
        directory.mkdir(parents=True, exist_ok=True)
        source = directory / 'cards.pop2'
        source.write_text(cards)
        library = self.library if library is None else library.resolve()
        command = [str(ROOT / 'tools/run-poplan-dubna.sh'), '--library', str(library),
                   '--session-dir', str(directory)]
        if listing:
            command += ['--listing', str(directory / 'printer.txt')]
        if terminal is not None:
            command += ['--tele']
        result = subprocess.run(command + [str(source)], input=terminal or '', text=True,
                                capture_output=True, cwd=ROOT, timeout=60)
        (directory / 'terminal.out').write_text(result.stdout)
        (directory / 'launcher.stderr').write_text(result.stderr)
        assert result.returncode == 0, (name, result.stderr)
        printer = (directory / 'printer.txt').read_text() if listing else result.stdout
        # E74's exit status alone is insufficient: require Monitor's STOP* return.
        combined = printer + result.stdout
        # POP diagnostics are expected in recovery cases; monitor/loader
        # diagnostics belong to the preamble, before the language starts.
        adapter['check_monitor'](combined.split('ПОПЛАН 2.1')[0] + '\n' + result.stdout[-100:])
        assert '00411:' in result.stdout, name + ': normal Monitor return missing'
        program = result.stdout if terminal is not None else printer
        assert 'ВСЕГО ВАМ ДОБРОГО' in program, name + ': farewell missing'
        actual = program_output(program)
        (directory / 'program.normalized').write_text(actual)
        if expected is not None:
            assert results(program) == expected, (name, results(program), expected)
        if diagnostic:
            assert diagnostic in program, (name, diagnostic)
            assert 'SETPOP' in program.translate(LATIN), name + ': recovery missing'
        if printer_marker:
            assert printer_marker in printer, name + ': LPO output missing'
            assert printer_marker not in result.stdout, name + ': printer leaked to terminal'
        if terminal is not None:
            assert not results(printer), name + ': terminal results leaked to printer'
        if oracle:
            reference_source = cards if reference_source is None else reference_source
            if terminal is None:
                reference_source = '\n'.join(line.rstrip(' ') for line in
                                              reference_source.expandtabs(8).splitlines())
            reference = subprocess.run(
                [str(ROOT / 'tools/run-dispak.sh'), '-p', '--bootstrap', str(ROOT / 'poplan.b6')],
                input=reference_source + '\n^\n', text=True, capture_output=True, cwd=ROOT,
                env=dict(os.environ, POPLAN_DISPAK_HOME=str(directory / 'reference-home')),
                timeout=60)
            (directory / 'reference.out').write_text(reference.stdout)
            (directory / 'reference.stderr').write_text(reference.stderr)
            assert reference.returncode == 0, (name, reference.stderr)
            reference_output = program_output(reference.stdout)
            if oracle_layout:
                # EXREP echoes ':' before source lines. The terminal flushes
                # those lines during input; the batch printer keeps them on
                # the current line. Compare results exactly and all remaining
                # text with whitespace/echo prompts removed in this case only.
                assert results(program) == results(reference.stdout), name + ': result comparison'
                assert re.sub(r'[\s:]', '', actual) == re.sub(r'[\s:]', '', reference_output), \
                    name + ': bootstrap text comparison'
            else:
                assert actual == reference_output, name + ': bootstrap comparison'
        self.summary.append(dict(case=name, bootstrap_comparison=oracle,
                                 comparison='program-output-layout' if oracle_layout else 'program-output',
                                 library_sha256=adapter['sha'](library),
                                 results=results(program), normal_monitor_return=True))
        print(name + ': passed', flush=True)
        return actual

    def batch(self):
        self.run('trivial', '2+2=>\n', expected=['4'], oracle=True)
        self.run('stdout-printer', '2+2=>\n', expected=['4'], listing=False)
        self.run('card-boundaries', '\n' + ' ' * 80 + '\n' + ' '*76 + '2+2\n=>',
                 expected=['4'], oracle=True)
        self.run('characters', '"СЛОВО",\'ПРИВЕТ\'=>\n', oracle=True)
        columns = "VARS S;\n'A   \nB'->S;\nDATALE(S),SUBSCC(2,S),SUBSCC(3,S)=>\n"
        self.run('literal-card-trimming', columns, expected=['3, 10, 66'], oracle=True)
        blank = "VARS S;\n'A  \n" + ' '*80 + "\nB'->S;\n"
        self.run('literal-blank-card', blank + 'DATALE(S),SUBSCC(2,S),SUBSCC(3,S)=>\n',
                 expected=['4, 10, 10'], oracle=True)
        inner = "VARS S;\n'  A  B   \nC'->S;\n"
        self.run('literal-inner-spaces', inner +
                 'DATALE(S),SUBSCC(1,S),SUBSCC(3,S),SUBSCC(4,S),SUBSCC(7,S)=>\n',
                 expected=['8, 32, 65, 32, 10'], oracle=True)
        boundaries = 'VARS S;\n'
        expected = []
        for last in (1, 2, 6, 7, 12, 13, 78, 79, 80):
            boundaries += "'" + 'X'*(last-1) + ' '*(80-last) + "\nZ'->S;\n"
            boundaries += f'DATALE(S),SUBSCC({last},S),SUBSCC({last+1},S)=>\n'
            expected.append(f'{last+1}, 10, 90')
        self.run('trim-word-boundaries', boundaries, expected=expected, oracle=True)
        for name, path in [('quine', ROOT / 'quine.pop2'),
                           ('primitives', ROOT / 'tests/inputs/primitives.pop2'),
                           ('language', ROOT / 'tests/inputs/language-coverage.pop2'),
                           ('standard-functions', ROOT / 'tests/inputs/standard-functions-coverage.pop2')]:
            self.run(name, path.read_text(), oracle=True)
        zone = (ROOT / 'zone1224.pop2').read_text()
        output = self.run('zone1224-cards', zone, oracle=True, oracle_layout=True)
        assert 'ОШИБКА' not in output, 'zone1224 cards must execute without diagnostics'
        self.run('recovery', '1+*2;\n314=>\n', expected=['314'], diagnostic='04020')
        self.run('setpop', 'SETPOP();\n314=>\n', expected=['314'])
        self.run('batch-bindings', 'CHARIN=CUCHIN,POPMESS([CI])=CUCHIN=>\n',
                 expected=['1, 1'])
        self.run('empty-cards', '', expected=[])

    def tele(self):
        self.run('terminal-first', '555=>\n', '99=>\n^\n', expected=['99'])
        self.run('compile-cards', '2+2=>\n',
                 '99=>\n[CI].POPMESS.COMPILE;\n88=>\n^\n', expected=['99', '4', '88'])
        self.run('empty-card-eof', '', '[CI].POPMESS.COMPILE;\n88=>\n^\n', expected=['88'])
        self.run('card-caret', '4=>\n^\n999=>\n',
                 '[CI].POPMESS.COMPILE;\n88=>\n^\n', expected=['4', '88'])
        self.run('independent-suppliers', 'Q\n',
                 'VARS TI CI;CHARIN->TI;CUCHIN->CI;TI=CI=>\n'
                 'CI()=>\nTI()=>\nZ\n88=>\n^\n', expected=['0', '81', '90', '88'])
        self.run('ci-constructor', '55=>\n',
                 'VARS CI;[CI].POPMESS->CI;CI=CUCHIN,CI=CHARIN=>\n'
                 '[TI].POPMESS=CHARIN=>\n'
                 '[CI].POPMESS.COMPILE;\n88=>\n^\n', expected=['1, 0', '1', '55', '88'])
        self.run('online-offline', '55=>\nONLINE\n',
                 'MACRO ONLINE;CHARIN.INCHARITEM.FNTOLIST->PROGLIST END;\n'
                 'MACRO OFFLINE;CUCHIN.INCHARITEM.FNTOLIST->PROGLIST END;\n'
                 '99=>\nOFFLINE\n88=>\n^\n', expected=['99', '55', '88'])
        self.run('printer', '',
                 'VARS P;[LPO].POPMESS->P;P(65);P(10);P(94);\n77=>\n^\n',
                 expected=['77'], printer_marker='\n  А\n')
        self.run('terminal-recovery', '555=>\n', '1+*2;\n314=>\n^\n',
                 expected=['314'], diagnostic='04020')
        self.run('card-recovery', '1+*2;\n555=>\n',
                 '[CI].POPMESS.COMPILE;\n314=>\n^\n',
                 expected=['314'], diagnostic='04020')
        zone = (ROOT / 'zone1224.pop2').read_text()
        self.run('zone1224-terminal', '', zone + '\n^\n', oracle=True, reference_source=zone)

    def closures(self):
        manifest = json.loads(self.library.with_suffix('.json').read_text())
        assert manifest['variant'] == 'stack-closures', 'experimental PERSO required'
        baseline = json.loads(self.reference_library.with_suffix('.json').read_text())
        assert baseline['source_sha256'] == adapter['SOURCE_SHA256'], 'original control required'
        source = (ROOT / 'tests/inputs/man-or-boy.pop2').read_text()
        values = [1, 0, -2, 0, 1, 0, 1, -1, -10, -30, -67]
        for k, expected in enumerate(values):
            self.run(f'man-or-boy-{k}', source.replace('A(10,', f'A({k},'),
                     expected=[str(expected)])
        self.run('after-man-or-boy', source + '\nSETPOP();\n42=>\n',
                 expected=['-67', '42'])
        self.run('tele-man-or-boy', source, '[CI].POPMESS.COMPILE;\n99=>\n^\n',
                 expected=['-67', '99'])
        for k in (4, 10):
            self.run(f'original-man-or-boy-{k}', source.replace('A(10,', f'A({k},'),
                     library=self.reference_library, expected=[], diagnostic='13000')

    def guards(self):
        # These checks must fail before launching a monitor job.
        for name, text, message in [('long-card', ' ' * 81, '80 columns'),
                                    ('control-card', '*END FILE\n', 'control card')]:
            path = self.output / (name + '.pop2')
            path.write_text(text)
            result = subprocess.run([str(ROOT / 'tools/run-poplan-dubna.sh'),
                                     '--library', str(self.library), str(path)],
                                    text=True, capture_output=True, timeout=10)
            assert result.returncode == 1 and message in result.stderr, name
            self.summary.append(dict(case=name, rejected_before_execution=True))

    def finish(self):
        for name, path in adapter['source_volumes']().items():
            assert adapter['sha'](path) == self.source_hashes[name], 'source volume changed'
        (self.output / 'status.json').write_text(json.dumps(
            dict(cases=self.summary, source_volumes=self.source_hashes,
                 library_manifest=json.loads(self.library.with_suffix('.json').read_text())),
            indent=2) + '\n')
        print(f'{len(self.summary)} checks passed; source volumes unchanged')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['batch', 'tele', 'closures'], required=True)
    parser.add_argument('--output', type=Path, default=ROOT / 'artifacts/dubna-tests')
    parser.add_argument('--library', type=Path, default=ROOT / 'build/dubna/poplan.perso.bin')
    parser.add_argument('--reference-library', type=Path,
                        default=ROOT / 'build/dubna/poplan.perso.bin')
    args = parser.parse_args()
    tests = Tests(args)
    getattr(tests, args.mode)()
    tests.guards()
    tests.finish()


if __name__ == '__main__':
    main()
