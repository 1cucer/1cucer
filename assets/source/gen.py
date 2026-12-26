"""Draws every scene of the profile README as animated SVG. Usage: python3 gen.py OUT_DIR"""
import math, random, re, sys, os
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
HERE=os.path.dirname(os.path.abspath(__file__)); OUT=sys.argv[1]; os.makedirs(OUT,exist_ok=True)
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
    an='' if still or not speed else f' style="--o:{n(-math.copysign(k*P,speed))}px;animation-duration:{T:.1f}s"'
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
CSS='.f{fill:none;stroke:var(--i);stroke-linecap:round}.bg{fill:var(--b)}.v .f{stroke:var(--b)}'
MOVE='.f{animation:o linear infinite}@keyframes o{to{stroke-dashoffset:var(--o)}}@keyframes tw{50%{opacity:.06}}'
def save(name,W,H,label,draw):
    for theme,(b,i) in {'dark':(BLACK,RED),'light':(RED,BLACK)}.items():
        for still in (False,True):
            body=draw(random.Random(name),still)
            css=(CSS+('' if still else MOVE)).replace('var(--i)',i).replace('var(--b)',b)
            s=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{label}"><title>{label}</title><style>{css}</style><rect width="{W}" height="{H}" fill="{b}"/><g fill="{i}">{body}</g></svg>'
            open(f'{OUT}/{name}-{theme}{"-still" if still else ""}.svg','w').write(s)

# ---------- the line of time, 2026 to 3000 ----------
STOPS=[(2026,'The house'),(2221,'Holdings'),(2416,'Intelligence'),(2610,'Luxury'),(2805,'Media'),(3000,'Built to outlive us')]
def hold(vals,dur,move=.3):
    """Rests at each value, then glides to the next, and returns to the first."""
    N=len(vals);kt=[];v=[]
    for i,x in enumerate(vals): kt+=[i/N,(i+1-move)/N]; v+=[x,x]
    kt.append(1);v.append(vals[0]); sp=';'.join(['0 0 1 1','.6 0 .2 1']*N)
    return f'dur="{dur}s" repeatCount="indefinite" calcMode="spline" keyTimes="{";".join("%.4g"%k for k in kt)}" keySplines="{sp}" values="{";".join(v)}"'
def timeline(W,still,dur=27):
    X=lambda y:40+(y-2026)/974*(W-80); sl=[X(y) for y,_ in STOPS]
    ticks=lambda h:'M'+'M'.join(f'{n(40+i*(W-80)/150)} 0v{h}' for i in range(151))
    bell='M-90 0'+''.join(f'L{x} {n(9+31*math.exp(-(x/34)**2))}' for x in range(-90,91,6))+'L90 0Z'
    mv=lambda:'' if still else f'<animateTransform attributeName="transform" type="translate" {hold([n(x)+" 0" for x in sl],dur)}/>'
    o=f'<clipPath id="bell"><path transform="translate({n(sl[0])} 0)" d="{bell}">{mv()}</path></clipPath><path stroke="currentColor" stroke-width="1.4" opacity=".55" d="{ticks(9)}"/><path stroke="currentColor" stroke-width="1.6" clip-path="url(#bell)" d="{ticks(40)}"/><rect x="-1.5" width="3" height="50" transform="translate({n(sl[0])} 0)">{mv()}</rect>'
    s=46;cw=30;x0=40;y0=112;lh=60
    o+=f'<clipPath id="yr"><rect x="{x0-4}" y="{y0-42}" width="{cw*4+10}" height="50"/></clipPath><g clip-path="url(#yr)">'
    for c in range(4):
        ds=[int(str(y)[c]) for y,_ in STOPS]
        strip=''.join(text(str(d),x0+cw*c+cw/2,y0+d*lh,s,400,anchor='m') for d in sorted(set(ds)))
        o+=f'<g transform="translate(0 {-ds[0]*lh})">{strip}'+('' if still else f'<animateTransform attributeName="transform" type="translate" {hold([f"0 {-d*lh}" for d in ds],dur)}/>')+'</g>'
    o+='</g>'
    for i,(_,l) in enumerate(STOPS):
        if still and i: break
        vals=['1' if j==i else '0' for j in range(len(STOPS))]
        o+=f'<g opacity="{vals[0]}">{text(l,x0+2,y0+36,23,600)}'+('' if still else f'<animate attributeName="opacity" {hold(vals,dur)}/>')+'</g>'
    return o

