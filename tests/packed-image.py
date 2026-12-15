#!/usr/bin/env python3
"""Execute the experimental closure patch as BESM code, optionally in DISPAK."""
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
    parser.add_argument('--image', type=Path, default=ROOT / 'build/poplan-packed.bin')
    parser.add_argument('--output', type=Path, default=ROOT / 'artifacts/packed-experiment')
    parser.add_argument('--historical', action='store_true')
    args = parser.parse_args()
    image, output = args.image.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(image.with_suffix('.map.json').read_text())
    assert hashlib.sha256(image.read_bytes()).hexdigest() == manifest['output_sha256']
    original = ROOT / 'build/poplan.bin'
    assert hashlib.sha256(original.read_bytes()).hexdigest() == manifest['input_sha256']
    old, new = original.read_bytes(), image.read_bytes()
    assert len(old) == len(new) == 0o36000 * 6
    allowed = {0o17, 0o3206, 0o3235, 0o3301, 0o5202, 0o5523, 0o10666, 0o13370, 0o17160}
    origin = int(manifest['origin'], 8)
    allowed.update(range(origin, origin + manifest['patch_words']))
    assert all(old[a:a + 6] == new[a:a + 6] or a // 6 in allowed
               for a in range(0, len(old), 6)), 'unexpected change outside the patch'
    env = {k: v for k, v in os.environ.items() if not k.startswith('POPLAN_')}
    env['POPLAN_INTERPRET_ONLY'] = '1'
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
        subprocess.run(['besmtool', 'write', '2148', '--start=01201', f'--from-file={image}'],
                       env=dict(env, HOME=str(home), BESM6_PATH=str(disk.parent)),
                       capture_output=True, check=True, timeout=60)
        subprocess.run(['besmtool', 'dump', '2148', '--start=01201', '--length=017',
                        f'--to-file={output / "installed.bin"}'], capture_output=True, check=True,
                       env=dict(env, HOME=str(home), BESM6_PATH=str(disk.parent)), timeout=60)
        assert (output / 'installed.bin').read_bytes() == image.read_bytes()
        historical_env = dict(env, POPLAN_DISPAK_HOME=str(home),
                              BESM6_PATH=f'{disk.parent}:' + env.get(
                                  'BESM6_PATH', f'{Path.home()}/.besm6:/usr/local/share/besm6'))
    template = (ROOT / 'tests/inputs/man-or-boy.pop2').read_text()
    cases = [('trivial', '2+2=>\n', '** 4\n')]
    for k in range(11):
        value = reference(k).value
        cases.append((f'canonical-{k}', template.replace('A(10,', f'A({k},'),
                      f'**{" " if value >= 0 else ""}{value}\n'))
    cases += [
        ('reduced', (ROOT / 'tests/inputs/native-rebinding.pop2').read_text(),
         '** 1\n\n** 0\n\n** 0\n\n** 1\n** 3\n'),
        ('restore', 'VARS X;77->X; FUNCTI F X;X+1;END; F(5)=>\nX=>\n', '** 6\n** 77\n'),
        ('siblings', 'VARS F G; FUNCTI MAKE X; FUNCTI INC; X+1->X; END; '
         'FUNCTI GET; X; END; INC->F; GET->G; END; MAKE(5); F(); G()=>\n', '** 6\n'),
        ('escape', 'VARS F G; FUNCTI MAKE X; FUNCTI GET;X;END;GET;END; '
         'MAKE(12)->F;MAKE(34)->G;F()=>\nG()=>\nF=G=>\n', '** 12\n** 34\n** 0\n'),
        ('helper', 'VARS F X; FUNCTI HELP; X; END; FUNCTI MAKE X; '
         'FUNCTI GET; HELP(); END; GET->F; END; MAKE(7); F()=>\n', '** 7\n'),
        ('shadow', 'VARS F; FUNCTI MAKE X; FUNCTI GET; X; END; GET->F; END; '
         'FUNCTI H X; F(),X; END; MAKE(7); H(99)=>\n', '** 7, 99\n'),
        ('three-levels', 'VARS F; FUNCTI OUT X; FUNCTI MID Y; FUNCTI GET;X+Y;END;'
         'GET;END;MID(7);END; OUT(5)->F;F()=>\n', '** 12\n'),
        ('full-values', 'VARS F;FUNCTI MAKE X;FUNCTI GET;X;END;GET;END;'
         'MAKE(1.25)->F;F()=1.25=>\nMAKE(-131073)->F;F()=>\nMAKE(NIL)->F;F()=NIL=>\n',
         '** 1\n**-131073\n** 1\n'),
        ('pair-alias', 'VARS F P;FUNCTI MAKE X;FUNCTI GET;X;END;GET;END;'
         'CONSPAIR(1,2)->P;MAKE(P)->F;3->FRONT(P);FRONT(F())=>\n', '** 3\n'),
        ('same-environment', 'VARS F G;FUNCTI MAKE X;VARS I;1->I;AGAIN:'
         'FUNCTI B;X;END;IF I=1 THEN B->F;2->I;GOTO AGAIN ELSE B->G CLOSE;'
         'END;MAKE(5);F=G=>\n', '** 0\n'),
        ('apply', 'VARS F;FUNCTI MAKE X;FUNCTI GET;X;END;GET;END;'
         'MAKE(9)->F;APPLY(F)=>\n', '** 9\n'),
        ('applist', 'VARS F G;FUNCTI MAKE X;FUNCTI ADD Y;X+Y->X;END;'
         'FUNCTI GET;X;END;ADD->F;GET->G;END;MAKE(0);APPLIST([1 2 3],F);G()=>\n', '** 6\n'),
    ]
    results = []
    for name, source, expected in cases:
        source_path = output / (name + '.pop2')
        source_path.write_text(source)
        result = subprocess.run([str(args.executable.resolve()), '--image', str(image)],
                                input=source, text=True, capture_output=True,
                                env=env, cwd=ROOT, timeout=90)
        (output / (name + '.out')).write_text(result.stdout)
        (output / (name + '.err')).write_text(result.stderr)
        assert result.returncode == 0 and normalize(result.stdout) == expected, (name, result)
        if args.historical:
            result = subprocess.run([str(ROOT / 'tools/run-dispak.sh'), '--bootstrap', str(ROOT / 'poplan.b6')],
                                    input=source, text=True, capture_output=True, env=historical_env,
                                    cwd=ROOT, timeout=90)
            (output / (name + '.historical.out')).write_text(result.stdout)
            (output / (name + '.historical.err')).write_text(result.stderr)
            assert result.returncode == 0 and normalize(result.stdout) == expected, (name, result)
        results.append(dict(case=name, historical=args.historical))
        print(name + ': passed' + (' in raw C++ and DISPAK' if args.historical else ''), flush=True)
    unsupported = [
        ('setpop', 'SETPOP();\n', 'SETPOP UNSUPPORTED'),
        ('attributes', 'VARS F;FUNCTI MAKE X;FUNCTI GET;X;END;GET;END;'
         'MAKE(1)->F;FNPROPS(F)=>\n', 'ATTRIBUTES UNSUPPORTED'),
        ('locals', 'FUNCTI W A B C D E F G H I J;A;END;W(1,2,3,4,5,6,7,8,9,10)=>\n', 'NINE SLOT LIMIT'),
        ('registry', 'FUNCTI F A B C D E;A;END;FUNCTI G J K L M N;J;END;'
         'ERASE(F(1,2,3,4,5));G(1,2,3,4,5)=>\n', 'NINE SLOT LIMIT'),
        ('gc', 'FUNCTI F N;F(N+1);END;F(0);\n', 'GC UNSUPPORTED'),
    ]
    for name, source, message in unsupported:
        result = subprocess.run([str(args.executable.resolve()), '--image', str(image)],
                                input=source, text=True, capture_output=True, env=env, cwd=ROOT, timeout=90)
        (output / (name + '.unsupported.out')).write_text(result.stdout)
        assert result.returncode == 0 and 'PACKED EXPERIMENT ' + message in result.stdout.translate(LATIN), (name, result)
        if args.historical:
            result = subprocess.run([str(ROOT / 'tools/run-dispak.sh'), '--bootstrap', str(ROOT / 'poplan.b6')],
                                    input=source, text=True, capture_output=True, env=historical_env,
                                    cwd=ROOT, timeout=90)
            (output / (name + '.unsupported.historical.out')).write_text(result.stdout)
            (output / (name + '.unsupported.historical.err')).write_text(result.stderr)
            assert result.returncode == 0 and 'PACKED EXPERIMENT ' + message in result.stdout.translate(LATIN), (name, result)
        print(name + ': explicit unsupported diagnostic passed', flush=True)
    probe = subprocess.run([str(args.probe.resolve()), '--packed-image', str(image),
                            str(output / 'canonical-10.pop2'), str(image.with_suffix('.symbols'))],
                           text=True, capture_output=True, cwd=ROOT, env=env, timeout=120)
    (output / 'canonical.stats').write_text(probe.stdout)
    (output / 'canonical.stats.err').write_text(probe.stderr)
    assert probe.returncode == 0, probe
    stats = dict((key, int(value)) for key, value in (line.split('=') for line in probe.stdout.splitlines()))
    assert stats['translated'] == 0 and stats['d_CLOSURES'] == stats['d_ENVIRONMENTS'] == 722
    assert stats['d_CURRENT'] == stats['d_DEPTH'] == 0 and stats['depth_peak'] == 1025
    assert stats['r17_max'] < 0o67000 < stats['r6_min']
    assert hashlib.sha256(original.read_bytes()).hexdigest() == manifest['input_sha256']
    if args.historical:
        assert hashlib.sha256(source_disk.read_bytes()).hexdigest() == source_hash
    (output / 'comparisons.json').write_text(json.dumps(dict(cases=results,
        unsupported=len(unsupported), statistics=stats), indent=2) + '\n')
    print(f'{len(results)} complete cases, {len(unsupported)} unsupported diagnostics, and raw state probe passed')


if __name__ == '__main__':
    main()
