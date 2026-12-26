# A real round: it is solved backwards, so the board ends empty and the film can start again
import random
SHAPES={'O':[(0,0),(1,0),(0,1),(1,1)],'T':[(0,0),(1,0),(2,0),(1,1)],'S':[(0,0),(1,0),(1,1),(2,1)],'Z':[(1,0),(2,0),(0,1),(1,1)],'L':[(0,0),(1,0),(2,0),(2,1)],'J':[(0,0),(1,0),(2,0),(0,1)],'I':[(0,0),(1,0),(2,0),(3,0)]}
def turns(c):
    seen=set()
    for _ in range(4):
        c=[(y,-x) for x,y in c]; mx,my=min(x for x,_ in c),min(y for _,y in c); c=sorted((x-mx,y-my) for x,y in c); seen.add(tuple(c))
    return sorted(seen)
KINDS=[(k,t) for k,c in SHAPES.items() for t in turns(c)]
def tiling(R,w,h):
    """Fills w by h exactly, lowest gap first."""
    grid={};out=[];budget=[60000]
    def go():
        budget[0]-=1
        if budget[0]<0: return False
        gap=next(((x,y) for y in range(h) for x in range(w) if (x,y) not in grid),None)
        if gap is None: return True
        ks=KINDS[:]; R.shuffle(ks); used=[k for k,_ in out]; ks.sort(key=lambda kt:used.count(kt[0])+R.random())
        for k,t in ks:
            if k=='I' and used.count('I')>0: continue
            ax=next(x for x,y in t if y==0); cs=[(gap[0]+x-ax,gap[1]+y) for x,y in t]
            if any(not(0<=x<w and y<h) or (x,y) in grid for x,y in cs): continue
            for c in cs: grid[c]=1
            out.append((k,cs))
            if go(): return True
            out.pop()
            for c in cs: del grid[c]
        return False
    return out if go() else None
def order(R,ps):
    """An order in which every piece can fall straight into place."""
    own={c:i for i,(_,cs) in enumerate(ps) for c in cs}; need={i:{own[(x,y)] for a,b in cs for (x,y) in own if x==a and y<b}-{i} for i,(_,cs) in enumerate(ps)}
    done=[]
    while len(done)<len(ps):
        free=[i for i in need if i not in done and need[i]<=set(done)]
        if not free: return None
        free.sort(key=lambda i:min(y for _,y in ps[i][1])+R.random()*2.2); done.append(free[0])
    return [ps[i] for i in done]
def round_():
    for seed in range(1,500):
        R=random.Random(seed); t=tiling(R,9,8); q=t and order(R,t)
        if not q: continue
        k=next(i for i in range(len(q)+1) if sum(1 for _,cs in q[:i] for _,y in cs if y<4)==36)
        if 11<=k<=14: return q[:k+1]+[('I',[(9,y) for y in range(4)])]+q[k+1:]+[('I',[(9,y) for y in range(4,8)])]
ROUND=round_(); assert ROUND
