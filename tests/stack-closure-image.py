#!/usr/bin/env python3
"""Check the smaller, dynamic-extent BESM closure patch in two emulators."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
normalize = runpy.run_path(str(ROOT / 'tools/normalize-output.py'))['normalize']
reference = runpy.run_path(str(ROOT / 'tools/man-or-boy-depth.py'))['man_or_boy']
LATIN = str.maketrans(dict(zip('АВСЕНКМОРТХУ', 'ABCEHKMOPTXY')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--executable', type=Path, default=ROOT / 'build/cpp/poplan')
    parser.add_argument('--probe', type=Path, default=ROOT / 'build/cpp/poplan_core_tests')
    parser.add_argument('--image', type=Path, default=ROOT / 'build/poplan-stack-closures.bin')
    parser.add_argument('--output', type=Path, default=ROOT / 'artifacts/minimal-closures')
    parser.add_argument('--historical', action='store_true')
    args = parser.parse_args()
    image, output = args.image.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(image.with_suffix('.map.json').read_text())
    original = ROOT / 'build/poplan.bin'
    before, after = original.read_bytes(), image.read_bytes()
    assert hashlib.sha256(before).hexdigest() == manifest['input_sha256']
    assert hashlib.sha256(after).hexdigest() == manifest['output_sha256']
    assert len(before) == len(after) == 0o36000 * 6
    allowed = {0o17, 0o2750, 0o3210, 0o3257, 0o5107, 0o5202,
               0o5523, 0o10666, 0o13370, 0o17010}
    origin = int(manifest['origin'], 8)
    allowed.update(range(origin, origin + manifest['patch_words']))
    assert all(before[a:a+6] == after[a:a+6] or a // 6 in allowed
               for a in range(0, len(before), 6)), 'unexpected image change'
    env = {k: v for k, v in os.environ.items() if not k.startswith('POPLAN_')}
    env['POPLAN_INTERPRET_ONLY'] = '1'
    engines = [('raw', [str(args.executable.resolve()), '--image', str(image)], env)]
    if args.historical:
        disk_dir = Path(os.environ.get('BESM6_DISK_DIR', Path.home() / '.besm6'))
        source_disk = disk_dir / '2148'
        source_hash = hashlib.sha256(source_disk.read_bytes()).hexdigest()
        home = output / 'historical-home'
        disk = home / '.besm6/2148'
        disk.parent.mkdir(parents=True, exist_ok=True)
        assert not disk.is_symlink()
        assert not disk.exists() or not disk.samefile(source_disk)
        shutil.copyfile(source_disk, disk)
        disk_env = dict(env, HOME=str(home), BESM6_PATH=str(disk.parent))
        subprocess.run(['besmtool', 'write', '2148', '--start=01201', f'--from-file={image}'],
                       capture_output=True, check=True, env=disk_env, timeout=60)
        subprocess.run(['besmtool', 'dump', '2148', '--start=01201', '--length=017',
                        f'--to-file={output / "installed.bin"}'], capture_output=True,
                       check=True, env=disk_env, timeout=60)
        assert (output / 'installed.bin').read_bytes() == after
        historical_env = dict(env, POPLAN_DISPAK_HOME=str(home),
                              BESM6_PATH=f'{disk.parent}:' + env.get(
                                  'BESM6_PATH', f'{Path.home()}/.besm6:/usr/local/share/besm6'))
        engines.append(('historical', [str(ROOT / 'tools/run-dispak.sh'),
                        '--bootstrap', str(ROOT / 'poplan.b6')], historical_env))

    def execute(name, source, expected=None):
        (output / (name + '.pop2')).write_text(source)
        for engine, command, settings in engines:
            result = subprocess.run(command, input=source, text=True, capture_output=True,
                                    env=settings, cwd=ROOT, timeout=90)
            (output / f'{name}.{engine}.out').write_text(result.stdout)
            (output / f'{name}.{engine}.err').write_text(result.stderr)
            assert result.returncode == 0, (name, engine, result)
            if expected is None:
                assert 'STACK CLOSURE UNSUPPORTED' in result.stdout.translate(LATIN), (name, engine, result)
            else:
                assert normalize(result.stdout) == expected, (name, engine, result)
        print(f'{name}: passed in ' + ', '.join(e[0] for e in engines), flush=True)

    cases = [('trivial', '2+2=>\n', '** 4\n')]
    cases.append(('quine', (ROOT / 'quine.pop2').read_text(),
                  (ROOT / 'tests/expected/quine.out').read_text()))
    template = (ROOT / 'tests/inputs/man-or-boy.pop2').read_text()
    for k in range(11):
        value = reference(k).value
        cases.append((f'canonical-{k}', template.replace('A(10,', f'A({k},'),
                      f'**{" " if value >= 0 else ""}{value}\n'))
    cases += [
        ('reduced', (ROOT / 'tests/inputs/native-rebinding.pop2').read_text(),
         '** 1\n\n** 0\n\n** 0\n\n** 1\n** 3\n'),
        ('restore', 'VARS X;77->X; FUNCTI F X;X+1;END; F(5)=>\nX=>\n', '** 6\n** 77\n'),
        ('live-mutation', 'FUNCTI MAKE X;FUNCTI INC;X+1->X;END;'
         'FUNCTI GET;X;END;INC();GET(),X;END;MAKE(5)=>\n', '** 6, 6\n'),
        ('dynamic-helper', 'VARS X;FUNCTI HELP;X;END;FUNCTI MAKE X;'
         'FUNCTI GET;HELP();END;GET();END;MAKE(7)=>\n', '** 7\n'),
        ('full-values', 'FUNCTI MAKE X;FUNCTI GET;X;END;GET();END;'
         'MAKE(1.25)=1.25=>\nMAKE(-131073)=>\nMAKE(NIL)=NIL=>\n',
         '** 1\n**-131073\n** 1\n'),
        ('pair-alias', 'VARS P;FUNCTI MAKE X;FUNCTI GET;X;END;'
         '3->FRONT(X);GET();END;CONSPAIR(1,2)->P;MAKE(P)=P=>\nFRONT(P)=>\n',
         '** 1\n** 3\n'),
        ('swapped-values', 'FUNCTI ZERO;0;END;\nFUNCTI F N X G;FUNCTI B;X;END;'
         'IF N=0 THEN G()=NIL,X=1.25 ELSE F(0,1.25,B) CLOSE;END;\nF(1,NIL,ZERO)=>\n',
         '** 1, 1\n'),
        ('swapped-pair', 'VARS P;FUNCTI ZERO;0;END;\nFUNCTI F N X G;FUNCTI B;X;END;'
         'IF N=0 THEN 3->FRONT(G());G()=P,X=1.25 ELSE F(0,1.25,B) CLOSE;END;\n'
         'CONSPAIR(1,2)->P;F(1,P,ZERO)=>\nFRONT(P)=>\n', '** 1, 1\n** 3\n'),
        ('apply', 'FUNCTI MAKE X;FUNCTI GET;X;END;APPLY(GET);END;MAKE(9)=>\n', '** 9\n'),
        ('same-environment', 'FUNCTI MAKE X;VARS I F G;1->I;AGAIN:'
         'FUNCTI B;X;END;IF I=1 THEN B->F;2->I;GOTO AGAIN ELSE B->G CLOSE;'
         'F=G;END;MAKE(5)=>\n', '** 0\n'),
        ('ten-slots', 'FUNCTI MAKE A B C D E F G H I J;'
         'FUNCTI GET;A+J;END;GET();END;MAKE(1,2,3,4,5,6,7,8,9,10)=>\n', '** 11\n'),
    ]
    for case in cases:
        execute(*case)
    unsupported = [
        ('retired-owner', 'VARS F;FUNCTI MAKE X;FUNCTI GET;X;END;GET;END;MAKE(7)->F;F()=>\n'),
        ('foreign-family', 'FUNCTI H Y;Y;END;FUNCTI MAKE X;FUNCTI GET;X;END;H(3);END;MAKE(7);\n'),
        ('active-reset', 'FUNCTI MAKE X;FUNCTI GET;X;END;SETPOP();END;MAKE(7);\n'),
        ('attributes', 'FUNCTI MAKE X;FUNCTI GET;X;END;FNPROPS(GET);END;MAKE(7);\n'),
        ('gc', 'FUNCTI F;VARS P I;NIL->P;0->I;LOOP:I+1->I;'
         'CONSPAIR(I,P)->P;IF I<5000 THEN GOTO LOOP CLOSE;END;F();\n'),
    ]
    for case in unsupported:
        execute(*case)

    probe = subprocess.run([str(args.probe.resolve()), '--packed-image', str(image),
                            str(output / 'canonical-10.pop2'), str(image.with_suffix('.symbols'))],
                           text=True, capture_output=True, cwd=ROOT, env=env, timeout=120)
    (output / 'canonical.stats').write_text(probe.stdout)
    (output / 'canonical.stats.err').write_text(probe.stderr)
    assert probe.returncode == 0, probe
    stats = dict((k, int(v)) for k, v in (line.split('=') for line in probe.stdout.splitlines()))
    assert stats['translated'] == stats['d_ACTIVE'] == 0
    assert stats['activation_records'] == stats['closure_instances'] == 722
    assert stats['r17_max'] < 0o67000 < stats['r6_min']
    controls = []
    if args.historical:
        # Isolate the capacity change from the closure correction. The old
        # watchpoint is real supervisor behavior, absent from the raw CPU.
        def install(path):
            subprocess.run(['besmtool', 'write', '2148', '--start=01201', f'--from-file={path}'],
                           env=disk_env, capture_output=True, check=True, timeout=60)

        try:
            for variant, address, values in [('original-stack', 0o17010, [5, 6]),
                                              ('optimizer-on', 0o5202, [4])]:
                control = bytearray(after)
                control[address*6:address*6+6] = before[address*6:address*6+6]
                path = output / (variant + '.bin')
                path.write_bytes(control)
                install(path)
                for k in values:
                    source = template.replace('A(10,', f'A({k},')
                    result = subprocess.run(engines[-1][1], input=source, text=True,
                                            capture_output=True, env=historical_env, cwd=ROOT, timeout=90)
                    (output / f'{variant}-{k}.historical.out').write_text(result.stdout)
                    (output / f'{variant}-{k}.historical.err').write_text(result.stderr)
                    assert result.returncode == 0, result
                    if variant == 'original-stack' and k == 5:
                        assert normalize(result.stdout) == '** 0\n', result
                    else:
                        assert 'ОШИБКА 13000' in result.stdout, result
                    controls.append(dict(variant=variant, k=k))
        finally:
            install(image)
    assert hashlib.sha256(original.read_bytes()).hexdigest() == manifest['input_sha256']
    if args.historical:
        assert hashlib.sha256(source_disk.read_bytes()).hexdigest() == source_hash
    (output / 'comparisons.json').write_text(json.dumps(dict(
        cases=[case[0] for case in cases], unsupported=[case[0] for case in unsupported],
        historical=args.historical, statistics=stats, controls=controls), indent=2) + '\n')
    print(f'{len(cases)} complete cases, {len(unsupported)} explicit limits, '
          f'{len(controls)} historical controls, and raw state probe passed')


if __name__ == '__main__':
    main()
