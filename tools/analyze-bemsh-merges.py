#!/usr/bin/env python3
"""Find external register bases and assess contiguous BEMSH module merges."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
import hashlib
from pathlib import Path
from types import SimpleNamespace
import runpy
import re

ROOT = Path(__file__).resolve().parents[1]
META = {'СТАРТ', 'М', 'Б', 'ЭКВ', 'ЭКВИВ', 'ВХОДН', 'ВНЕШ', 'ВНЕШН', 'ВНЕШД', 'ФИНИШ'}


def parse(line):
    if not line.strip() or line.startswith('*'):
        return '', '', ''
    p = line.split(None, 2)
    if line[0].isspace():
        return '', p[0], ' '.join(p[1:])
    return p[0], p[1], p[2] if len(p)>2 else ''


def inventory():
    spec = json.loads((ROOT/'bemsh/modules.json').read_text())
    modules = [m for m in spec['modules'] if not m['archive']]
    by_name = {m['name']: m for m in modules}
    dependencies, imports, rows, loads = defaultdict(set), {}, [], []
    for m in modules:
        name = m['name']
        lines = (ROOT/'bemsh'/m['file']).read_text().splitlines()
        imp = {}
        for line in lines:
            label, op, operand = parse(line)
            if op != 'ВНЕШ':
                continue
            for token in re.findall(r'\([^)]*\)|[^,]+', operand):
                if token.startswith('('):
                    local, entry = token[1:-1].split(',')
                else:
                    local = entry = token.strip()
                owner = by_name[label]
                address = int(entry[1:], 8) if entry else int(owner['first'], 8)
                imp[local] = label, address
        imports[name] = imp
        for number, line in enumerate(lines, 1):
            _, op, operand = parse(line)
            if not op or op in META:
                continue
            dependencies[name].update(imp[token][1] for token in re.findall(r'\b\w+\b', operand)
                                      if token in imp)
            match = re.fullmatch(r'(\w+)-(\w+)\(М([0-7]+)\)', operand)
            if match and match[2] in imp:
                target, base, reg = match.groups()
                owner, address = imp[base]
                target_address = (imp[target][1] if target in imp else
                                  int(target[1:], 8) if re.fullmatch(r'A[0-7]{5}', target) else None)
                rows.append(dict(module=name, file='bemsh/'+m['file'], line=number, op=op,
                                 target=target, base=base, register=reg, owner=owner,
                                 base_address=f'{address:05o}',
                                 target_address=f'{target_address:05o}' if target_address is not None else '',
                                 source=line.strip()))
            load = re.fullmatch(r'(\w+)\(М([0-7]+)\)', operand)
            if op == 'УИА' and load and load[1] in imp:
                owner, address = imp[load[1]]
                loads.append(dict(module=name, file='bemsh/'+m['file'], line=number,
                                  symbol=load[1], register=load[2], owner=owner,
                                  address=f'{address:05o}'))
    # The separately built Monitor bridge is a real external client.
    monitor = json.loads((ROOT/'bemsh/dubna/modules.json').read_text())
    bridge = next(m for m in monitor['modules'] if m['name']=='PBRIDG')
    for line in (ROOT/'bemsh/dubna'/bridge['file']).read_text().splitlines():
        _, op, operand = parse(line)
        if op == 'ВНЕШ':
            for entry in re.findall(r'\bA[0-7]{5}\b', operand):
                dependencies['PBRIDG'].add(int(entry[1:], 8))
    return modules, dependencies, rows, loads


def assess(modules, dependencies, names):
    selected = [m for m in modules if m['name'] in names]
    first, end = int(selected[0]['first'], 8), int(selected[-1]['end'], 8)
    required = set().union(*(refs for owner, refs in dependencies.items() if owner not in names))
    required = sorted(a for a in required if first <= a < end and a != first)
    preserved = {int(a[1:], 8) for m in selected for a in m['exports']}
    # Every old implicit module entry except the first becomes an explicit entry.
    preserved.update(int(m['first'], 8) for m in selected[1:])
    return dict(modules=[m['name'] for m in selected], first=f'{first:05o}', end=f'{end:05o}',
                words=end-first, required_entries=[f'A{a:05o}' for a in required],
                required_count=len(required), preserved_count=len(preserved-{first}),
                fits_entries=len(required)<=19)


def analyze():
    modules, dependencies, rows, loads = inventory()
    positions = {m['name']: i for i,m in enumerate(modules)}
    edges = Counter((r['module'],r['owner']) for r in rows)
    candidates = {}
    for source, owner in edges:
        lo, hi = sorted((positions[source],positions[owner]))
        names = {m['name'] for m in modules[lo:hi+1]}
        key = tuple(m['name'] for m in modules[lo:hi+1])
        if key not in candidates:
            candidate = assess(modules, dependencies, names)
            candidate['removed_base_uses'] = sum(n for (a,b),n in edges.items() if a in names and b in names)
            candidates[key] = candidate
    if {'PRUN1', 'PRUN2', 'RUN202'} <= set(positions):
        names = {'PRUN1', 'PRUN2', 'RUN202'}
        candidate = assess(modules, dependencies, names)
        candidate['removed_base_uses'] = sum(n for (a,b),n in edges.items() if a in names and b in names)
        candidates[tuple(candidate['modules'])] = candidate
    return modules, dependencies, rows, loads, list(candidates.values())


def probe(directory):
    """Assemble and link the two recommended merges in a private library."""
    directory = directory.resolve()
    bemsh = runpy.run_path(str(ROOT/'tools/bemsh-poplan.py'))
    spec = json.loads((ROOT/'bemsh/modules.json').read_text())
    groups = [{'PRUN1', 'PRUN2', 'RUN202'}, {'PCMP3', 'PDATA2'}]
    units = []
    for module in spec['modules']:
        group = next((g for g in groups if module['name'] in g), None)
        if group and any(unit[0] in group for unit in units):
            continue
        members = [m for m in spec['modules'] if m['name'] in group] if group else [module]
        units.append((module['name'], module['file'][:-3], int(module['first'], 8),
                      int(members[-1]['end'], 8), module['purpose']))
    data = bemsh['image'](ROOT/'build/poplan.bin')
    halves, _, _ = bemsh['read_listing'](ROOT/'build/poplan.lst', data)
    owners = {a: name for name, _, first, end, _ in units
              if 0o1000 <= first < 0o33064 for a in range(first, end)}
    based = bemsh['based_branches'](data, halves, units)
    exported = defaultdict(set)
    for slot, op in halves.items():
        if slot//2 not in owners:
            continue
        half = data[slot//2] >> 24 if slot % 2 == 0 else data[slot//2] & 0xffffff
        line = bemsh['instruction'](half, op, slot % 2, based.get(slot))
        for token in re.findall(r'A([0-7]{5})', line):
            target = int(token, 8)
            if target in owners and owners[target] != owners[slot//2]:
                exported[owners[target]].add(target)
    for address in bemsh['MONITOR_REFERENCES']:
        exported[owners[address]].add(address)
    # Keep the interfaces of all untouched modules. Only merged modules
    # lose entry declarations that became internal to their combined body.
    merged = set().union(*groups)
    for module in spec['modules']:
        if module['name'] not in merged and not module['archive']:
            exported[module['name']].update(int(name[1:], 8) for name in module['exports'])
    for name, _, first, _, _ in units:
        if first not in owners:
            continue
        exported[name].discard(first)
        if len(exported[name]) > 19:
            raise ValueError(f'{name}: {len(exported[name])} explicit entries')
    # Temporarily replace the partitioner only in this isolated module namespace.
    # Recover still renders decoded image fields and native external references.
    bemsh['recover'].__globals__['linked_units'] = lambda *_: (units, owners, exported)
    args = SimpleNamespace(image=ROOT/'build/poplan.bin', listing=ROOT/'build/poplan.lst',
                           sources=directory/'sources', directory=directory/'build')
    bemsh['recover'](args)
    # Historical BEMSH and Monitor assemble and resolve the whole library.
    bemsh['build'](args)


def probe_boundary(directory):
    """Assemble the two modules after moving their cut from 02750 to 02745."""
    directory=directory.resolve()
    b=runpy.run_path(str(ROOT/'tools/bemsh-poplan.py'));d=b['image'](ROOT/'build/poplan.bin');h,_,_=b['read_listing'](ROOT/'build/poplan.lst',d)
    spec=json.loads((ROOT/'bemsh/modules.json').read_text());units=[]
    for m in spec['modules']:
        first,end=int(m['first'],8),int(m['end'],8)
        if m['name']=='DICT04':end=0o2745
        if m['name']=='PCALL':first=0o2745
        units.append((m['name'],m['file'][:-3],first,end,m['purpose']))
    owners={a:n for n,_,first,end,_ in units if 0o1000<=first<0o33064 for a in range(first,end)}
    based=b['based_branches'](d,h,units);exports=defaultdict(set)
    for slot,op in h.items():
        if slot//2 not in owners:continue
        raw=d[slot//2]>>24 if slot%2==0 else d[slot//2]&0xffffff
        for token in re.findall(r'A([0-7]{5})',b['instruction'](raw,op,slot%2,based.get(slot))):
            a=int(token,8)
            if a in owners and owners[a]!=owners[slot//2]:exports[owners[a]].add(a)
    for a in b['MONITOR_REFERENCES']:exports[owners[a]].add(a)
    for n,_,first,end,_ in units:
        exports[n].discard(first)
        if n in ['DICT04','PCALL']:print(n,f'{first:05o}..{end-1:05o}',len(exports[n]),sorted(f'{x:05o}' for x in exports[n]))
        assert len(exports[n])<=19,(n,len(exports[n]))
    # Assemble only the two changed standard arrays to validate this proposed cut.
    b['recover'].__globals__['linked_units']=lambda *_:(units,owners,exports)
    b['recover'](SimpleNamespace(image=ROOT/'build/poplan.bin',listing=ROOT/'build/poplan.lst',sources=directory/'sources'))
    s=b['HOST']['Session'](directory/'assembly');s.volumes.update(b['HOST']['source_volumes'](['2099']));s.initial_hashes['2099']=b['HOST']['sha'](s.volumes['2099']);s.empty_perso()
    for name,file in [('DICT04','dictionary-04.be'),('PCALL','calls.be')]:
        source=(directory/'sources'/file).read_text()
        output=s.captured_job(name,'*name CUTPROBE\n'+b['block'](source)+b['HOST']['END_JOB'],writable=True)
        folded=output.translate(b['LATIN']);counts=re.findall(r'ЧИСЛО ОШИБОК\s*=\s*([0-9]+)'.translate(b['LATIN']),folded)
        print(name,counts);assert counts==['0000']
    s.check_sources()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--boundary-probe',type=Path,help='assemble the 02745 boundary experiment here')
    parser.add_argument('--probe',type=Path,help='build experimental merged sources/library here')
    parser.add_argument('--directory',type=Path,default=ROOT/'docs/reports')
    args=parser.parse_args()
    modules, dependencies, rows, loads, candidates = analyze()
    args.directory.mkdir(parents=True,exist_ok=True)
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in [ROOT/'bemsh/modules.json']+[ROOT/'bemsh'/m['file'] for m in modules]}
    payload=dict(source_hashes=hashes,modules=modules, dependencies={k:[f'{a:05o}' for a in sorted(v)] for k,v in dependencies.items()},
                 external_bases=rows, external_loads=loads, candidates=candidates)
    (args.directory/'bemsh-external-bases.json').write_text(json.dumps(payload,indent=2,ensure_ascii=False)+'\n')
    with (args.directory/'bemsh-external-bases.tsv').open('w') as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]),delimiter='\t',lineterminator='\n')
        writer.writeheader();writer.writerows(rows)
    print('External based operands:',len(rows),'groups:',len({(r['module'],r['owner'],r['base']) for r in rows}))
    for c in sorted(candidates,key=lambda c:(not c['fits_entries'],len(c['modules']),c['required_count'])):
        print(','.join(c['modules']),c['words'],'words;',c['required_count'],'required entries;',
              c['preserved_count'],'preserving all; resolves',c['removed_base_uses'])

    if args.probe:
        probe(args.probe)
    if args.boundary_probe:
        probe_boundary(args.boundary_probe)


if __name__=='__main__':
    main()
