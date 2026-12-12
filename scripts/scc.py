import json,sys
sys.setrecursionlimit(100000)
for f in sys.argv[1:]:
    d=json.load(open(f))
    L=sum(v['lines'] for v in d.values())
    qt=sum(v['lines'] for v in d.values() if v['qt_any'])
    def scc(edges):
        idx={};low={};st=[];on=set();out=[];i=[0]
        def sc(v):
            idx[v]=low[v]=i[0];i[0]+=1;st.append(v);on.add(v)
            for w in edges(v):
                if w not in d: continue
                if w not in idx: sc(w);low[v]=min(low[v],low[w])
                elif w in on: low[v]=min(low[v],idx[w])
            if low[v]==idx[v]:
                c=[]
                while True:
                    w=st.pop();on.discard(w);c.append(w)
                    if w==v:break
                out.append(c)
        for v in d:
            if v not in idx: sc(v)
        return max(out,key=len)
    big=scc(lambda v:set(d[v]['top'])|set(d[v]['lazy']))
    bigtop=scc(lambda v:d[v]['top'])
    te=sum(len(v['top']) for v in d.values()); le=sum(len(set(v['lazy'])-set(v['top'])) for v in d.values())
    print(f, 'mods',len(d),'lines',L,'qt%',round(100*qt/L,1),'qtfree',L-qt,'scc',len(big),sum(d[m]['lines'] for m in big),'topscc',len(bigtop),'edges top/lazy',te,le)
    json.dump(sorted(big),open(f+'.scc','w'))