def hero(R,still):
    W,H=1280,680
    sun=f'<g transform="translate(872 350) rotate(-9)">{hole(R,292,still)}</g>'
    t=living('The house',40,470,128,9,300,900,still,0,.5,rest=lambda k:300+260*k**2,tr=-3)+living('of Cucer.',40,596,128,9,300,900,still,.12,.62,rest=lambda k:300+420*k**2,tr=-3)
    return stars(R,W,H,70,still)+sun+f'<g color="INK">{timeline(W,still)}</g>'+t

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
        da,_=dots(R,g,7); o+=f'<path class="s" transform="translate({dx} {dy})" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="{w}" stroke-dasharray="{da}" opacity="{op}" d="{fr[0]}">{an}</path>'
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
        o+=f'<ellipse class="s" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="{4.6-i*.11:.2f}" stroke-dasharray="{da}" opacity="{1.1-i*.035:.2f}" cx="{cx}" cy="{fr[0]}" rx="{n(q*S)}" ry="{n(q*S*.36)}">'+('' if still else f'<animate attributeName="cy" dur="5s" repeatCount="indefinite" values="{";".join(fr)}"/>')+'</ellipse>'
    return o
def house(name,line,year,form):
    def draw(R,still):
        W,H=640,580; cx,cy=418,226; o=stars(R,W,H,26,still)
        # the doorway every house stands in
        for j,(g,w,op) in enumerate([(7,2.6,.8),(12,2,.5)]):
            a,t,b=170+j*9,46-j*9,390; o+=flow(R,f'M{cx-a} {b}V{t+a}A{a} {a} 0 0 1 {cx+a} {t+a}V{b}',w,g,op,14,still)
        o+='<g color="INK">'+form(R,cx,cy,still)+'</g>'
        o+=text(str(year),36,66,34,400)+text('CUCER',38,438,30,500)
        o+=text(name,34,506,76,lambda k:300+430*k**2,tr=-1.5)+text(line,38,552,28,600)
        return o
    save(name.lower(),640,580,f'Cucer {name}. {line}',lambda R,s:draw(R,s))

# ---------- three streams that become one ----------
def merge(R,still):
    W,H=1280,480;o=stars(R,W,H,40,still); sx,sy=1090,240
    for y,(t,l) in zip((92,240,388),[('Mobile','Android and iOS, from one Kotlin core'),('AI','Assistants, automation, integrations'),('Web','Design, build, hosting, SEO')]):
        o+=text(t,40,y+6,64,lambda k:300+430*k**2,tr=-1)+text(l,42,y+44,25,600)
        for i in range(13):
            j=(R.random()+R.random()-1)*42; e=(R.random()+R.random()-1)*10; x0=560+R.random()*50
            o+=flow(R,f'M{n(x0)} {n(y+j)}C{n(800+R.random()*30)} {n(y+j)} {n(850+R.random()*30)} {n(sy+e)} {sx} {n(sy+e)}',2.6+R.random()*2,8+R.random()*7,.45+R.random()*.55,55+R.random()*45,still)
    o+=f'<circle cx="{sx}" cy="{sy}" r="84"/>'
    for i,r in enumerate((94,104,118,136)): o+=flow(R,ell(sx,sy,r,r),2.6-i*.3,6+i*4,.9-i*.18,16,still)
    return o

