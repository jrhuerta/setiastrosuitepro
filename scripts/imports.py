import ast, os, sys, json, collections
ROOT=sys.argv[1]; PKG="setiastro.saspro"
mods={}
for dp,dn,fn in os.walk(ROOT):
    if '__pycache__' in dp or '/translations' in dp: continue
    for f in fn:
        if not f.endswith('.py'): continue
        p=os.path.join(dp,f); rel=os.path.relpath(p,ROOT)[:-3].replace('/','.')
        if rel.endswith('__init__'): rel=rel[:-9] or '__init__'
        mods[rel]=p
res={}
for m,p in mods.items():
    src=open(p,encoding='utf-8',errors='ignore').read()
    try: t=ast.parse(src)
    except Exception as e: print('ERR',m,e); continue
    top=set(); lazy=set(); qt_top=False; qt_any=False
    classes=[]; funcs=0
    for node in t.body:
        if isinstance(node,ast.ClassDef):
            bases=[ast.unparse(b) for b in node.bases]; classes.append((node.name,bases,node.end_lineno-node.lineno+1))
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)): funcs+=1
    def names(n):
        out=[]
        if isinstance(n,ast.Import): out=[a.name for a in n.names]
        elif isinstance(n,ast.ImportFrom):
            if n.level: 
                base=m.split('.'); base=base[:len(base)-n.level+ (0 if p.endswith('__init__.py') else 0)]
                b='.'.join(m.split('.')[:-n.level]) if not p.endswith('__init__.py') else '.'.join(m.split('.')[:len(m.split('.'))-n.level+1])
                mod=(b+'.' if b else '')+(n.module or '')
                out=[PKG+'.'+mod.strip('.')]+[PKG+'.'+(mod.strip('.')+'.' if mod.strip('.') else '')+a.name for a in n.names]
            else:
                out=[n.module or '']+[(n.module or '')+'.'+a.name for a in n.names]
        return out
    toplevel_ids=set(id(n) for n in ast.walk(t) )
    # top-level: module body incl. try/if blocks not inside def/class
    def walk_top(body):
        for n in body:
            if isinstance(n,(ast.Import,ast.ImportFrom)): yield n
            elif isinstance(n,(ast.Try,ast.If,ast.With)):
                for attr in ('body','orelse','finalbody','handlers'):
                    for sub in getattr(n,attr,[]) or []:
                        if isinstance(sub,ast.ExceptHandler): yield from walk_top(sub.body)
                        else: yield from walk_top([sub])
    topnodes=list(walk_top(t.body)); topids={id(n) for n in topnodes}
    for n in ast.walk(t):
        if isinstance(n,(ast.Import,ast.ImportFrom)):
            ns=names(n)
            isqt=any(x.startswith(('PyQt6','PyQt5','PySide')) for x in ns)
            if isqt: qt_any=True
            if id(n) in topids:
                if isqt: qt_top=True
                top.update(ns)
            else: lazy.update(ns)
    def internal(s):
        r=set()
        for x in s:
            if x.startswith(PKG+'.'):
                x=x[len(PKG)+1:]
                parts=x.split('.')
                for k in range(len(parts),0,-1):
                    c='.'.join(parts[:k])
                    if c in mods: r.add(c); break
        r.discard(m); return sorted(r)
    ext=sorted({x.split('.')[0] for x in top|lazy if x and not x.startswith('setiastro')})
    res[m]=dict(lines=src.count('\n'),qt_top=qt_top,qt_any=qt_any,top=internal(top),lazy=internal(lazy),ext=ext,classes=classes,funcs=funcs)
json.dump(res,open(sys.argv[2],'w'),indent=1)
