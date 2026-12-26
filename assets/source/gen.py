"""Draws the profile README: one tall scene, cut into panels that touch, with one red thread running through all of them.

Usage: python3 gen.py OUT_DIR README.md
Every panel comes in a wide and a narrow drawing, each in dark, light and still. Visitors who ask for less motion get
the still one, always on black.
"""
import math, random, re, sys, os
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
HERE=os.path.dirname(os.path.abspath(__file__)); OUT,PAGE=sys.argv[1:3]; os.makedirs(OUT,exist_ok=True)
TAU=math.tau; RED='#E71419'; BLACK='#000000'
n=lambda v:('%.1f'%v).rstrip('0').rstrip('.') if abs(v)>=.05 else '0'

# ---------- type: outlines taken from the variable font at any weight ----------
_f={}
def font(w):
    w=int(round(w/20)*20)
    if w not in _f:
        f=instantiateVariableFont(TTFont(HERE+'/RHD.ttf'),{'wght':max(300,min(900,w))}); _f[w]=(f,f.getGlyphSet(),f.getBestCmap(),f['head'].unitsPerEm)
    return _f[w]
def glyph(c,w,x,y,s):
    f,gs,cm,U=font(w); g=cm[ord(c)]; k=s/U; p=SVGPathPen(gs,ntos=n); gs[g].draw(TransformPen(p,(k,0,0,-k,x,y))); return p.getCommands(), gs[g].width*k
def width(t,w,s,tr=0): return sum(glyph(c,w,0,0,s)[1]+tr for c in t)
def text(t,x,y,s,w=500,tr=0,anchor='l',o=1):
    """w: one weight, or a function of the letter's place from 0 to 1."""
    W=w if callable(w) else (lambda k:w); m=max(1,len(t)-1)
    if anchor!='l':
        full=sum(glyph(c,W(i/m),0,0,s)[1]+tr for i,c in enumerate(t))-tr; x-=full/2 if anchor=='m' else full
    d=''
    for i,c in enumerate(t):
        a,b=glyph(c,W(i/m),x,y,s); d+=a; x+=b+tr
    return f'<path{"" if o==1 else f" opacity=\"{o}\""} d="{d}"/>'
def living(t,x,y,s,dur,lo,hi,still,a=0,b=1,frames=14,rest=None,tr=0):
    """A line of text whose weight swells as light passes over it between times a and b of the loop."""
    m=len(t)-1; rest=rest or (lambda k:lo)
    def layout(q):
        out=[];X=x
        for i,c in enumerate(t):
            k=i/m; w=rest(k)
            if q is not None: w+= (hi-w)*math.exp(-((k-q)/.2)**2)
            d,ad=glyph(c,w,X,y,s); out.append(d); X+=ad+tr
        return out
    base=layout(None)
    if still: return ''.join(f'<path d="{d}"/>' for d in base)
    qs=[None]+[-.45+1.9*j/(frames-1) for j in range(frames)]+[None]
    kt=[0]+[a+(b-a)*j/(frames-1) for j in range(frames)]+[1]
    kt[1]=max(kt[1],.001); kt[-2]=min(kt[-2],.999)
    L=[layout(q) for q in qs]; K=';'.join('%.4g'%k for k in kt)
    return ''.join(f'<path d="{base[i]}"><animate attributeName="d" dur="{dur}s" repeatCount="indefinite" keyTimes="{K}" values="{";".join(l[i] for l in L)}"/></path>' if t[i]!=' ' else '' for i in range(len(t)))

# ---------- particles: round dots along a line, spaced at random ----------
def dots(R,gap,count=9):
    a=[gap*(.25+1.5*R.random()) for _ in range(count)]; return ' '.join('0 '+n(g) for g in a), sum(float(n(g)) for g in a)
def flow(R,d,w,gap,o,speed,still,extra=''):
    """speed in units per second, along the path"""
    da,P=dots(R,gap); k=max(1,round(abs(speed)*20/P)); T=k*P/abs(speed) if speed else 0
    an='' if still or not speed else f' style="--{"a" if speed>0 else "b"}:{n(k*P)}px;animation-duration:{T:.1f}s"'
    return f'<path class="f" d="{d}" stroke-width="{n(w)}" stroke-dasharray="{da}" stroke-dashoffset="0" opacity="{o:.2f}"{an}{extra}/>'
