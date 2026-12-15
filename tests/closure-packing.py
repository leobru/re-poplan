#!/usr/bin/env python3
"""Check proposed packed layouts against guarded native closure execution."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
packing = runpy.run_path(str(ROOT / 'tools/closure-packing.py'))
oracle = runpy.run_path(str(ROOT / 'tools/man-or-boy-depth.py'))['man_or_boy']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--executable', type=Path, default=ROOT / 'build/cpp/poplan_native_guard')
    parser.add_argument('--output', type=Path, default=ROOT / 'artifacts/packed-closures')
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    environment = {k: v for k, v in os.environ.items() if not k.startswith('POPLAN_')}
    template = (ROOT / 'tests/inputs/man-or-boy.pop2').read_text()
    cases = []
    for k in range(11):
        result = oracle(k)
        cases.append((f'canonical-{k}', template.replace('A(10,', f'A({k},'),
                      f'**{" " if result.value >= 0 else ""}{result.value}\n', result))
    cases += [
        ('reduced', (ROOT / 'tests/inputs/native-rebinding.pop2').read_text(),
         '** 1\n\n** 0\n\n** 0\n\n** 1\n** 3\n', None),
        ('siblings', 'VARS F G; FUNCTI MAKE X; FUNCTI INC; X+1->X; END; '
         'FUNCTI GET; X; END; INC->F; GET->G; END; MAKE(5); F(); G()=>\n', '** 6\n', None),
        ('dynamic-helper', 'VARS F X; FUNCTI HELP; X; END; FUNCTI MAKE X; '
         'FUNCTI GET; HELP(); END; GET->F; END; MAKE(7); F()=>\n', '** 7\n', None),
        ('shadow', 'VARS F; FUNCTI MAKE X; FUNCTI GET; X; END; GET->F; END; '
         'FUNCTI H X; F(),X; END; MAKE(7); H(99)=>\n', '** 7, 99\n', None),
    ]
    checks = packing['self_test']()
    reports = []
    for name, source, expected, reference in cases:
        result = subprocess.run([str(args.executable.resolve()), '--native',
                                 '--native-closures=experimental', '--native-binding-trace'],
                                input=source, text=True, capture_output=True,
                                cwd=ROOT, env=environment, timeout=60)
        (output / f'{name}.pop2').write_text(source)
        (output / f'{name}.out').write_text(result.stdout)
        trace = output / f'{name}.trace'
        trace.write_text(result.stderr)
        assert result.returncode == 0 and result.stdout == expected, (name, result)
        report = packing['replay'](trace)
        if reference:
            assert report['calls'] == reference.total_calls
            assert report['closures'] == reference.a_calls
            assert report['peak']['active_calls'] == reference.maximum_depth
            assert report['peak']['active_own_records'] == reference.maximum_a_depth
        if name == 'reduced':
            assert report['k_write_prefix'] == [1, 0, 0]
        reports.append(dict(case=name, **report))
        print(f'{name}: {report["binding_checks"]} binding checks, '
              f'{report["reconstructed_view_checks"]} reconstructed owners; '
              f'full-value/view/flags peak {report["peak"]["full_value_view_flags_no_gc_words"]} words', flush=True)
    (output / 'comparisons.json').write_text(json.dumps(
        dict(packing_roundtrips=checks, cases=reports), indent=2) + '\n')
    print(f'{len(reports)} guarded native traces and {checks} field-packing cases passed')


if __name__ == '__main__':
    main()
