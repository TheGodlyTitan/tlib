# Offline scan recipes

Run from the repository root with the commands in progress.md. Output goes to stdout.

## Manifest

~~~
import ast as a, subprocess as sp
from pathlib import Path
from collections import Counter
roots = ['src/scrydex','tests']
def git(*args):
    return set(sp.check_output(['git','ls-files',*args,'--',*roots],text=True).splitlines())
tracked, extra = git(), git('--others','--exclude-standard')
disk = {p.as_posix() for root in roots for p in Path(root).rglob('*')
        if p.is_file() and '__pycache__' not in p.parts}
print('Tracked',len(tracked),'untracked',sorted(extra),'disk only',sorted(disk-tracked-extra),'missing',sorted(tracked-disk))
counts = Counter()
print('\n| Path | Phase | Lists / stars | Module declarations | Member candidates | Local LU |')
print('|---|---|---|---|---|---|')
def lu(n):
    return n.startswith('_') and not n.endswith('__') and n!='_'
def names(n):
    if isinstance(n,(a.Tuple,a.List)):
        return [x for y in n.elts for x in names(y)]
    return [n.id] if isinstance(n,a.Name) else []
class Scan(a.NodeVisitor):
    scope = 'module'
    def mark(self,n,k=''):
        if n=='__all__' and self.scope=='module': return
        if lu(n) and n.startswith('__'): counts['mangled candidates']+=1
        if self.scope=='module':
            if k=='type ' or lu(n) or n.isupper(): mod.add(k+n)
        elif self.scope=='class':
            if not n.startswith('__') or lu(n): mem.add(n)
        elif lu(n): local.add(n)
    def enter(self,node,scope):
        old=self.scope
        self.scope=scope
        self.generic_visit(node)
        self.scope=old
    def visit_ClassDef(self,node):
        if self.scope=='class': counts['nested class']+=1; mem.add('class '+node.name)
        self.mark(node.name,'class ')
        self.enter(node,'class')
    def visit_FunctionDef(self,node):
        async_ = isinstance(node,a.AsyncFunctionDef)
        counts[self.scope+(' async' if async_ else ' def')]+=1
        self.mark(node.name,'async ' if async_ else '')
        self.enter(node,'local')
    visit_AsyncFunctionDef=visit_FunctionDef
    def visit_TypeAlias(self,node):
        self.mark(node.name.id,'type ')
        counts['type aliases']+=1
    def visit_Assign(self,node):
        for t in node.targets: self.record(t,node.value)
        self.generic_visit(node)
    def visit_AnnAssign(self,node):
        self.record(node.target,node.value)
        self.generic_visit(node)
    def record(self,t,v):
        for n in names(t):
            if n=='__all__' and self.scope=='module':
                try: lists.append(str(len(a.literal_eval(v))))
                except (ValueError,TypeError): lists.append('dynamic')
            else: self.mark(n)
        if isinstance(t,a.Attribute) and a.unparse(t.value) in ('self','cls'):
            mem.add(t.attr)
    def visit_ImportFrom(self,node):
        for x in node.names:
            if x.name=='*': stars.add('.'*node.level+(node.module or ''))
            elif lu(x.asname or x.name): self.mark(x.asname or x.name,'import ')
    def visit_Import(self,node):
        for x in node.names:
            if lu(x.asname or x.name): self.mark(x.asname or x.name,'import ')
def fmt(ns): return ' '.join(sorted(ns)) or '-'
for f in sorted(disk):
    if not f.endswith('.py'): continue
    d=f.split('/')[2] if f.startswith('src/') else 'tests'
    phase=next(i for i,group in enumerate(['lib models config errors.py __about__.py','api account storage utils','events query','core clients images.py vision.py __init__.py','pokemon','gundam lorcana mtg one_piece riftbound','tests'],3) if d in group.split())
    mod,mem,local,stars,lists=set(),set(),set(),set(),[]
    Scan().visit(a.parse(Path(f).read_text(encoding='utf-8-sig')))
    counts['phase '+str(phase)]+=1
    counts['stars']+=len(stars)
    if not lists: counts['missing '+f.split('/')[0]]+=1
    private=sorted(filter(lu,mem))
    public=mem-set(private)
    summary=f'{len(public)} plain, {len(private)} LU'
    if private: summary+=' '+fmt(private)
    print(f'| `{f}` | {phase} | {",".join(lists) or "missing"} {fmt(stars)} | {fmt(mod)} | {summary} | {fmt(local)} |')