def ell(cx,cy,rx,ry): return f'M{n(cx-rx)} {n(cy)}A{n(rx)} {n(ry)} 0 0 1 {n(cx+rx)} {n(cy)}A{n(rx)} {n(ry)} 0 0 1 {n(cx-rx)} {n(cy)}'
def half(cx,cy,rx,ry,front): return f'M{n(cx-rx)} {n(cy)}A{n(rx)} {n(ry)} 0 0 {0 if front else 1} {n(cx+rx)} {n(cy)}'
def hole(R,S,still,orbits=54,tilt=.2,dens=1):
    """A black hole at the origin; S is the size of one unit."""
    back=[];front=[];r=.605*S
    for i in range(orbits):
        q=.8+((i+R.random())/orbits)**1.7*1.05; dy=(R.random()+R.random()-1)*.03*S*q
        o=min(1,1.25-(q-.8)*.85)*(.7+.3*R.random()); w=S*(.0095+.007*R.random()); gap=S*(.022+.05*(q-.8))/dens; v=S*.42/math.sqrt(q)
        # one direction round: right to left behind, left to right in front
        front.append(flow(R,half(0,dy,q*S,q*S*tilt,True),w,gap,o,v,still)); back.append(flow(R,half(0,dy,q*S,q*S*tilt,False),w,gap,o,-v,still))
    ring=[flow(R,ell(0,0,r*(1+j),r*(1+j)),S*w,S*g,o,S*.1,still) for j,w,g,o in[(0,.015,.013,1),(.013,.011,.016,1),(-.012,.008,.02,.8),(.03,.008,.03,.8)]]
    for i in range(20):
        k=(i+.5)/20; q=(.64+k**1.9*.34)*S; h=1.75-k*.75+R.random()*.25; a0,a1=-TAU/4-h,-TAU/4+h
        d=f'M{n(math.cos(a0)*q)} {n(math.sin(a0)*q)}A{n(q)} {n(q)} 0 {1 if h>TAU/4 else 0} 1 {n(math.cos(a1)*q)} {n(math.sin(a1)*q)}'
        ring.append(flow(R,d,S*(.008+.006*R.random()),S*(.02+.07*k)/dens,.95-.7*k,S*.16,still))
    return ''.join(back)+f'<circle fill="#000" r="{n(r*.985)}"/>'+''.join(ring)+''.join(front)+f'[[<clipPath id="in"><circle r="{n(r*.985)}"/></clipPath><g clip-path="url(#in)" class="v">{"".join(front[:40])}</g>]]'
def stars(R,W,H,k,still):
    o=''
    for i in range(k):
        r=.7+R.random()**3*2.2; a='' if still or i%2 else f' style="animation:tw {4+R.random()*6:.1f}s {-R.random()*9:.1f}s ease-in-out infinite"'
        o+=f'<circle cx="{n(R.random()*W)}" cy="{n(R.random()*H)}" r="{n(r)}" opacity="{.25+R.random()*.5:.2f}"{a}/>'
    return o
# ---------- the thread: the same strands leave one panel and enter the next ----------
_t=random.Random(3000); STRANDS=[((_t.random()+_t.random()-1)*20,1.9+_t.random()**2*3,8+_t.random()*13,.5+_t.random()*.5,70+_t.random()*60) for _ in range(26)]
def thread(R,pts,still,pick=slice(None),o=1):
    """pts: (x, y, spread). Strands leave and arrive vertically, so the panels join without a corner."""
    out=''
    for dx,w,g,op,v in STRANDS[pick]:
        d='';px=py=None
        for x,y,sp in pts:
            x0=x; x+=dx*sp
            if px is None: d+=f'M{n(x)} {n(y)}'
            elif abs(x0-p0)<.05: d+=f'L{n(x)} {n(y)}'
            else: m=(py+y)/2-math.copysign(dx*sp*1.15,x0-p0); d+=f'C{n(px)} {n(m)} {n(x)} {n(m)} {n(x)} {n(y)}'  # keeps its width where it runs flat
            px,py,p0=x,y,x0
        out+=flow(R,d,w,g,op*o,v,still)
    return out
def pill(x,y,w,h,t,s): return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h/2}"/><g class="bg">{text(t,x+w/2,y+h/2+s*.35,s,650,anchor="m")}</g>'

def hold(vals,dur,move=.3):
    """Rests at each value, then glides to the next, and returns to the first."""
    N=len(vals);kt=[];v=[]
    for i,x in enumerate(vals): kt+=[i/N,(i+1-move)/N]; v+=[x,x]
    kt.append(1);v.append(vals[0]); sp=';'.join(['0 0 1 1','.6 0 .2 1']*N)
    return f'dur="{dur}s" repeatCount="indefinite" calcMode="spline" keyTimes="{";".join("%.4g"%k for k in kt)}" keySplines="{sp}" values="{";".join(v)}"'
