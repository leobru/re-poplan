#!/usr/bin/env python3
"""Build and run POPLAN's PROGRAM/PERSO under historical Monitor Dubna."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BUILD = ROOT / 'build/dubna'
SOURCE_SHA256 = '98307635094cc68ed6e4a6e733de3fd5c32d363dfeb2b6ee179ed131f5d88ef9'
STACK_CLOSURES_SHA256 = 'ec362508fdedfb3ecc7ae1c7122359859075c3ee85fe8824a0dbb40a23ef1c07'
MONITOR_SHA256 = '45064bd16bd5c40d0f53285c2e517bd529d238d3ea4214eba66feee212535110'
TEXT = ' .БЦДФГИ()*ЙЛЯЖ/0123456789Ь,П-+ЫЗABCDEFGHIJKLMNOPQRSTUVWXYZШЭЩЧЮ'
MASK = (1 << 48) - 1
LATIN = str.maketrans(dict(zip('АВСЕНКМОРТХУ', 'ABCEHKMOPTXY')))
END_JOB = '*end file\n``````\nеконец\n'


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def words(blob: bytes) -> list[int]:
    if len(blob) % 6:
        raise ValueError('incomplete BESM word')
    return [int.from_bytes(blob[i:i+6], 'big') for i in range(0, len(blob), 6)]


def search_dirs() -> list[Path]:
    result = []
    for directory in [os.environ.get('BESM6_DISK_DIR', str(Path.home() / '.besm6')),
                      *os.environ.get('BESM6_PATH', '').split(':'), '/usr/local/share/besm6']:
        if directory and Path(directory) not in result:
            result.append(Path(directory).resolve())
    return result


def source_volumes(names=('2048', '2148')) -> dict[str, Path]:
    result = {}
    for name in names:
        for directory in search_dirs():
            if (directory / name).is_file():
                result[name] = (directory / name).resolve()
                break
        else:
            raise ValueError(f'volume {name} not found in BESM6_PATH/BESM6_DISK_DIR')
    return result


class Session:
    def __init__(self, directory: Path):
        self.directory = directory.resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.home = self.directory / 'home'
        self.disks = self.home / '.besm6'
        self.disks.mkdir(parents=True, exist_ok=True)
        self.volumes = source_volumes()
        self.initial_hashes = {name: sha(path) for name, path in self.volumes.items()}
        self.env = dict(os.environ)
        self.env.update(POPLAN_DISPAK_HOME=str(self.home),
                        BESM6_DISK_DIR=str(self.volumes['2148'].parent),
                        BESM6_PATH=':'.join(map(str, [self.disks, *search_dirs()])))
        self.disk_env = dict(self.env, HOME=str(self.home))

    def empty_perso(self):
        path = self.disks / '3776'
        if path.is_symlink() or any(path.exists() and path.samefile(p)
                                   for p in self.volumes.values()):
            raise ValueError('private PERSO volume aliases a source volume')
        path.write_bytes(b'')

    def disk(self, *args: str):
        result = subprocess.run([os.environ.get('BESMTOOL', 'besmtool'), *args],
                                env=self.disk_env, cwd=ROOT, text=True,
                                capture_output=True, timeout=60)
        if result.returncode:
            raise RuntimeError(result.stderr or result.stdout)

    def install(self, library: Path):
        self.empty_perso()
        self.disk('write', '3776', '--start=0', f'--from-file={library.resolve()}')

    def check_sources(self):
        for name, path in self.volumes.items():
            if sha(path) != self.initial_hashes[name]:
                raise RuntimeError(f'source volume {name} was modified')

    def deck(self, body: str, tele: bool = False, writable: bool = False) -> str:
        macros = '44(2099)' if '2099' in self.volumes else ''
        header = ('user 419900зс5^\n'
                  f'dis 41(2048)42(2148)57(2157-wr){macros}67(3776{"-wr" if writable else ""})^\n')
        return header + ('tele^\n' if tele else '') + 'eeв1а3\n' + body

    def command(self, deck: Path, listing: Path | None = None,
                trace: bool = False) -> list[str]:
        command = [str(ROOT / 'tools/run-dispak.sh')]
        if listing:
            listing.parent.mkdir(parents=True, exist_ok=True)
            # DISPAK's -o redirects its E64 printer only with -x. The monitor,
            # assembler, linker and READ* still execute their BESM code.
            command += ['-x', '-p', '-o', str(listing.resolve())]
        if trace:
            command += ['-t', '-t']
        return command + [str(deck.resolve())]

    def captured_job(self, name: str, body: str, *, tele: bool = False,
                     writable: bool = False, terminal: str = '', trace: bool = False,
                     printer: bool = False, timeout: int = 90):
        path = self.directory / (name + '.b6')
        path.write_text(self.deck(body, tele, writable))
        with (self.directory / (name + '.out')).open('w') as out, \
                (self.directory / (name + '.trace')).open('w') as err:
            command = self.command(path, trace=trace)
            if printer:
                command.insert(1, '-p')
            result = subprocess.run(command, input=terminal,
                                    text=True, stdout=out, stderr=err, env=self.env,
                                    cwd=ROOT, timeout=timeout)
        if result.returncode:
            raise RuntimeError(f'{name}: DISPAK failed ({result.returncode})')
        return (self.directory / (name + '.out')).read_text(encoding='utf-8-sig')


def check_monitor(text: str):
    if 'М О Н И Т О Р-8 0  (3.7)' not in text:
        raise ValueError('this adapter requires the verified MONITOR-80 3.7 resident')
    folded = text.translate(LATIN)
    if any(s.translate(LATIN) in folded for s in ['ОШИБКА', 'ОТСУТСТВУЕТ', 'ДЛИННЫЙ АДРЕС',
                                               'АВОСТ', 'НЕВЕРНАЯ ДЛИНА',
                                               'ПЕРЕПОЛНЕНИЕ КАТАЛОГА', 'ERROR IN STANDART ARRAY']):
        raise ValueError('monitor/assembler diagnostic; inspect the saved listing')
    if 'КОНЕЦ ЗАДАЧИ' not in text:
        raise ValueError('monitor job did not complete normally')


def sources(image: list[int], resident_end: int = 0o33064) -> tuple[str, str]:
    program = (' PROGRAM:,NAME,\n PLSTART:,SUBP,\n POPLAN:,SUBP,\n'
               ' ,UJ,PLSTART\n ,XTA,1074B\n'
               f' ,OCT,{image[0o1001]:016o}\n'
               ' 7,VTM,1200B\n 13,VJM,POPLAN\n 14,VTM,4600B\n ,UJ,3014B\n ,END,\n')
    poplan = ' POPLAN:,NAME,\n READ*:,SUBP,\n STOP*:,SUBP,\n MONCARD*:,LC,25\n'
    for address in range(0o1004, resident_end):
        # The language's normal farewell returns through the active monitor.
        poplan += (' ,UJ,PLEXIT\n ,UTC,\n' if address == 0o20723
                   else f' ,OCT,{image[address]:016o}\n')
    bridge = (ROOT / 'src/dubna-runtime.madlen').read_text()
    save, restore = [], []
    for r in range(1, 16):
        save += [f' ,ITA,{r}', f' ,UTC,REGS+{r-1}', ' ,ATX,']
        restore += [f' ,UTC,REGS+{r-1}', ' ,XTA,', f' ,ATI,{r}']
    bridge = bridge.replace('@SAVE_REGISTERS@', '\n'.join(save))
    bridge = bridge.replace('@RESTORE_REGISTERS@', '\n'.join(restore))
    return program, poplan + bridge


def catalog(blob: bytes) -> list[dict]:
    data = words(blob)
    modules = []
    for i in range(2, min(len(data)-1, 1024), 2):
        name, descriptor = data[i:i+2]
        if name == 0 and descriptor == MASK:
            return modules
        if not name:
            raise ValueError('invalid PERSO catalog')
        text = ''.join(TEXT[(name >> s) & 63] for s in range(42, -1, -6)).rstrip()
        if descriptor >> 15:
            start = (((descriptor >> 30) & 0o3777) - 0o1040) * 1024
            start += ((descriptor >> 41) & 31) * 32
            if not 0 <= start < len(data)-3:
                raise ValueError('PERSO object outside the image')
            a, b, c = data[start:start+3]
            count = c & 0o77777
            modules.append(dict(name=text, start=start, code=data[start+3:start+3+count],
                                constants=c >> 30, entries={}))
        elif modules:
            modules[-1]['entries'][text] = descriptor
        else:
            raise ValueError('PERSO entry without an owner')
    raise ValueError('unterminated PERSO catalog')


CONTROL = ''' PROGRAM:,NAME,
 READ*:,SUBP,
 PRINT8:,SUBP,
 STOP*:,SUBP,
 14,VTM,BUFFER
 ,ITA,14
 ,CALL,READ*
 14,VTM,BUFFER
 ,ITS,14
 14,UTM,13
 ,ITS,14
 ,XTS,
 ,CALL,PRINT8
 ,CALL,STOP*
 BUFFER:,BSS,25
 ,END,
'''


def loaded_memory(trace: Path, entry: int) -> list[int | None]:
    """Read actual loader stores before POPLAN starts, including E70/E75.

    Madlen rewrites even OCT operands into its standard relocation format;
    comparing the serialized command array with an executable is invalid.
    DISPAK's instruction trace prints already modified operands, so the E75
    address needs only the displayed register addend (no UTC simulation).
    """
    memory = [None] * 0o100000
    pages = {}
    store = re.compile(r'^       ([0-7]{5}): store ([0-7]{16})')
    io = re.compile(r'^[0-7]{5}: \*(70|75)\s+([^=]*?)\s*\(=([0-7]{16})\) '
                    r'acc=([0-7]{16})(?: r\[[0-7]+\]=([0-7]{5}))?')
    boundary = f'01000: uj  {entry:o} '
    with trace.open() as lines:
        for line in lines:
            if line.startswith(boundary):
                break
            if match := store.match(line):
                memory[int(match[1], 8)] = int(match[2], 8)
            elif match := io.match(line):
                offset = match[2].split('(')[0].strip()
                address = ((int(offset, 8) if offset else 0) + int(match[5] or '0', 8)) & 0o77777
                if match[1] == '75':
                    memory[address] = int(match[4], 8)
                    continue
                # The loader swaps pages while resolving its imports. Follow
                # recorded E70 transfers as well as explicit stores. Reads of
                # external/unobserved pages remain unknown, never guessed zero.
                control = int(match[3], 8)
                page = ((control >> 30) & 0o37) * 1024
                key = ((control >> 12) & 0o77, control & 0o7777)
                sector = bool(control & (1 << 47))
                first, count = 0, 1024
                if sector:
                    first, count = ((control >> 24) & 3) * 256, 256
                    disk_sector = (control >> 6) & 3
                    if control & (1 << 35):
                        key = (key[0], (control & 0o177) >> 2)
                        disk_sector = control & 3
                else:
                    disk_sector = 0
                if control & (1 << 39):
                    saved = pages.get(key, [None] * 1024)
                    memory[page+first:page+first+count] = saved[disk_sector*256:disk_sector*256+count]
                else:
                    saved = pages.setdefault(key, [None] * 1024)
                    saved[disk_sector*256:disk_sector*256+count] = memory[page+first:page+first+count]
        else:
            raise ValueError('PROGRAM entry missing from the loader trace')
    return memory


def audit_load(trace: Path, image: list[int], entries: dict[str, int],
               resident_end: int = 0o33064, *, monitor_bridge: bool = True) -> dict:
    """Compare the actual native loader result with the reference words."""
    entry = entries['PLSTART'] if monitor_bridge else (image[0o1000] >> 24) & 0o77777
    memory = loaded_memory(trace, entry)
    expected = image[0o1000:resident_end].copy()
    if monitor_bridge:
        # UJ PLSTART / XTA 1074; UJ PLXEXIT / UTC 0.
        expected[0] = ((0o30 << 15 | entries['PLSTART']) << 24) | (image[0o1000] & 0o77777777)
        expected[0o20723-0o1000] = ((0o30 << 15 | entries['PLXEXIT']) << 24) | (0o22 << 15)
    for address, word in enumerate(expected, 0o1000):
        if memory[address] != word:
            raise ValueError(f'loaded interpreter differs at {address:05o}')
    return dict(first='01000', end=f'{resident_end:05o}', words=len(expected),
                changed_words=['01000', '20723'] if monitor_bridge else [],
                sha256=hashlib.sha256(b''.join(w.to_bytes(6, 'big') for w in expected)).hexdigest())


def build(args):
    variant = 'stack-closures' if args.stack_closures else 'original'
    default_image = ROOT / ('build/poplan-stack-closures.bin' if args.stack_closures
                            else 'build/poplan.bin')
    image_path = (args.image or default_image).resolve()
    expected_hash = STACK_CLOSURES_SHA256 if args.stack_closures else SOURCE_SHA256
    if sha(image_path) != expected_hash:
        raise ValueError(f'the reviewed {variant} POPLAN image is required')
    resident_end = 0o33525 if args.stack_closures else 0o33064
    default_directory = ROOT / 'build/dubna-stack-closures' if args.stack_closures else DEFAULT_BUILD
    directory = (args.directory or default_directory).resolve()
    session = Session(directory)
    if session.initial_hashes['2048'] != MONITOR_SHA256:
        raise ValueError('unverified monitor volume: this adapter was validated with '
                         'the reviewed MONITOR-80 3.7 volume 2048')
    session.empty_perso()
    image = words(image_path.read_bytes())
    (directory / 'control.madlen').write_text(CONTROL)
    control = session.captured_job('control', '*name CONTROL\n*assem\n' + CONTROL +
                                   '*execute\nCONTROL CARD\n' + END_JOB)
    check_monitor(control)
    if 'CONTROL CARD' not in control.translate(LATIN):
        raise ValueError('resident READ*/PRINT8 control failed')
    program, poplan = sources(image, resident_end)
    (directory / 'program.madlen').write_text(program)
    (directory / 'poplan.madlen').write_text(poplan)
    listing = session.captured_job('library', '*name POPLIB\n*call ficmemory\n*no list\n*assem\n'
                                   + program + poplan + '*to perso:670000\n' + END_JOB,
                                   writable=True)
    check_monitor(listing)
    match = re.search(r'ДЛИНА LIBRARY\s+([0-7]+)\s+ЗОН'.translate(LATIN), listing.translate(LATIN))
    if not match:
        raise ValueError('PERSO length missing from monitor listing')
    library = directory / 'poplan.perso.bin'
    library.unlink(missing_ok=True)  # besmtool dump does not truncate an old file
    session.disk('dump', '3776', '--start=0', f'--length={match[1]}', f'--to-file={library}')
    modules = {module['name']: module for module in catalog(library.read_bytes())}
    if set(modules) != {'PROGRAM', 'POPLAN'}:
        raise ValueError(f'unexpected PERSO modules: {list(modules)}')
    if len(modules['PROGRAM']['code']) != 4:
        raise ValueError('PROGRAM must occupy exactly 01000..01003')
    for name in ['PLSTART', 'PLREAD', 'PLXEXIT']:
        if name not in modules['POPLAN']['entries']:
            raise ValueError(f'missing bridge entry {name}')
    entries = {name: 0o1004 + offset for name, offset in modules['POPLAN']['entries'].items()}
    smoke = session.captured_job('load-audit', '*name POPLAN\n*perso:670000\n'
                                 '*call ficmemory:64000\n*execute\n2+2=>\n' + END_JOB,
                                 trace=True)
    check_monitor(smoke)
    if not re.search(r'\*\*\s+4\s*$', smoke, re.MULTILINE):
        raise ValueError('assembled PROGRAM failed the batch arithmetic smoke test')
    audit = audit_load(directory / 'load-audit.trace', image, entries, resident_end)
    free = re.search(r'СВОБОД\s+([0-7]+)', smoke)
    if not free:
        raise ValueError('loader free-memory boundary missing')
    manifest = dict(source_sha256=expected_hash, reference_sha256=SOURCE_SHA256,
                    variant=variant, resident_end=f'{resident_end:05o}',
                    library_sha256=sha(library),
                    monitor='MONITOR-80 3.7 / 25.09.84', source_volumes=session.initial_hashes,
                    program='01000', poplan='01004', original_end='33064',
                    changed_body_words=['20723'],
                    entries={name: f'{address:05o}' for name, address in entries.items()},
                    loaded_audit=audit,
                    first_free=free[1],
                    reserved_extra_words=int(free[1], 8)-resident_end,
                    total_extra_words=int(free[1], 8)-0o33064,
                    modules={name: dict(code_words=len(module['code']),
                                       constants=module['constants'])
                             for name, module in modules.items()})
    (directory / 'poplan.perso.json').write_text(json.dumps(manifest, indent=2) + '\n')
    session.check_sources()
    print(f'Built {library}: PROGRAM 01000, POPLAN 01004, '
          f'PLSTART {manifest["entries"]["PLSTART"]}; {variant} image verified')


def card_source(path: Path) -> str:
    text = path.read_text(encoding='utf-8-sig').expandtabs(8)
    for number, line in enumerate(text.splitlines(), 1):
        if len(line) > 80:
            raise ValueError(f'{path}:{number}: card exceeds 80 columns')
        if line.upper().startswith(('*END FILE', '*NAME')) or line == '``````':
            raise ValueError(f'{path}:{number}: monitor control card in POPLAN source')
    return text + ('' if not text or text.endswith('\n') else '\n')


def run(args):
    library = args.library.resolve()
    if not library.is_file():
        raise ValueError('PERSO not built; run make dubna-library')
    manifest = json.loads(library.with_suffix('.json').read_text())
    if sha(library) != manifest['library_sha256']:
        raise ValueError('PERSO image differs from its build manifest')
    source = card_source(args.source)
    if args.session_dir:
        directory = args.session_dir.resolve()
    else:
        parent = ROOT / 'artifacts/dubna'
        parent.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(prefix='session-', dir=parent))
    session = Session(directory)
    if (session.initial_hashes['2048'] != MONITOR_SHA256 or
            session.initial_hashes['2048'] != manifest['source_volumes']['2048']):
        raise ValueError('monitor volume differs from the validated build')
    session.install(library)
    listing = args.listing.resolve() if args.listing else (
        directory / 'printer.txt' if args.tele else None)
    protected = [args.source.resolve(), library, library.with_suffix('.json'),
                 *session.volumes.values()]
    if listing and any(listing == path or (listing.exists() and listing.samefile(path))
                       for path in protected):
        raise ValueError('listing must not overwrite an input file')
    deck = directory / 'job.b6'
    main = '*main ' + manifest['main'] + '\n' if manifest.get('main') else ''
    deck.write_text(session.deck('*name POPLAN\n*perso:670000\n'
                                + main + '*call ficmemory:64000\n*execute\n' + source + END_JOB,
                                tele=args.tele))
    settings = dict(tele=args.tele, source=str(args.source.resolve()),
                    variant=manifest.get('variant', 'original'),
                    library_sha256=manifest['library_sha256'],
                    printer=str(listing) if listing else 'stdout')
    (directory / 'session.json').write_text(json.dumps(settings, indent=2) + '\n')
    if args.tele and not args.listing:
        print(f'POPLAN: printer listing: {listing}', file=sys.stderr)
    with (directory / 'dispak.stderr').open('w') as err:
        result = subprocess.run(session.command(deck, listing, args.trace),
                                stdin=None if args.tele else subprocess.DEVNULL,
                                stderr=err, env=session.env, cwd=ROOT)
    session.check_sources()
    if result.returncode:
        print((directory / 'dispak.stderr').read_text(), file=sys.stderr)
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    builder = commands.add_parser('build')
    builder.add_argument('--image', type=Path)
    builder.add_argument('--directory', type=Path)
    builder.add_argument('--stack-closures', action='store_true',
                         help='build the separate experimental closure/stack variant')
    runner = commands.add_parser('run')
    runner.add_argument('--tele', action='store_true')
    runner.add_argument('--listing', type=Path)
    runner.add_argument('--session-dir', type=Path)
    runner.add_argument('--trace', action='store_true')
    runner.add_argument('--library', type=Path, default=DEFAULT_BUILD / 'poplan.perso.bin')
    runner.add_argument('source', type=Path)
    args = parser.parse_args()
    try:
        return build(args) if args.command == 'build' else run(args)
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(f'poplan-dubna: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