print('\nTotals',dict(sorted(counts.items())))
print('\n## Non-Python references\n')
for f in sorted(disk):
    if not f.endswith('.py'): print('-',f)
~~~

## Runtime and history

~~~
import ast, inspect, sys, subprocess, importlib, types
from pathlib import Path
from collections import defaultdict
import scrydex as s
old='5d0bc5a'
groups=defaultdict(list)
probe="""import importlib, sys, scrydex
m=importlib.import_module(sys.argv[1])
assert m is scrydex or getattr(scrydex,m.__name__.split('.')[-1]) is m
assert 'scrydex.vision' not in sys.modules
assert len(m.__all__)==len(set(m.__all__))
d={}
exec('from '+m.__name__+' import *',d)
assert set(d)-{'__builtins__'}==set(m.__all__)
for k in m.__all__: assert d[k] is getattr(m,k)
print(' '.join(sorted(m.__all__)))"""
mods=[s]+sorted([getattr(s,k) for k in s.__all__ if isinstance(getattr(s,k),types.ModuleType)],key=lambda m:m.__name__)
print('## Exact exports')
for m in mods:
    name=m.__name__
    keys=subprocess.check_output([sys.executable,'-c',probe,name],text=True).split()
    assert keys==sorted(m.__all__)
    for k in keys: groups[id(getattr(m,k))].append(name+'.'+k)
    print(f'\n### {name} ({len(keys)})\n\n`{" ".join(keys)}`\n')
    print('Incidental plain bindings:', ' '.join(sorted(k for k in vars(m) if not k.startswith('_') and k not in keys)) or 'none')
    path='src/'+name.replace('.','/')+'/__init__.py'
    for rev in [old,'db30089']:
        tree=ast.parse(subprocess.check_output(['git','show',rev+':'+path]))
        prev=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and ast.unparse(n.targets[0])=='__all__')
        print(f'\nFrom {rev} removed `{" ".join(sorted(set(prev)-set(keys))) or "-"}`, added `{" ".join(sorted(set(keys)-set(prev))) or "-"}`.')
print('\n## Equal by identity across paths\n')
for paths in groups.values():
    if len(paths)>1: print('-', ' = '.join(paths))
assert s.pokemon.Rarity is not s.lorcana.Rarity
assert s.pokemon.LegalityFormat is not s.lorcana.LegalityFormat
assert s.pokemon.LegalityStatus is s.lorcana.LegalityStatus is s.lib.LegalityStatus
assert s.pokemon.ProductCondition is s.one_piece.ProductCondition is s.lib.ProductCondition
assert s.__version__ is s.__about__.__version__
assert all(getattr(s,k) is getattr(s.errors,k) for k in s.errors.__all__)
print('\n## Public keyword index\n\n\x7e\x7e\x7e')
seen=defaultdict(list)
def record(label,obj):
    try: params=inspect.signature(obj).parameters.values()
    except (TypeError,ValueError): return
    keys=[('**' if p.kind==p.VAR_KEYWORD else '')+p.name for p in params if p.name not in ('self','cls') and p.kind in (p.POSITIONAL_OR_KEYWORD,p.KEYWORD_ONLY,p.VAR_KEYWORD)]
    if keys: seen[' '.join(keys)].append(label)
done=set()
for m in mods:
    for k in sorted(m.__all__):
        v=getattr(m,k)
        if id(v) in done: continue
        done.add(id(v))
        label=m.__name__+'.'+k
        if inspect.isfunction(v): record(label,v)
        if not inspect.isclass(v): continue
        if not hasattr(v,'__members__'): record(label,v)
        for key in dir(v):
            if key.startswith('_'): continue
            fn=getattr(v,key)
            if (inspect.ismethod(fn) or inspect.isfunction(fn)) and fn.__module__.startswith('scrydex'):
                record(label+'.'+key,fn)