# ---------- solids turning in space, drawn as dotted edges ----------
def turn(edges,yaw,pitch,S,cx,cy):
    cyw,sy,cp,sp=math.cos(yaw),math.sin(yaw),math.cos(pitch),math.sin(pitch);d=''
    def pr(p):
        x,y,z=p; x,z=x*cyw+z*sy,z*cyw-x*sy; y,z=y*cp-z*sp,y*sp+z*cp; k=3.4/(3.4-z); return f'{n(cx+x*k*S)} {n(cy-y*k*S)}'
    return ''.join(f'M{pr(a)}L{pr(b)}' for a,b in edges)
def solid(R,edges,sym,S,cx,cy,pitch,dur,still,frames=12):
    y0=.35; fr=[turn(edges,y0+TAU/sym*j/frames,pitch,S,cx,cy) for j in range(frames+1)]
    an='' if still else f'<animate attributeName="d" dur="{dur}s" repeatCount="indefinite" values="{";".join(fr)}"/>'
    o=''
    for w,g,op,dx,dy in[(3.4,5.5,1,0,0),(2.4,8,.8,1.8,-1.4),(2,11,.65,-2,1.6)]:
        da,_=dots(R,g,7); o+=f'<path class="s" transform="translate({dx} {dy})" fill="none" stroke="INK" stroke-linecap="round" stroke-width="{w}" stroke-dasharray="{da}" opacity="{op}" d="{fr[0]}">{an}</path>'
    return o
def monument():
    e=[]
    for k in range(5):
        s=.92-k*.19;y=-.72+k*.3;c=[(s,s),(s,-s),(-s,-s),(-s,s)]
        for i in range(4):
            a,b=c[i],c[(i+1)%4]; e+=[((a[0],y,a[1]),(b[0],y,b[1])),((a[0],y+.3,a[1]),(b[0],y+.3,b[1])),((a[0],y,a[1]),(a[0],y+.3,a[1]))]
    return e
def lattice():
    g=[-.72,0,.72];e=[]
    for a in g:
        for b in g: e+=[((-.72,a,b),(.72,a,b)),((a,-.72,b),(a,.72,b)),((a,b,-.72),(a,b,.72))]
    return e
def gem():
    at=lambda i,r,y,o:(math.cos((i+o)/8*TAU)*r,y,math.sin((i+o)/8*TAU)*r); e=[]
    for i in range(8):
        A,B,C,D=at(i,.55,.5,0),at(i+1,.55,.5,0),at(i,1,.16,.5),at(i+1,1,.16,.5); e+=[(A,B),(C,D),(A,C),(B,C),(C,(0,-.92,0))]
    return e
def ripple(R,S,cx,cy,still):
    o=''
    for i in range(1,17):
        q=i/16*1.25; A=.3*math.exp(-q*1.3)*S; fr=[n(cy-A*math.cos(q*13-TAU*j/12)) for j in range(13)]
        da,_=dots(R,6+i*.25,9)
        o+=f'<ellipse class="s" fill="none" stroke="INK" stroke-linecap="round" stroke-width="{4.6-i*.11:.2f}" stroke-dasharray="{da}" opacity="{1.1-i*.035:.2f}" cx="{cx}" cy="{fr[0]}" rx="{n(q*S)}" ry="{n(q*S*.36)}">'+('' if still else f'<animate attributeName="cy" dur="5s" repeatCount="indefinite" values="{";".join(fr)}"/>')+'</ellipse>'
    return o

# ---------- saving: wide and narrow, dark and light, moving and still ----------
CSS='.f{fill:none;stroke:INK;stroke-linecap:round}.bg{fill:GROUND}.v .f{stroke:GROUND}'
MOVE='.f{animation:o linear infinite}@keyframes o{from{stroke-dashoffset:var(--a,0px)}to{stroke-dashoffset:var(--b,0px)}}@keyframes tw{50%{opacity:.06}}'
def save(name,label,**drawings):
    for form,(W,H,draw) in drawings.items():
        live=draw(random.Random(name),False); calm=draw(random.Random(name),True)
        for theme,(b,i,body) in {'dark':(BLACK,RED,live),'light':(RED,BLACK,live),'still':(BLACK,RED,calm)}.items():
            body=body.replace('[[','').replace(']]','') if theme=='light' else re.sub(r'\[\[.*?\]\]','',body,flags=re.S)
            s=(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{label}"><title>{label}</title><style>{CSS+("" if theme=="still" else MOVE)}</style>'
               f'<rect width="{W}" height="{H}" fill="{b}"/><g fill="{i}">{body}</g></svg>').replace('INK',i).replace('GROUND',b)
            open(f'{OUT}/{name}-{form}-{theme}.svg','w').write(s)