# ---------- from the first stitch to the year 3000 ----------
def years(R,still):
    W,H=1280,420;o=stars(R,W,H,40,still); y=214
    for i in range(16):
        d=(R.random()+R.random()-1)*(3+i*1.1); o+=flow(R,f'M0 {n(y+d)}H{W}',1.8+R.random()*1.5,8+i*1.5,1-i*.045,70+R.random()*70,still)
    for x,yr,l in[(40,'2018','Fashion'),(300,'2021','Software'),(560,'2022','Trading'),(820,'2026','The House'),(1240,'3000','Built to outlive us')]:
        last=yr=='3000'; an='r' if last else 'l'; w=(lambda k:560+340*k) if last else (lambda k:300+200*k)
        o+=text(yr,x,160,76 if last else 64,w,anchor=an,tr=-1)+text(l,x if last else x+2,292,28,600,anchor=an)
        c=x-14 if last else x+14; o+=f'<circle class="bg" cx="{c}" cy="{y}" r="19"/><circle cx="{c}" cy="{y}" r="{13 if last else 8}"/>'
        if not still: o+=f'<circle cx="{c}" cy="{y}" r="10" fill="none" stroke="currentColor" color="INK" stroke-width="2"><animate attributeName="r" dur="4s" begin="{x/320:.1f}s" repeatCount="indefinite" values="10;44"/><animate attributeName="opacity" dur="4s" begin="{x/320:.1f}s" repeatCount="indefinite" values=".8;0"/></circle>'
    return o+text('Senior AI engineer. Quantitative trader. More than 2,500 algorithm problems solved.',40,374,29,600)

# ---------- the rules, lit one after another ----------
def rules(R,still):
    W,H=1280,620;o=stars(R,W,H,50,still); L=['Built with AI, finished by hand.','Rarity over quantity.','Risk first. Return second.','Every piece, yours to keep.']
    for i in range(18):
        o+=flow(R,f'M-20 {n(640-i*(1.5+i*.75))}Q640 {n(430-i*(2+i*1.1))} 1300 {n(640-i*(1.5+i*.75))}',4.4-i*.13,5+i*1.7,1-i*.045,14+i*2,still)
    for i,l in enumerate(L): o+=living(l,40,104+i*98,80,14,300,850,still,i*.2,i*.2+.3,frames=9,rest=lambda k:320,tr=-1.5)
    return o

def pill(name,label):
    def draw(R,still):
        o=f'<rect x="3" y="3" width="394" height="82" rx="41"/><g fill="BG">{text(label,200,54,31,650,anchor="m")}</g>'
        return o+'NOBG'
    save(name,400,88,label,draw)

save('hero',1280,680,'The house of Cucer. Built to outlive us.',hero)
house('Holdings','What we keep.',2221,lambda R,x,y,s:solid(R,monument(),4,104,x,y+4,.3,14,s))
house('Intelligence','What we build.',2416,lambda R,x,y,s:solid(R,lattice(),4,118,x,y+4,.42,14,s))
house('Luxury','What we choose.',2610,lambda R,x,y,s:solid(R,gem(),8,138,x,y+26,.26,8,s))
house('Media','What we remember.',2805,lambda R,x,y,s:ripple(R,132,x,y+22,s))
save('build',1280,480,'What I build. Mobile: Android and iOS from one Kotlin core. AI: assistants, automation, integrations. Web: design, build, hosting, SEO.',merge)
save('years',1280,420,'2018 fashion. 2021 software. 2022 trading. 2026 the House. 3000, built to outlive us.',years)
save('rules',1280,620,'Built with AI, finished by hand. Rarity over quantity. Risk first. Return second. Every piece, yours to keep.',rules)
for a,b in[('linkedin','LinkedIn'),('newsletter','Newsletter'),('work','Work with me')]: pill(a,b)
# resolve the ink colour, and clear the ground behind the pills
for f in os.listdir(OUT):
    if not f.endswith('.svg'): continue
    p=f'{OUT}/{f}'; s=open(p).read(); ink,bg=(RED,BLACK) if '-dark' in f else (BLACK,RED)
    s=s.replace('[[','').replace(']]','') if '-light' in f else re.sub(r'\[\[.*?\]\]','',s,flags=re.S)
    if 'NOBG' in s:
        s=s.replace('NOBG','').replace(f'<rect width="400" height="88" fill="{bg}"/>','')
        if '-light' in f: s=s.replace(f'<g fill="{BLACK}">',f'<g fill="{RED}">',1).replace('fill="BG"','fill="#000"')
    s=s.replace('color="INK"',f'color="{ink}"').replace('fill="BG"',f'fill="{bg}"'); open(p,'w').write(s)