for keys,labels in seen.items(): print(', '.join(labels),' -> ',keys)
print('\x7e\x7e\x7e\n\n## Representative signatures\n\n\x7e\x7e\x7e')
for path in 'Scrydex Scrydex.run Scrydex.event Scrydex.parse Scrydex.dispatch LocalScrydex ScrydexConfig.from_json pokemon.PokemonClient pokemon.PokemonClient.get_card pokemon.PokemonNamespace.get_card pokemon.PokemonNamespace.search_cards pokemon.PokemonNamespace.sync_catalog pokemon.PokemonNamespace.get_listings query.SearchResults.__aiter__ query.SearchResults.first query.SearchResults.to_list events.EventDispatcher.add StorageManager.clear'.split():
    v=s
    for k in path.split('.'): v=getattr(v,k)
    print(path,inspect.signature(v))
print('EVENT_NAMES',sorted(s.events.EVENT_NAMES))
print('\x7e\x7e\x7e')
~~~

## Static supplement

~~~
import ast, importlib, inspect, scrydex
from pathlib import Path
print('\n## Search parameter dictionaries and static aliases\n\n\x7e\x7e\x7e')
for p in sorted(Path('src/scrydex').rglob('*.py')):
    tree=ast.parse(p.read_bytes())
    for n in ast.walk(tree):
        if isinstance(n,ast.ClassDef) and any(ast.unparse(b)=='TypedDict' for b in n.bases):
            print(p.as_posix(),n.name,' '.join(sorted(t.target.id for t in n.body if isinstance(t,ast.AnnAssign))))
        if isinstance(n,ast.Assign) and isinstance(n.value,ast.Subscript) and ast.unparse(n.value.value) in ('Annotated','Callable','Literal','Union'):
            print(p.as_posix(),ast.unparse(n))
print('\x7e\x7e\x7e\n\n## Example imports by file\n\n\x7e\x7e\x7e')
for p in sorted(Path('examples').glob('*.py')):
    for n in ast.walk(ast.parse(p.read_bytes())):
        if isinstance(n,ast.ImportFrom) and (n.module or '').startswith('scrydex'):
            print(p.name,ast.unparse(n))
print('\x7e\x7e\x7e')
assert not hasattr(scrydex.Scrydex,'usage')
assert not hasattr(scrydex.pokemon,'CardSupertype')
print('\nAccount read',inspect.signature(scrydex.account.AccountNamespace.get_usage))
~~~

## Phase 1 reconciliation

~~~
import re, importlib, subprocess
from pathlib import Path
p=Path('.local/branches/naming-visability')
def read(name): return (p/name).read_text(encoding='utf-8-sig')
files=[x.as_posix() for root in ('src/scrydex','tests') for x in Path(root).rglob('*') if x.is_file() and '__pycache__' not in x.parts]
paths=re.findall(r'^\| `([^`]+\.py)` \| [3-9] \|',read('inventory.md'),re.M)
assert len(paths)==len(set(paths))==299
paths+=re.findall(r'^- ((?:src/scrydex|tests)/\S+)$',read('inventory.md'),re.M)
assert len(paths)==318 and sorted(paths)==sorted(files)==sorted(subprocess.check_output(['git','ls-files','--','src/scrydex','tests'],text=True).splitlines())
for name,n in [('unit',2012),('integration',3)]:
    ids=[x for x in read(name+'.txt').splitlines() if '::' in x]
    assert len(ids)==len(set(ids))==n and all(Path(x.split('::')[0]).is_file() for x in ids)
rows=re.findall(r'^- (scrydex[.a-z_]*) \((\d+)\) `([^`]+)`',read('prompts/phase-2.md'),re.M)
assert len({x[0] for x in rows})==9
for name,n,keys in rows:
    assert len(keys.split())==int(n) and keys.split()==sorted(importlib.import_module(name).__all__)
    assert '### '+name+' ('+n+')\n\n`'+keys+'`' in read('baseline.md')
for file in re.findall(r'tests/unit/[\w/]+\.py',read('prompts/phase-2.md')): assert Path(file).is_file()
print(len(paths),'paths, 2015 unique IDs,',sum(int(n) for _,n,_ in rows),'listed names in nine namespaces')
~~~