# ---------- 1. the hero ----------
STOPS=[(2018,'Fashion',0),(2021,'Software',.17),(2022,'Trading',.29),(2026,'The House',.46),(3000,'Built to outlive us',1)]
def show(i,N,dur,move):
    """Label i of N: gone before the next one comes."""
    a,b=i/N,(i+1-move)/N; e=move/N/3; kt,v=([0,b,b+e,1-e,1],[1,1,0,0,1]) if i==0 else ([0,a-e,a,b,b+e,1],[0,0,1,1,0,0])
    return f'<animate attributeName="opacity" dur="{dur}s" repeatCount="indefinite" keyTimes="{";".join("%.4g"%k for k in kt)}" values="{";".join(map(str,v))}"/>'
def timeline(W,still,dur=25,s=58):
    sl=[40+f*(W-80) for *_,f in STOPS]; N=round((W-80)/8)
    ticks=lambda h:'M'+'M'.join(f'{n(40+i*(W-80)/N)} 0v{h}' for i in range(N+1))
    bell='M-90 0'+''.join(f'L{x} {n(9+33*math.exp(-(x/34)**2))}' for x in range(-90,91,6))+'L90 0Z'
    mv=lambda:'' if still else f'<animateTransform attributeName="transform" type="translate" {hold([n(x)+" 0" for x in sl],dur)}/>'
    first=0 if not still else 3
    o=f'<clipPath id="bell"><path transform="translate({n(sl[first])} 0)" d="{bell}">{mv()}</path></clipPath><path stroke="INK" stroke-width="1.6" opacity=".6" d="{ticks(9)}"/><path stroke="INK" stroke-width="2" clip-path="url(#bell)" d="{ticks(42)}"/><rect x="-2" width="4" height="54" transform="translate({n(sl[first])} 0)">{mv()}</rect>'
    cw=s*.655;x0=38;y0=130;lh=s*1.4
    o+=f'<clipPath id="yr"><rect x="{x0-4}" y="{y0-s*.86}" width="{n(cw*4+10)}" height="{n(s*1.02)}"/></clipPath><g clip-path="url(#yr)">'
    for c in range(4):
        ds=[int(str(y)[c]) for y,*_ in STOPS]
        strip=''.join(text(str(d),x0+cw*c+cw/2,y0+j*lh,s,400,anchor='m') for j,d in enumerate(sorted(set(ds)))); ds=[sorted(set(ds)).index(d) for d in ds]
        o+=f'<g transform="translate(0 {n(-ds[first]*lh)})">{strip}'+('' if still else f'<animateTransform attributeName="transform" type="translate" {hold([f"0 {n(-d*lh)}" for d in ds],dur)}/>')+'</g>'
    o+='</g>'
    for i,(_,l,_f) in enumerate(STOPS):
        if still and i!=first: continue
        vals=['1' if j==i else '0' for j in range(len(STOPS))]
        o+=f'<g opacity="{1 if i==first else 0}">{text(l,x0+3,y0+44,32,600)}'+('' if still else show(i,len(STOPS),dur,.3))+'</g>'
    return o
def hero(W,H,hx,hy,S,fall,out,tx,ts,lines,ls):
    def draw(R,still):
        o=stars(R,W,H,int(W/16),still)+thread(R,[(fall,hy-40,S*.028),(out,H-170,1.6),(out,H,1)],still)
        o+=f'<g transform="translate({hx} {hy}) rotate(-9)">{hole(R,S,still)}</g>'+timeline(W,still)
        o+=living('The house',tx,ts[1],ts[0],9,300,900,still,0,.5,rest=lambda k:300+260*k**2,tr=-3)+living('of Cucer.',tx,ts[2],ts[0],9,300,900,still,.12,.62,rest=lambda k:300+420*k**2,tr=-3)
        for i,l in enumerate(lines): o+=text(l,tx+4,ts[3]+i*ls*1.25,ls,550)
        return o
    return W,H,draw
save('hero','The house of Cucer. Senior AI engineer. Quantitative trader. Fashion since 2018, software since 2021, trading since 2022, the House since 2026. Built to outlive us.',
    wide=hero(1280,780,872,340,290,1150,960,40,(130,500,628,712),['Senior AI engineer. Quantitative trader.'],40),
    narrow=hero(720,1060,392,370,232,650,660,38,(122,740,860,942),['Senior AI engineer.','Quantitative trader.'],44))

