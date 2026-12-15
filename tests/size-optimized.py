#!/usr/bin/env python3
"""Compare the optimized BESM image with raw execution and optional DISPAK.

Always disable semantic C++ dispatch: these tests must execute the patched
instructions. Keep outputs, disk copies and the comparison summary outside build/.
"""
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--executable', type=Path, required=True)
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--historical', action='store_true')
    args = parser.parse_args()
    binary, image, output = (x.resolve() for x in
                             (args.executable, args.image, args.output))
    output.mkdir(parents=True, exist_ok=True)
    reference = ROOT / 'build/poplan.bin'
    manifest = json.loads(image.with_suffix('.map.json').read_text())
    original, optimized = reference.read_bytes(), image.read_bytes()
    assert hashlib.sha256(original).hexdigest() == manifest['input_sha256']
    assert hashlib.sha256(optimized).hexdigest() == manifest['output_sha256']
    assert len(original) == len(optimized) == manifest['image_bytes']
    # Trap unexpected execution of the reclaimed holes, rather than letting
    # zero words execute as ATX 0. This is a second experimental image only.
    poisoned = bytearray(optimized)
    stop = (0o33 << 15)
    for address in manifest['freed_words']:
        offset = int(address, 8) * 6
        assert optimized[offset:offset + 6] == bytes(6)
        poisoned[offset:offset + 6] = ((stop << 24) | stop).to_bytes(6, 'big')
    poison_path = output / 'poisoned.bin'
    poison_path.write_bytes(poisoned)
    environment = {k: v for k, v in os.environ.items() if not k.startswith('POPLAN_')}
    environment['POPLAN_INTERPRET_ONLY'] = '1'
    disk_search = environment.get('BESM6_PATH', f'{Path.home()}/.besm6:/usr/local/share/besm6')
    if args.historical:
        # Preserve the bootstrap and all other zones, replacing only the flat
        # program image on a private, regular disk copy. Never write via the
        # wrapper's usual symlink to the source volume.
        source_disk = Path(os.environ.get('BESM6_DISK_DIR', Path.home() / '.besm6')) / '2148'
        source_hash = hashlib.sha256(source_disk.read_bytes()).hexdigest()
        optimized_home = output / 'optimized-historical-home'
        destination = optimized_home / '.besm6/2148'
        destination.parent.mkdir(parents=True, exist_ok=True)
        assert not destination.is_symlink(), 'private disk must be a regular file'
        assert not destination.exists() or not destination.samefile(source_disk)
        shutil.copyfile(source_disk, destination)
        disk_environment = dict(environment, HOME=str(optimized_home),
                                BESM6_PATH=str(destination.parent))
        subprocess.run(['besmtool', 'write', '2148', '--start=01201',
                        f'--from-file={image}'], env=disk_environment,
                       check=True, capture_output=True, timeout=60)
        recovered = output / 'historical-image.bin'
        subprocess.run(['besmtool', 'dump', '2148', '--start=01201', '--length=017',
                        f'--to-file={recovered}'], env=disk_environment,
                       check=True, capture_output=True, timeout=60)
        assert recovered.read_bytes() == optimized, 'private disk contains optimized image'
        assert hashlib.sha256(source_disk.read_bytes()).hexdigest() == source_hash
    cases = [('trivial', '2+2=>\n', '** 4\n')]
    for path in sorted((ROOT / 'tests/inputs').glob('*.pop2')):
        if path.stem == 'man-or-boy-two':
            # This variant loops indefinitely in the original interpreter.
            continue
        cases.append((path.stem, path.read_text(), None))
    for name in ('quine', 'zone1222', 'zone1223', 'zone1224'):
        cases.append((name, (ROOT / (name + '.pop2')).read_text(), None))
    game = (ROOT / 'ttt.pop2').read_text().replace('INTOF(100*POPTIM())->RANSEED',
                                                 '1->RANSEED')
    assert game != (ROOT / 'ttt.pop2').read_text(), 'fixed seed must replace clock seed'
    cases.append(('game', game + '\nFOURS;\nYES YES\n0 0 0\n1 1 1\nRESIGN NO\n', None))
    for name, call, depths in (
        ('triangular-no-local', 'TRI(10)', (124, 125)),
        ('triangular-one-local', 'TRI(10)', (82, 83)),
        ('triangular-five-fakes', 'TRI(10,0,0,0,0,0)', (34, 35)),
        ('triangular-nested-numeric-fakes', 'TRI(10,0,0,0,0,0)', (26, 27)),
    ):
        source = (ROOT / f'tests/inputs/{name}.pop2').read_text()
        assert call in source
        for depth in depths:
            text = source.replace(call, call.replace('10', str(depth), 1))
            expected = (f'** {depth * (depth + 1) // 2}\n'
                        if depth == depths[0] else None)
            cases.append((f'{name}-{depth}', text, expected))
    for case in json.loads((ROOT / 'tests/inputs/coverage-expansion.json').read_text()):
        cases.append(('probe-' + case['name'], case['input'], case.get('expected')))
    cases.append(('library', '[POPLIB EXAMPL].LIBRARY.COMPILE;\n2+2=>\n', None))
    man_or_boy = (ROOT / 'tests/inputs/man-or-boy.pop2').read_text()
    for depth in (3, 4):
        cases.append((f'man-or-boy-{depth}', man_or_boy.replace('A(10,', f'A({depth},'),
                      '** 0\n' if depth == 3 else None))
    selected = {'trivial', 'quine', 'primitives', 'language-coverage',
                'standard-functions-coverage', 'zone1224', 'game',
                'triangular-no-local-124', 'triangular-no-local-125',
                'man-or-boy', 'man-or-boy-3', 'man-or-boy-4', 'library'}
    boundary_failures = {'triangular-no-local-125', 'triangular-one-local-83',
                         'triangular-five-fakes-35', 'triangular-nested-numeric-fakes-27'}
    selected.update(boundary_failures)
    summary = []
    for name, source, expected in cases:
        directory = output / name
        directory.mkdir(exist_ok=True)
        (directory / 'input.pop2').write_text(source)
        values, disks = {}, []
        for mode, program in (('original', reference), ('optimized', image),
                              ('poisoned', poison_path)):
            command = [str(binary), '--image', str(program)]
            if name in ('popmess-devices', 'popmess-errors'):
                disk = directory / (mode + '.bin')
                disk.write_bytes(bytes(6144 * 3))
                command += ['--disk-rw', f'57={disk}']
            result = subprocess.run(command, input=source, text=True, capture_output=True,
                                    cwd=ROOT, env=environment, timeout=60)
            (directory / (mode + '.out')).write_text(result.stdout)
            (directory / (mode + '.err')).write_text(result.stderr)
            if result.returncode:
                raise RuntimeError(f'{name}/{mode}: {result.returncode}: {result.stderr[-2000:]}')
            values[mode] = normalize(result.stdout)
            (directory / (mode + '.normalized')).write_text(values[mode])
            if name in ('popmess-devices', 'popmess-errors'):
                disks.append(disk.read_bytes())
        assert values['original'] == values['optimized'] == values['poisoned'], name
        assert not disks or disks[0] == disks[1] == disks[2], name + ' disk contents'
        assert not disks or disks[0] != bytes(6144 * 3), name + ' must write the disk'
        if expected is not None:
            assert values['optimized'] == expected, (name, values['optimized'], expected)
        historical = args.historical and name in selected
        historical_matches = None
        if historical:
            result = subprocess.run(
                [str(ROOT / 'tools/run-dispak.sh'), '--bootstrap', str(ROOT / 'poplan.b6')],
                input=source, text=True, capture_output=True, cwd=ROOT,
                env=dict(environment, POPLAN_DISPAK_HOME=str(directory / 'historical-home'),
                         BESM6_PATH=f'{directory}/historical-home/.besm6:{disk_search}'),
                timeout=60)
            (directory / 'historical.out').write_text(result.stdout)
            (directory / 'historical.err').write_text(result.stderr)
            assert result.returncode == 0, (name, result.stderr)
            historical_value = normalize(result.stdout)
            result = subprocess.run(
                [str(ROOT / 'tools/run-dispak.sh'), '--bootstrap', str(ROOT / 'poplan.b6')],
                input=source, text=True, capture_output=True, cwd=ROOT,
                env=dict(environment, POPLAN_DISPAK_HOME=str(optimized_home),
                         BESM6_PATH=f'{optimized_home}/.besm6:{disk_search}'), timeout=60)
            (directory / 'historical-optimized.out').write_text(result.stdout)
            (directory / 'historical-optimized.err').write_text(result.stderr)
            assert result.returncode == 0, (name, result.stderr)
            assert normalize(result.stdout) == historical_value, name + ' optimized DISPAK output'
            historical_matches = historical_value == values['optimized']
            if name in boundary_failures or name in ('man-or-boy', 'man-or-boy-4'):
                # Historical recursive exhaustion occurs sooner than in the
                # reference C++ runner. Audit it separately from optimization.
                assert 'ОШИБКА 13000' in historical_value
                if name in boundary_failures:
                    depth = int(name.rsplit('-', 1)[1])
                    assert values['original'] == f'** {depth * (depth + 1) // 2}\n'
                else:
                    assert 'ОШИБКА 12010' in values['original']
            else:
                assert historical_matches, name + ' historical output'
        summary.append({'case': name, 'raw_image_comparisons': 2,
                        'historical_comparison': historical,
                        'historical_matches': historical_matches,
                        'disk_contents_compared': bool(disks)})
        note = (' (recorded reference C++ / DISPAK difference)' if historical_matches is False
                else ' (including DISPAK)' if historical else '')
        print(f'{name}: pass' + note, flush=True)
    (output / 'comparisons.json').write_text(json.dumps(summary, indent=2) + '\n')
    if args.historical:
        assert hashlib.sha256(source_disk.read_bytes()).hexdigest() == source_hash
    print(f'{len(summary)} cases, {len(summary) * 2} image comparisons, '
          f'{sum(x["historical_comparison"] for x in summary)} optimized DISPAK matches, '
          f'{sum(x["historical_matches"] is True for x in summary)} historical matches, '
          f'{sum(x["historical_matches"] is False for x in summary)} recorded historical differences')


if __name__ == '__main__':
    main()