# ---------- 2. Red Blocks: a real round, solved so that the board ends empty and the loop never jumps ----------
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
def board(cx,floor,c,rows,still,beat=1.15):
    N=len(ROUND); D=N*beat+1.2; T=lambda s:'%.5g'%min(1,max(0,s/D)); X=lambda x:cx+(x-5)*c; Y=lambda y:floor-(y+1)*c
    clears=[(i*beat+.95,lo) for i,(k,cs) in enumerate(ROUND) if len({x for x,_ in cs})==1 and cs[0][0]==9 for lo in [cs[0][1]]]  # each clears four lines
    tone={'I':1,'O':.55,'T':.82,'S':.45,'Z':.68,'L':.9,'J':.36}; o='';shown=11
    for i,(k,cs) in enumerate(ROUND):
        if still and i>=shown: break
        t0=i*beat; before=4 if t0>clears[0][0] else 0; cells='';mx=min(x for x,_ in cs); my=min(y for _,y in cs)-before
        for x,y in cs:
            yy=y-before; an=''
            if not still:
                gone=next(t for t,lo in clears if lo<=y<lo+4)+abs(x-4.5)*.045
                an=f'<animate attributeName="opacity" dur="{D:.4g}s" repeatCount="indefinite" calcMode="discrete" keyTimes="0;{T(gone-.12)};{T(gone)}" values="{tone[k]};1;0"/>'
                if y>=4 and not before: an+=f'<animate attributeName="y" dur="{D:.4g}s" repeatCount="indefinite" calcMode="discrete" keyTimes="0;{T(clears[0][0]+.32)}" values="{n(Y(y)+1.5)};{n(Y(y-4)+1.5)}"/>'
            cells+=f'<rect x="{n(X(x)+1.5)}" y="{n(Y(yy)+1.5)}" width="{c-3}" height="{c-3}" rx="3" opacity="{tone[k]}">{an}</rect>'
        if still: o+=f'<g>{cells}</g>';continue
        top=rows-1-max(y for _,y in cs)+before; spawn=4-mx; steps=max(3,abs(spawn)); kt=['0'];vs=['0 -4000']
        for j in range(steps+1):  # slides over while it sinks, then drops
            sx=round(spawn*(1-j/steps)); up=max(0,top-j)
            kt.append(T(t0+.02+j*.105)); vs.append(f'{n(sx*c)} {n(-up*c)}')
        a=max(0,top-steps)
        for j in (.66,.33): kt.append(T(t0+.02+(steps+1)*.105+(.66-j)*.13)); vs.append(f'0 {n(-a*c*j)}')
        kt.append(T(t0+.1+(steps+1)*.105)); vs.append('0 0')
        o+=f'<g transform="translate(0 -4000)"><animateTransform attributeName="transform" type="translate" dur="{D:.4g}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{";".join(kt)}" values="{";".join(vs)}"/>{cells}</g>'
    return o,D
def blocks(W,H,cx,floor,c,rows,path,tail,tx,ty,ts,ds):
    def draw(R,still):
        r=5*c+16; top=floor-rows*c; spring=top+math.sqrt(r*r-(5*c)**2); o=stars(R,W,H,int(W/22),still)
        o+=thread(R,path+[(cx,spring-r,1)],still)+thread(R,tail,still)
        arch=f'M{cx-r} {floor+14}V{n(spring)}A{r} {r} 0 0 1 {cx+r} {n(spring)}V{floor+14}Z'
        cells,D=board(cx,floor,c,rows,still); y0,y1=floor-40,spring+20
        o+=f'<path class="bg" d="{arch}"/><clipPath id="door"><path d="{arch}"/></clipPath><g clip-path="url(#door)"><circle cx="{cx}" cy="{n((y0+y1)/2)}" r="{n(c*2.9)}" opacity=".3">'+('' if still else f'<animate attributeName="cy" dur="{D:.4g}s" repeatCount="indefinite" keyTimes="0;.93;1" values="{n(y0)};{n(y1)};{n(y0)}" calcMode="spline" keySplines=".3 0 .6 1;.5 0 .5 1"/>')+f'</circle>{cells}</g>'
        for j,(g,w,op) in enumerate([(6,3.2,1),(11,2.4,.7),(17,2,.45)]):
            q=r+j*6; o+=flow(R,f'M{cx} {n(spring-q)}A{q} {q} 0 0 0 {cx-q} {n(spring)}V{floor+14+j*6}H{cx}',w,g,op,60,still)+flow(R,f'M{cx} {n(spring-q)}A{q} {q} 0 0 1 {cx+q} {n(spring)}V{floor+14+j*6}H{cx}',w,g,op,60,still)
        o+=text('Red Blocks',tx,ty,ts,lambda k:300+520*k**2,tr=-2.5)
        for i,l in enumerate(['A falling blocks game in one colour.','Kotlin, for Android, iOS, desktop and web.'] if W>1000 else ['A falling blocks game in one colour.','Android, iOS, desktop and web.']): o+=text(l,tx+4,ty+ds*1.75+i*ds*1.35,ds,550)
        return o+pill(tx+2,ty+ds*3.9,ds*7.4,ds*2.1,'See the code',ds)
    return W,H,draw
save('red-blocks','Red Blocks, a falling blocks game in one colour. One Kotlin codebase for Android, iOS, desktop and web. See the code.',
    wide=blocks(1280,760,960,676,42,12,[(960,0,1)],[(960,690,1),(960,760,1)],40,400,122,34),
    narrow=blocks(720,1300,360,820,46,12,[(660,0,1)],[(360,834,1),(660,1010,1),(660,1300,1)],38,1040,116,34))

# ---------- 3. Cucer Intelligence: one screen that becomes every screen ----------
P=lambda s,x,y,k=1:[(x+a*s,y-b*k,w*s,h*k,.02) for a,b,w,h in[(0,0,.62,.075),(0,.13,.9,.035),(0,.2,.7,.035),(0,.3,1,.42),(0,.79,.47,.24),(.53,.79,.47,.24)]]
SCREENS=[('Android',[(-.38,.8,.76,1.6,.09),(-.03,.745,.06,.06,.03)]+P(.6,-.3,.62)+[(-.13,-.71,.26,.022,.011),(0,.4,.02,.001,0)]),
         ('iOS',[(-.37,.8,.74,1.6,.17),(-.12,.745,.24,.065,.032)]+P(.58,-.29,.6)+[(-.14,-.72,.28,.022,.011),(0,.4,.02,.001,0)]),
         ('Web',[(-1.05,.68,2.1,1.36,.06),(-.97,.62,.05,.05,.025)]+P(1.12,-.32,.4,.86)+[(-.97,.42,.36,.05,.02),(-1.05,.5,2.1,.006,.003)])]
def device(R,cx,cy,S,still,ty,dur=15,frames=45):
    def poly(rect,yaw,z):
        x,y,w,h,r=rect; r=min(r,w/2,h/2); p=[]
        for ax,ay,a0 in[(x+w-r,y-r,0),(x+r,y-r,1),(x+r,y-h+r,2),(x+w-r,y-h+r,3)]:
            for j in range(5): t=(a0+j/4)*TAU/4; p.append((ax+math.cos(t)*r,ay+math.sin(t)*r))
        out=[]
        for a,b in p: X=a*math.cos(yaw)+z*math.sin(yaw); Z=z*math.cos(yaw)-a*math.sin(yaw); k=4.2/(4.2-Z); out.append(f'{n(cx+X*k*S)} {n(cy-b*k*S)}')
        return 'M'+'L'.join(out)+'Z'
    def at(t):
        q=t*3; i=int(q)%3; f=max(0,(q%1-.74)/.26); f=f*f*(3-2*f); a,b=SCREENS[i][1],SCREENS[(i+1)%3][1]
        return [tuple(u+(v-u)*f for u,v in zip(p,r)) for p,r in zip(a,b)], .42*math.sin(t*TAU+.7)
    F=[at((j/frames)%1) for j in range(frames+1)]; o=''
    def part(i,z,attrs):
        ds=[poly(f[i],y,z) for f,y in F]
        return f'<path {attrs} d="{ds[0]}">'+('' if still else f'<animate attributeName="d" dur="{dur}s" repeatCount="indefinite" values="{";".join(ds)}"/>')+'</path>'
    line=lambda w,g,op:f'fill="none" stroke="INK" stroke-linecap="round" stroke-width="{w}" stroke-dasharray="{dots(R,g,7)[0]}" opacity="{op}"'
    o+=part(0,-.12,line(2.4,9,.55))+part(0,-.06,line(2.4,9,.7))+part(0,0,'class="bg"')+part(0,0,line(4,6,1))+part(0,.012,line(2.6,9,.8))
    for i,op in[(1,1),(2,1),(3,.7),(4,.5),(5,.16),(6,.85),(7,.4),(8,.8),(9,.7)]: o+=part(i,.02,f'opacity="{op}"')
    o+=part(5,.02,line(2.6,7,.9))
    for i,(l,_) in enumerate(SCREENS):
        if still and i: break
        v=['1' if j==i else '0' for j in range(3)]
        o+=f'<g opacity="{v[0]}">{text(l,cx-34,ty,36,600,anchor="r")}'+('' if still else show(i,3,dur,.26))+'</g>'
    return o
def intel(W,H,cx,cy,S,ly,paths,tx,ty,ts,ds):
    def draw(R,still):
        o=stars(R,W,H,int(W/22),still)
        for pts,pick in paths: o+=thread(R,pts,still,pick)
        o+=device(R,cx,cy,S,still,ly)+text('Cucer',tx+3,ty-ts*.98,ts*.42,500)+text('Intelligence',tx,ty,ts,lambda k:300+520*k**2,tr=-2.5)
        for i,l in enumerate(['One Kotlin codebase.','Android, iOS and the web.']): o+=text(l,tx+4,ty+ds*1.75+i*ds*1.35,ds,550)
        return o+pill(tx+2,ty+ds*3.9,ds*7.4,ds*2.1,'See the app',ds)
    return W,H,draw
A,B=slice(0,None,2),slice(1,None,2)
save('cucer-intelligence','Cucer Intelligence, the app of the house. One Kotlin codebase for Android, iOS and the web. See the app.',
    wide=intel(1280,900,320,400,268,680,[([(960,0,1),(320,240,1),(320,400,1)],slice(None)),([(320,560,1),(320,700,1),(588,900,1)],A),([(320,560,1),(320,700,1),(1228,900,1)],B)],660,390,108,34),
    narrow=intel(720,1420,360,390,300,684,[([(660,0,1),(360,170,1),(360,390,1)],slice(None)),([(360,560,1),(360,690,1),(660,850,1),(660,1200,1),(331,1420,.75)],A),([(360,560,1),(360,690,1),(660,850,1),(660,1200,1),(691,1420,.75)],B)],38,930,112,34))

# ---------- 4. the four houses: the thread becomes a doorway ----------
def house(name,line,form):
    def draw(R,still):
        W,H=640,640; cx,cy=418,262; o=stars(R,W,H,22,still); a,top,fl=168,74,424
        for i,(dx,w,g,op,v) in enumerate(STRANDS):
            if i%3==2: continue
            e=dx*.55; q=a+e; x=588+dx
            o+=flow(R,f'M{n(x)} 0C{n(x)} {n(52+dx)} {n(cx+100)} {n(top-e)} {cx} {n(top-e)}'+(f'A{n(q)} {n(q)} 0 0 0 {n(cx-q)} {n(top+a)}V{fl-14}Q{n(cx-q)} {n(fl+e)} {n(cx-q+16)} {n(fl+e)}H{n(x-26)}Q{n(x)} {n(fl+e)} {n(x)} {fl+40}V{H}' if i%2 else f'A{n(q)} {n(q)} 0 0 1 {n(cx+q)} {n(top+a)}V{fl-30}C{n(cx+q)} {fl} {n(x)} {fl} {n(x)} {fl+40}V{H}'),w*.9,g,op,v*.8,still)
        o+=form(R,cx,cy,still)
        return o+text('Cucer',37,490,40,500)+text(name,32,570,84,lambda k:300+480*k**2,tr=-1.5)+text(line,36,620,44,600)
    save(name.lower(),f'Cucer {name}. {line}',card=(640,640,draw))
house('Holdings','What we keep.',lambda R,x,y,s:solid(R,monument(),4,106,x,y-4,.3,14,s))
house('Intelligence','What we build.',lambda R,x,y,s:solid(R,lattice(),4,122,x,y+4,.42,14,s))
house('Luxury','What we choose.',lambda R,x,y,s:solid(R,gem(),8,138,x,y+26,.26,8,s))
house('Media','What we remember.',lambda R,x,y,s:ripple(R,124,x,y+22,s))

# ---------- 5. what I build: everything falls into one core and leaves as three ----------
WORK=[('Mobile',['Android and iOS','from one Kotlin core']),('AI',['Assistants, automation','and integrations']),('Web',['Design, build,','hosting and SEO'])]
def build(W,H,ins,sp,sx,sy,r,outs,rows,ts,ds):
    def draw(R,still):
        o=stars(R,W,H,int(W/22),still)
        for x,p in zip(ins,(A,B)): o+=thread(R,[(x,0,sp),(sx,sy,1.6)],still,p)
        for pts,p in outs: o+=thread(R,[(sx,sy,1.6)]+pts,still,p)
        o+=f'<circle class="bg" cx="{sx}" cy="{sy}" r="{r+10}"/><circle cx="{sx}" cy="{sy}" r="{r}"/>'
        for i,q in enumerate((12,22,36,54)): o+=flow(R,ell(sx,sy,r+q,r+q),3-i*.35,6+i*4,.9-i*.18,16,still)
        for (t,ls),(x,y) in zip(WORK,rows):
            o+=text(t,x,y,ts,lambda k:300+430*k**2,tr=-1)
            for i,l in enumerate(ls): o+=text(l,x+3,y+ds*1.5+i*ds*1.28,ds,550)
        return o
    return W,H,draw
C=[slice(i,None,3) for i in range(3)]
save('build','What I build. Mobile: Android and iOS from one Kotlin core. AI: assistants, automation and integrations. Web: design, build, hosting and SEO.',
    wide=build(1280,740,(588,1228),1,740,240,92,[([(x,470,.5),(x,740,.5)],p) for x,p in zip((52,480,908),C)],[(x+30,570) for x in (52,480,908)],82,33),
    narrow=build(720,1290,(331,691),.75,430,250,92,[([(60,510,1),(60,1290,1)],slice(None))],[(116,y) for y in (620,858,1096)],84,38))

# ---------- 6. the rules, and the edge of the world ----------
def rules(W,H,ins,sp,over,x1,L,s,pitch,y0,edge):
    def draw(R,still):
        o=stars(R,W,H,int(W/20),still)
        for x,p in zip(ins,C if len(ins)>1 else [slice(None)]): o+=thread(R,[(x,0,sp),(x1,over,1),(x1,edge+30,1),(x1,edge+70,5)],still,p)
        for i in range(20): e=i*(1.5+i*.75); o+=flow(R,f'M-20 {n(H+10-e*.7)}Q{W/2} {n(edge-40-e)} {W+20} {n(H+10-e*.7)}',4.6-i*.13,5+i*1.5,1-i*.045,14+i*2,still)
        for i,(l,g) in enumerate(L): o+=living(l,38,y0+i*pitch+g,s,14,300,850,still,i*.8/len(L),i*.8/len(L)+.28,frames=9,rest=lambda k:330,tr=-1.5)
        return o
    return W,H,draw
save('rules','Built with AI, finished by hand. Rarity over quantity. Risk first. Return second. Every piece, yours to keep.',
    wide=rules(1280,800,(52,480,908),.5,190,1196,[('Built with AI, finished by hand.',0),('Rarity over quantity.',0),('Risk first. Return second.',0),('Every piece, yours to keep.',0)],82,104,270,690),
    narrow=rules(720,1120,(60,),1,170,664,[('Built with AI,',0),('finished by hand.',0),('Rarity',34),('over quantity.',34),('Risk first.',68),('Return second.',68),('Every piece,',102),('yours to keep.',102)],70,78,240,1010))

# ---------- 7. the doors out ----------
for f,t,w,v in[('linkedin','LinkedIn',429,231),('newsletter','Newsletter',442,238),('work','Work with me',429,231)]:
    save(f,t,wide=(w,150,lambda R,s,t=t,w=w:pill(16,20,w-32,96,t,38)),narrow=(v,120,lambda R,s,t=t,v=v:pill(6,20,v-12,78,t,31)))

# ---------- the page ----------
def pic(name,alt,w,card=False):
    p='./assets/scenes/'+name
    calm='<source media="(prefers-reduced-motion: reduce)'
    if card: return f'<picture>{calm}" srcset="{p}-card-still.svg"><source media="(prefers-color-scheme: dark)" srcset="{p}-card-dark.svg"><img align="top" alt="{alt}" src="{p}-card-light.svg" width="{w}"></picture>'
    # wide comes first, so a page that forces one theme still gets the right drawing on a computer
    return (f'<picture>{calm} and (min-width: 768px)" srcset="{p}-wide-still.svg">{calm}" srcset="{p}-narrow-still.svg"><source media="(min-width: 768px) and (prefers-color-scheme: dark)" srcset="{p}-wide-dark.svg"><source media="(prefers-color-scheme: dark)" srcset="{p}-narrow-dark.svg">'
            f'<source media="(min-width: 768px)" srcset="{p}-wide-light.svg"><img align="top" alt="{alt}" src="{p}-narrow-light.svg" width="{w}"></picture>')
to=lambda u,*k,**q:f'<a href="{u}">{pic(*k,**q)}</a>'
G,L='https://github.com/1cucer/','https://www.linkedin.com/'
page=pic('hero','The house of Cucer. Senior AI engineer. Quantitative trader. Built to outlive us.','100%')
page+=to(G+'red-blocks','red-blocks','Red Blocks. A falling blocks game in one colour, for Android, iOS, desktop and web. See the code.','100%')
page+=to(G+'cucer-intelligence','cucer-intelligence','Cucer Intelligence. One Kotlin codebase for Android, iOS and the web. See the app.','100%')
for h,l in[('Holdings','What we keep.'),('Intelligence','What we build.'),('Luxury','What we choose.'),('Media','What we remember.')]: page+=to(L+'company/cucer-'+h.lower(),h.lower(),f'Cucer {h}. {l}','50%',card=True)
page+=pic('build','What I build. Mobile: Android and iOS from one Kotlin core. AI: assistants, automation and integrations. Web: design, build, hosting and SEO.','100%')
page+=pic('rules','Built with AI, finished by hand. Rarity over quantity. Risk first. Return second. Every piece, yours to keep.','100%')
for f,a,u,w in[('linkedin','LinkedIn','in/cucer','33%'),('newsletter','Weekly newsletter','newsletters/cucer-intelligence-7034097027214946304/','34%'),('work','Work with me','company/cucer-intelligence','33%')]: page+=to(L+u,f,a,w)
open(PAGE,'w').write('<p align="center">'+page+'</p>\n\n<p align="center"><img alt="Profile views" src="https://komarev.com/ghpvc/?username=1cucer&color=E71419&style=flat-square&label=visitors+to+the+house"></p>\n')
