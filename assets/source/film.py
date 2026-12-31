"""Films the profile: every particle has its own place, weight and path, and one field moves them all together.

Usage: python3 film.py PANEL FORM OUT_DIR [--still] [--frames a,b,c]
Each film lasts T seconds and ends exactly where it began.
"""
import math, sys, os, subprocess, random
import numpy as np
from numba import njit, prange
from PIL import Image, ImageDraw, ImageFont
HERE=os.path.dirname(os.path.abspath(__file__)); TAU=math.tau; T=12.; FPS=30; N=int(T*FPS)
RED=np.array([231,20,25],np.float32); BLACK=np.zeros(3,np.float32)

# ---------- drawing ----------
@njit(fastmath=True,cache=True)
def splat(buf,x,y,b):
    H,W=buf.shape
    for i in range(x.size):
        fx=x[i]-.5; fy=y[i]-.5; ix=int(math.floor(fx)); iy=int(math.floor(fy))
        if ix<0 or iy<0 or ix>=W-1 or iy>=H-1: continue
        ax=fx-ix; ay=fy-iy; v=b[i]
        buf[iy,ix]+=v*(1-ax)*(1-ay); buf[iy,ix+1]+=v*ax*(1-ay); buf[iy+1,ix]+=v*(1-ax)*ay; buf[iy+1,ix+1]+=v*ax*ay
@njit(fastmath=True,cache=True)
def disc(buf,x,y,r,b):
    """Soft round dots, for the few particles near the lens."""
    H,W=buf.shape
    for i in range(x.size):
        R=r[i]; x0=max(0,int(x[i]-R-1)); x1=min(W-1,int(x[i]+R+1)); y0=max(0,int(y[i]-R-1)); y1=min(H-1,int(y[i]+R+1))
        for yy in range(y0,y1+1):
            for xx in range(x0,x1+1):
                d=math.hypot(xx+.5-x[i],yy+.5-y[i]); a=R+.5-d
                if a>0: buf[yy,xx]+=b[i]*min(1.,a)
@njit(fastmath=True,cache=True)
def blur1(a,k):
    H,W=a.shape; r=k.size//2; o=np.empty_like(a)
    for y in range(H):
        for x in range(W):
            s=0.
            for j in range(-r,r+1):
                xx=min(W-1,max(0,x+j)); s+=a[y,xx]*k[j+r]
            o[y,x]=s
    return o
def blur(a,s):
    r=max(1,int(s*2.8)); k=np.exp(-.5*(np.arange(-r,r+1)/s)**2).astype(np.float32); k/=k.sum()
    return blur1(blur1(a,k).T.copy(),k).T
def glow(a,s,q=4):
    H,W=a.shape; h,w=H//q*q,W//q*q; m=a[:h,:w].reshape(h//q,q,w//q,q).mean((1,3)); m=blur(m,s/q)
    return np.asarray(Image.fromarray(m.astype(np.float32)).resize((W,H),Image.BICUBIC))
smooth=lambda x:(lambda c:c*c*(3-2*c))(np.clip(x,0,1))
f32=lambda a:np.asarray(a,np.float32)

# ---------- type ----------
_f={}
def font(s,w):
    k=(round(s*4),int(w/10)*10)
    if k not in _f:
        f=ImageFont.truetype(HERE+'/RHD.ttf',s); f.set_variation_by_axes([max(300,min(900,k[1]))]); _f[k]=f
    return _f[k]
class Sheet:
    def __init__(s,W,H,K): s.K=K; s.im=Image.new('L',(round(W*K),round(H*K))); s.d=ImageDraw.Draw(s.im)
    def line(s,t,x,y,size,w=500,tr=0,anchor='l',a=1):
        o=a; W=w if callable(w) else (lambda k:w); m=max(1,len(t)-1); K=s.K; fs=[font(size*K,W(i/m)) for i in range(len(t))]; ad=[f.getlength(c)/K+tr for f,c in zip(fs,t)]
        if anchor=='m': x-=(sum(ad)-tr)/2
        for c,f,a in zip(t,fs,ad): s.d.text((x*K,y*K),c,round(255*o),font=f,anchor='ls'); x+=a
        return x
    def arr(s): return np.asarray(s.im,np.float32)/255

# ---------- the field: neighbours feel the same push, so linked things move together ----------
class World:
    def __init__(s,W,H,seed,ghost=None,amp=7.):
        s.W,s.H=W,H; R=np.random.default_rng(seed); s.R=R; s.ghost=ghost; s.amp=amp
        s.waves=[(R.uniform(.004,.013)*math.cos(a),R.uniform(.004,.013)*math.sin(a),int(R.integers(1,3))*(1 if R.random()<.5 else -1),R.uniform(0,TAU),R.uniform(0,TAU)) for a in R.uniform(0,TAU,6)]
    def push(s,x,y,t,k=1.):
        """k: how light a particle is. Nothing moves at the seams, so the panels always meet."""
        e=smooth(y/90)*smooth((s.H-y)/90)*s.amp*k; dx=0;dy=0
        for kx,ky,m,p,q in s.waves:
            a=x*kx*TAU/2+y*ky*TAU/2+TAU*m*t/T+p; dx=dx+np.sin(a); dy=dy+np.cos(a*1.0+q)
        dx=dx*e*.42; dy=dy*e*.42
        if s.ghost:  # an unseen hand that wanders through the scene, parts the dust and stirs it
            gx,gy,r,p=s.ghost(t); ax=x-gx; ay=y-gy; d2=(ax*ax+ay*ay)/(r*r); f=np.exp(-d2)*p*np.minimum(1,k*1.0)*smooth(y/90)*smooth((s.H-y)/90)
            d=np.sqrt(d2)+.08; dx=dx+f*(ax/r/d*.8-ay/r/d*.75); dy=dy+f*(ay/r/d*.8+ax/r/d*.75)
        return x+dx,y+dy
class Dust:
    """Quiet particles that fill the room. Each floats on its own small loop; a few pass close to the lens."""
    def __init__(s,w,n,big=14):
        R=w.R; s.w=w; s.x=R.uniform(0,w.W,n); s.y=R.uniform(0,w.H,n); s.a=R.uniform(3,16,n); s.p=R.uniform(0,TAU,(3,n)); s.m=R.integers(1,3,n); s.b=R.random(n)**3*2.2+.22
        s.bx=R.uniform(0,w.W,big); s.by=R.uniform(80,w.H-80,big); s.br=R.uniform(2,8,big); s.bb=R.uniform(.12,.42,big); s.bp=R.uniform(0,TAU,(2,big))
    def __call__(s,t,out):
        c=TAU*t/T; x=s.x+s.a*np.sin(c*s.m+s.p[0]); y=s.y+s.a*np.cos(c+s.p[1]); x,y=s.w.push(x,y,t,1.6); out.add(x,y,s.b*(.55+.45*np.sin(c*s.m+s.p[2])),1)
        x=s.bx+26*np.sin(c+s.bp[0]); y=s.by+20*np.sin(c+s.bp[1]); x,y=s.w.push(x,y,t,2.4); out.disc(x,y,s.br,s.bb*(.7+.3*np.sin(c+s.bp[0]*2)))
class Path:
    def __init__(s,pts):
        """pts: (x, y, spread); curves leave and arrive upright. A point may be a list of raw points instead."""
        P=[]
        for a,b in zip(pts,pts[1:]):
            u=np.linspace(0,1,160,endpoint=False); m=(a[1]+b[1])/2; v=1-u
            P.append(np.stack([v**3*a[0]+3*v*v*u*a[0]+3*v*u*u*b[0]+u**3*b[0], v**3*a[1]+3*v*v*u*m+3*v*u*u*m+u**3*b[1], a[2]+(b[2]-a[2])*smooth(u)],1))
        P.append(np.array([pts[-1][:3]],float)); s.raw(np.concatenate(P))
    def raw(s,P):
        s.P=P; d=np.r_[0,np.cumsum(np.hypot(*np.diff(P[:,:2],axis=0).T))]; s.L=d[-1]; s.d=d/d[-1]; g=np.gradient(P[:,:2],axis=0); s.N=np.stack([-g[:,1],g[:,0]],1)/(np.hypot(g[:,0],g[:,1])[:,None]+1e-9); return s
    @staticmethod
    def of(P,soft=0):
        P=np.asarray(P,float)
        if soft:
            d=np.r_[0,np.cumsum(np.hypot(*np.diff(P[:,:2],axis=0).T))]; u=np.linspace(0,d[-1],900); P=np.stack([np.interp(u,d,c) for c in P.T],1); k=np.hanning(2*soft+1); k/=k.sum()
            for j in(0,1): P[:,j]=np.convolve(np.r_[2*P[0,j]-P[soft:0:-1,j],P[:,j],2*P[-1,j]-P[-2:-soft-2:-1,j]],k,'valid')
        return Path.__new__(Path).raw(P)
    def at(s,u): return [np.interp(u,s.d,c) for c in (*s.P.T[:3],*s.N.T)]
class Thread:
    """The red thread: particles spiral round one another as they travel, with bright pulses running through."""
    def __init__(s,w,path,density=17,speed=62,fade=(0,0),light=1.,wide=1.,twist=1):
        R=w.R; s.w=w; s.path=path; n=int(path.L*density); laps=max(1,round(speed*T/path.L)); s.u=R.random(n); s.m=np.where(R.random(n)<.3,laps+1,laps); s.fade=fade
        k=R.random(n); s.rho=np.where(k<.62,np.abs(R.normal(0,3.6,n)),np.where(k<.93,np.abs(R.normal(0,8.5,n)),np.abs(R.normal(0,22,n))))*wide; s.ph=R.uniform(0,TAU,n); s.tw=R.integers(1,4,n)*twist
        s.b=(R.random(n)**2.2*1.15+.16)*light*np.exp(-s.rho/34); s.c=(R.random(n)<.05)
    def __call__(s,t,out):
        u=(s.u+s.m*t/T)%1; x,y,sp,nx,ny=s.path.at(u); a=s.ph+TAU*s.tw*t/T+u*s.path.L/70; o=s.rho*np.cos(a)*sp; z=np.sin(a)
        b=s.b*np.where(np.abs(sp-.79)<.004,.32,1)*(.72+.28*z)*(1+1.5*np.exp(-((((u*s.path.L/520-2*t/T*max(1,round(s.path.L/520)))%1)-.5)/.13)**2))
        if s.fade[0]: b=b*smooth(u/s.fade[0])
        if s.fade[1]: b=b*smooth((1-u)/s.fade[1])
        x,y=s.w.push(x+nx*o,y+ny*o,t,1+s.rho/16); out.add(x,y,b,0); out.add(x[s.c],y[s.c],b[s.c]*2.6,2)
class Cloud:
    """A solid made of particles: P(n) gives points in space, spin turns it, and the skin breathes."""
    def __init__(s,w,P,cx,cy,S,pitch=.3,sym=1,turns=1,light=1.,air=.12,bob=6,yaw0=.35,loose=.10):
        R=w.R; s.w=w; s.sym=sym; P=P[:len(P)//sym]; s.P=P; n=len(P); s.cx,s.cy,s.S,s.pitch,s.spin,s.bob,s.yaw0=cx,cy,S,pitch,TAU/sym*turns,bob,yaw0
        s.p=R.uniform(0,TAU,(4,n)); s.a=.006+R.random(n)**4*.05; s.b=(R.random(n)**2*1.0+.14)*light; s.off=R.random(n)<air; s.out=R.uniform(.1,.55,n); s.m=R.integers(1,4,n); s.c=R.random(n)<.03
    def __call__(s,t,out):
        c=TAU*t/T; P=s.P; g=np.where(s.off,s.out*np.sin(c/2*1+s.p[3]/2)**2*0+s.out*(.5-.5*np.cos(c+s.p[3])),0)  # some leave the surface and come home
        X=P[:,0]*(1+g)+s.a*np.sin(c*s.m+s.p[0]); Y=P[:,1]*(1+g*.6)+s.a*np.cos(c*s.m+s.p[1])+g*.12; Z=P[:,2]*(1+g)+s.a*np.sin(c*s.m+s.p[2])
        k=np.repeat(np.arange(s.sym),len(P))*TAU/s.sym; X,Y,Z,g,sb,sc=[np.tile(v,s.sym) for v in (X,Y,Z,g,s.b,s.c)]; yaw=s.yaw0+s.spin*t/T+g*1.1+k; X,Z=X*np.cos(yaw)+Z*np.sin(yaw),Z*np.cos(yaw)-X*np.sin(yaw); q=s.pitch+.05*math.sin(c); Y,Z=Y*math.cos(q)-Z*math.sin(q),Y*math.sin(q)+Z*math.cos(q)
        k=3.6/(3.6-Z); x=s.cx+X*k*s.S; y=s.cy-Y*k*s.S+s.bob*math.sin(c); b=sb*np.clip(.62+.5*Z,.14,1.5)*(1-.75*np.minimum(1,g*2.4)); x,y=s.w.push(x,y,t,.55); out.add(x,y,b,0); out.add(x[sc],y[sc],b[sc]*2.4,2)
class Out:
    def __init__(s,W,H,K): s.K=K; s.h,s.w=round(H*K),round(W*K); s.L=[np.zeros((s.h,s.w),np.float32) for _ in range(3)]; s.D=np.zeros((s.h,s.w),np.float32); s.S=np.zeros((s.h,s.w),np.float32)
    def add(s,x,y,b,size): splat(s.L[size],f32(x)*s.K,f32(y)*s.K,f32(b))
    def disc(s,x,y,r,b): disc(s.D,f32(x)*s.K,f32(y)*s.K,f32(r)*s.K,f32(b))
    def rect(s,x,y,w,h,v,r=3):
        """A solid with soft corners, lit from above."""
        K=s.K; x0,y0,x1,y1=x*K,y*K,(x+w)*K,(y+h)*K; a,b,c,d=max(0,int(y0)-1),min(s.h,int(y1)+2),max(0,int(x0)-1),min(s.w,int(x1)+2)
        if a>=b or c>=d: return
        yy,xx=np.mgrid[a:b,c:d]+.5; q=r*K; ax=np.abs(xx-(x0+x1)/2)-(x1-x0)/2+q; ay=np.abs(yy-(y0+y1)/2)-(y1-y0)/2+q; e=np.hypot(np.maximum(ax,0),np.maximum(ay,0))+np.minimum(np.maximum(ax,ay),0)-q
        m=np.clip(.5-e,0,1)*v*(1-.22*(yy-y0)/(y1-y0)); s.S[a:b,c:d]=np.maximum(s.S[a:b,c:d],m)

# ---------- the forms ----------
def edges(E,n,R,j=.012,fill=.0):
    A=np.array([e[0] for e in E],float); B=np.array([e[1] for e in E],float); l=np.linalg.norm(A-B,axis=1); i=R.choice(len(E),n,p=l/l.sum()); u=R.random(n)[:,None]; return A[i]+(B[i]-A[i])*u+R.normal(0,1,(n,3))*(j*R.random(n)**1.5*2)[:,None]
def monument(R,n):
    k=np.minimum(4,(R.random(n)**1.35*5).astype(int)); s=.95-k*.195; y=-.78+k*.31; side=R.integers(0,4,n); u=R.uniform(-1,1,n)*s; kind=R.random(n); v=np.where(kind<.5,np.where(R.random(n)<.55,.31,0),R.random(n)*.31); top=kind>.82; w=np.where(top,s-R.random(n)*.195,s); v=np.where(top,.31,v); u=np.where((kind>.5)&(kind<.62),np.sign(u)*s,u)
    P=np.zeros((n,3)); P[:,1]=y+v; a=np.array([[0,1],[0,-1],[1,0],[-1,0]])[side]; P[:,0]=np.where(side<2,u,a[:,0]*w); P[:,2]=np.where(side<2,a[:,1]*w,u); return P+R.normal(0,.006,(n,3))
def gem(R,n):
    at=lambda i,r,y,o:(math.cos((i+o)/8*TAU)*r,y,math.sin((i+o)/8*TAU)*r); E=[];F=[]
    for i in range(8):
        A,B,C,D,Z=at(i,.56,.5,0),at(i+1,.56,.5,0),at(i,1,.14,.5),at(i+1,1,.14,.5),(0,-.95,0); E+=[(A,B),(C,D),(A,C),(B,C),(C,Z)]; F+=[(A,B,C),(B,C,D),(C,D,Z),(A,B,(0,.5,0))]
    m=int(n*.6); P=edges(E,m,R,.009); q=n-m; F=np.array(F); i=R.integers(0,len(F),q); a,b=np.sort(R.random((2,q)),0); T_=F[i]; return np.concatenate([P,T_[:,0]*a[:,None]+T_[:,1]*(b-a)[:,None]+T_[:,2]*(1-b)[:,None]])
def sphere(R,n): a=R.uniform(0,TAU,n); u=R.uniform(-1,1,n); q=np.sqrt(1-u*u); return np.stack([np.cos(a)*q,u,np.sin(a)*q],1)

class Hole:
    """A black hole. Inner particles fly, outer ones drift; the side that comes towards us burns brighter."""
    def __init__(s,w,cx,cy,S,tilt=.2,roll=-.16,n=50000):
        R=w.R; s.w=w; s.c=(cx,cy,S,tilt,roll); q=.79+R.random(n)**1.9*1.25; s.q=q; s.a=R.uniform(0,TAU,n); s.m=np.maximum(1,np.round(4.2/q**1.5+R.uniform(-.5,.5,n))); s.h=R.normal(0,1,n)*(.012+.05*(q-.79)**1.6); s.b=(R.random(n)**2*1.5+.16)*np.exp(-(q-.79)*1.15); s.p=R.uniform(0,TAU,n)
        k=int(n*.42); s.ra=R.uniform(0,TAU,k); far=R.random(k)<.55; s.rq=np.where(far,.63+R.random(k)**2.4*.5,.612+np.abs(R.normal(0,.008,k))); s.ra=np.where(far,-TAU/4+R.normal(0,.85,k),s.ra); s.rm=R.integers(1,3,k)*np.where(R.random(k)<.5,1,1); s.rb=(R.random(k)**2+.12)*np.where(far,np.exp(-(s.rq-.63)*4.2)*1.5,1.5); s.far=far; s.rp=R.uniform(0,TAU,k)
    def place(s,X,Y):
        cx,cy,S,_,r=s.c; return cx+S*(X*math.cos(r)-Y*math.sin(r)),cy+S*(X*math.sin(r)+Y*math.cos(r))
    def __call__(s,t,out):
        cx,cy,S,tilt,_=s.c; c=TAU*t/T; a=s.a+c*s.m; wob=.03*np.sin(3*s.a+c*2+s.q*5); q=s.q*(1+wob*.5); X=np.cos(a)*q; Z=np.sin(a)*q; Y=Z*math.sin(tilt)+(s.h+.02*np.sin(2*a-c*2)*(s.q-.79))*1.0
        hid=(Z<0)&(X*X+Y*Y<.605**2); arms=.62+.55*np.cos(2*(a-c*2)+np.log(s.q)*7+0)**2; b=s.b*arms*(1.05-.55*np.cos(a+.5))*np.where(hid,0,1); x,y=s.place(X,Y); x,y=s.w.push(x,y,t,.35+s.q*.5); out.add(x,y,b,0); k=s.p<.16; out.add(x[k],y[k],b[k]*2.2,2)
        a=np.where(s.far,s.ra+.16*np.sin(c*s.rm+s.rp),s.ra+c*s.rm); q=s.rq*(1+np.where(s.far,.05*np.sin(c*s.rm+s.rp*2),0)); x,y=s.place(np.cos(a)*q,np.sin(a)*q); x,y=s.w.push(x,y,t,np.where(s.far,.7,.22)); out.add(x,y,s.rb*(.8+.35*np.cos(a-2.6)),0)

class Water:
    """Drops fall from the thread; each ring that leaves carries every particle it meets."""
    def __init__(s,w,cx,cy,S,n=26000,flat=.34):
        R=w.R; s.w=w; s.c=(cx,cy,S,flat); s.q=np.sqrt(R.random(n))*1.5; s.a=R.uniform(0,TAU,n); s.b=(R.random(n)**2+.08); s.p=R.uniform(0,TAU,(2,n)); s.m=R.integers(1,3,n)
    def __call__(s,t,out):
        cx,cy,S,flat=s.c; c=TAU*t/T; h=0; 
        for j in range(4):
            z=((t/T*4-j)%4)*T/4; f=s.q-z*.21; h=h+np.exp(-(f/.10)**2)*np.exp(-z*.30)*np.cos(f*46)*smooth(z/.25)
        r=s.q+.012*np.sin(c*s.m+s.p[0])+h*.014; X=np.cos(s.a)*r; Y=np.sin(s.a)*r*flat; x=cx+X*S; y=cy+Y*S-h*S*.13; b=s.b*np.exp(-s.q*1.15)*(.34+1.9*np.maximum(0,h)+.10*np.sin(c*s.m+s.p[1]))*(1+.35*np.sin(s.a)); x,y=s.w.push(x,y,t,.45); out.add(x,y,np.maximum(0,b)*17,0)

# ---------- Red Blocks ----------
SHAPES={'O':[(0,0),(1,0),(0,1),(1,1)],'T':[(0,0),(1,0),(2,0),(1,1)],'S':[(0,0),(1,0),(1,1),(2,1)],'Z':[(1,0),(2,0),(0,1),(1,1)],'L':[(0,0),(1,0),(2,0),(2,1)],'J':[(0,0),(1,0),(2,0),(0,1)],'I':[(0,0),(1,0),(2,0),(3,0)]}
def rounds():
    exec(open(HERE+'/round.py').read(),globals()); return ROUND
class Board:
    TONE={'I':1,'O':.55,'T':.82,'S':.42,'Z':.68,'L':.92,'J':.34}
    def __init__(s,w,cx,floor,c,rows):
        s.w=w; s.g=(cx,floor,c,rows); s.R=rounds(); s.beat=.535; R=w.R; n=len(s.R); s.clear=[i*s.beat+.62 for i,(k,cs) in enumerate(s.R) if len({x for x,_ in cs})==1 and cs[0][0]==9]; m=46
        s.cells=[]; 
        for i,(k,cs) in enumerate(s.R):
            for x,y in cs: s.cells.append((i,k,x,y))
        s.v=R.normal(0,1,(len(s.cells),m,2)); s.o=R.random((len(s.cells),m,2)); s.lag=R.random((len(s.cells),m)); s.b=R.random((len(s.cells),m))**1.5+.2; s.hits=[i*s.beat+.34 for i in range(n)]
    def shake(s,t): return sum(math.exp(-z*7)*math.sin(z*34)*3.2 for z in ((t-h)%T for h in s.hits))
    def __call__(s,t,out):
        cx,fl,c,rows=s.g; first=s.clear[0]; fl=fl+s.shake(t)*.5
        px=[];py=[];pb=[]
        for q,(i,k,x,y) in enumerate(s.cells):
            t0=i*s.beat; later=t0>first; own=s.clear[0] if (y<4) else s.clear[1]; yy=y-4 if later or (y>=4 and t>first+.16) else y
            if t<t0: 
                z=(t-own)%T
            else: z=t-own
            gone=t>=own or t<t0
            X=cx+(x-5)*c; Y=fl-(yy+1)*c
            if y>=4 and not later and t>first+.16: Y-=4*c*(1-smooth((t-first-.16)/.22))
            if not gone:
                a=(t-t0)/.34
                if a<1:  # drifts across, then drops with weight
                    sp=4.5-np.mean([u for u,_ in s.R[i][1]]); sl=smooth(a/.55); X+=sp*c*(1-sl); up=(rows-1-max(v for _,v in s.R[i][1])+(4 if later else 0)); f=1-max(0,(a-.35)/.65)**2.2; Y-=up*c*f
                    if a>.45: out.rect(X+5,Y-c*2.2*(a-.4),c-10,c*2.4*(a-.4),.10,4)
                ex=own-t; fl_=1+.5*max(0,1-ex/.14); out.rect(X+1.6,Y+1.6,c-3.2,c-3.2,min(1,s.TONE[k]*fl_),4)
            elif 0<=z<2.6 and (t>=own or T-own+t<2.6):  # a finished line turns to dust and runs into the thread
                Y0=s.g[1]-((y-4 if y>=4 else y)+1)*c; u=s.o[q]; v=s.v[q]; d=np.maximum(0,z-abs(x-4.5)*.035-s.lag[q]*.12); bx=X+u[:,0]*c+v[:,0]*34*(1-np.exp(-d*3)); by=Y0+u[:,1]*c+(v[:,1]*30-46)*(1-np.exp(-d*3))+d*d*42
                e=smooth((d-.35-s.lag[q]*.5)/1.35); px.append(bx+(cx-bx)*e**1.4); py.append(np.minimum(by,s.g[1]-3)*(1-e)+(s.g[1]+16)*e); pb.append(s.b[q]*(.55+.6*s.TONE[k])*(1-smooth((d-1.7)/.6)))
        if px: x,y=s.w.push(np.concatenate(px),np.concatenate(py),t,.8); b=np.concatenate(pb); out.add(x,y,b*1.5,0); out.add(x[::9],y[::9],b[::9]*3,2)
class Arch(Thread):
    """A doorway drawn by the thread; when something lands inside, the ring of it runs along the stone."""
    def __init__(s,w,path,board=None,**k): super().__init__(w,path,**k); s.board=board
    def __call__(s,t,out):
        if s.board:
            q=s.path; P=q.P.copy(); u=1-q.d; f=sum(np.exp(-z*3.2)*np.sin((u*q.L-z*620)/34)*np.exp(-((u*q.L-z*620)/120)**2) for z in ((t-h)%T for h in s.board.hits)); P[:,:2]+=q.N*(f*9)[:,None]; keep=s.path; s.path=Path.of(P); s.path.d=keep.d; super().__call__(t,out); s.path=keep
        else: super().__call__(t,out)

# ---------- the screens ----------
def rrect(R,n,x,y,w,h,r):
    r=min(r,w/2,h/2); a,b,q=w-2*r,h-2*r,TAU*r/4; d=R.random(n)*(2*a+2*b+4*q); X=np.zeros(n);Y=np.zeros(n); at=0
    for L,f in[(a,lambda d:(x+r+d,0*d+y)),(q,lambda d:(x+w-r+np.sin(d/r)*r,y-r+np.cos(d/r)*r)),(b,lambda d:(0*d+x+w,y-r-d)),(q,lambda d:(x+w-r+np.cos(d/r)*r,y-h+r-np.sin(d/r)*r)),(a,lambda d:(x+w-r-d,0*d+y-h)),(q,lambda d:(x+r-np.sin(d/r)*r,y-h+r-np.cos(d/r)*r)),(b,lambda d:(0*d+x,y-h+r+d)),(q,lambda d:(x+r-np.cos(d/r)*r,y-r+np.sin(d/r)*r))]:
        i=(d>=at)&(d<at+L); X[i],Y[i]=f(d[i]-at); at+=L
    return X,Y
P_=lambda s,x,y,k=1:[(x+a*s,y-b*k,w*s,h*k,l) for a,b,w,h,l in[(0,0,.62,.085,1.5),(0,.14,.9,.034,.8),(0,.205,.7,.034,.6),(0,.3,1,.42,.0),(0,.79,.47,.24,1.0),(.53,.79,.47,.24,.45)]]
SCREENS=[((-.39,.82,.78,1.64,.10),(-.03,.76,.06,.06),P_(.6,-.3,.6)),((-.38,.82,.76,1.64,.18),(-.12,.76,.24,.065),P_(.58,-.29,.58)),((-1.1,.72,2.2,1.44,.07),(-1.0,.655,.14,.05),P_(1.5,-.75,.42,.92))]
class Device:
    def __init__(s,w,cx,cy,S,n=40000):
        R=w.R; s.w=w; s.g=(cx,cy,S); s.F=[]; s.b=(R.random(n)**2+.12); kind=R.random(n); pick=R.random(n)
        for (fx,fy,fw,fh,fr),cam,ui in SCREENS:
            X,Y=rrect(R,n,fx,fy,fw,fh,fr); Z=np.where(kind<.34,R.normal(0,.006,n),-R.random(n)**1.6*.16); g=1+np.where(kind<.34,0,R.random(n)**3*.05); X*=g;Y*=g
            i=kind>.5; ar=np.array([u[2]*u[3]*max(u[4],.16) for u in ui]+[cam[2]*cam[3]*1.6]); j=np.searchsorted(np.cumsum(ar)/ar.sum(),pick); B=np.array([u[:4] for u in ui]+[cam]); q=B[np.minimum(j,len(ar)-1)]; X=np.where(i,q[:,0]+R.random(n)*q[:,2],X); Y=np.where(i,q[:,1]-R.random(n)*q[:,3],Y); Z=np.where(i,.02,Z)
            c=(j==3)&i; u=R.random(n); cv=np.exp(-R.random(n)**.5*2.2)*0+(.5+.26*np.sin(u*7+fw)+.16*np.sin(u*17+1)); fill=R.random(n); X=np.where(c,q[:,0]+u*q[:,2],X); Y=np.where(c,q[:,1]-q[:,3]+q[:,3]*np.where(fill<.45,cv,cv*fill),Y); s.F.append(np.stack([X,Y,Z],1))
        s.ui=kind>.5; s.lag=R.random(n); s.p=R.uniform(0,TAU,(3,n)); s.arc=R.normal(0,1,(n,3)); s.m=R.integers(1,4,n); s.c=R.random(n)<.02; s.b=s.b*np.where(s.ui,1.0,1.15)
    def __call__(s,t,out):
        cx,cy,S=s.g; c=TAU*t/T; q=t/T*3; i=int(q)%3; f=smooth((q%1-.60-s.lag*.17)/.23); P=s.F[i]+(s.F[(i+1)%3]-s.F[i])*f[:,None]; e=np.sin(math.pi*f)[:,None]; P=P+s.arc*e*np.array([.10,.13,.22])+np.stack([-(P[:,1]),P[:,0],0*f],1)*e*.35
        P=P+.006*np.sin(c*s.m+s.p).T; yaw=.40*math.sin(c+.6); X=P[:,0]*math.cos(yaw)+P[:,2]*math.sin(yaw); Z=P[:,2]*math.cos(yaw)-P[:,0]*math.sin(yaw); Y=P[:,1]*math.cos(.06)-Z*math.sin(.06); k=4/(4-Z); x=cx+X*k*S; y=cy-Y*k*S+5*math.sin(c*2); b=s.b*np.clip(.85+.5*Z,.3,1.4); x,y=s.w.push(x,y,t,.32); out.add(x,y,b*.95,0); out.add(x[s.c],y[s.c],b[s.c]*2,2)
class Horizon:
    """The edge of a world, with air above it."""
    def __init__(s,w,cx,top,rad,n=60000,span=None):
        R=w.R; s.w=w; s.g=(cx,top,rad); W=span or w.W; s.x=R.uniform(-60,w.W+60,n); k=R.random(n); s.h=np.where(k<.42,np.abs(R.normal(0,1.6,n)),np.where(k<.8,R.exponential(16,n),R.exponential(62,n))); s.b=(R.random(n)**2+.1)*np.where(k<.42,1.1,np.exp(-s.h/75)*.75); s.p=R.uniform(0,TAU,(2,n)); s.m=R.integers(1,3,n); s.W=w.W+120
    def __call__(s,t,out):
        cx,top,rad=s.g; c=TAU*t/T; x=(s.x+60+s.W*t/T*0+18*np.sin(c*s.m+s.p[0]))-60; y=top+rad-np.sqrt(np.maximum(0,rad*rad-(x-cx)**2))-s.h*(1+.25*np.sin(c*s.m+s.p[1])+.25*np.sin(x*.012+c*2)); px,py=s.w.push(x,y,t,np.minimum(2,s.h/20)); out.add(px,np.where(s.h<4,y,py),s.b,0)

# ---------- the panels: (width, height), the way of the thread, what stands in it, what it says ----------
def fan(w,cx,y0,y1,yout,H,out,R):
    """Light enters the stone as one line and leaves it as many."""
    L=[]
    for j in range(7):
        a=(j-3)/3; L.append((Path([(cx,y0,.3),(cx+a*yout*.8,y0+yout*.55,.5),(cx,y1,.4),(out,min(H-40,y1+210),1),(out,H,1)]),dict(density=4.6,light=1.0,wide=.7)))
    return L
def helix(cx,cy,rx,ry,h,x_in,x_out,H,turns=1.5):
    """Round the monument, once and a half, on the way down."""
    a=np.linspace(-TAU/4,-TAU/4+TAU*turns,420); k=np.linspace(0,1,420); e=np.sin(k*math.pi)**.55; X=cx+np.cos(a)*rx*e; Y=cy-h/2+h*k+np.sin(a)*ry*e+ry*(1-e)*0
    top=Path([(x_in,0,1),(X[0],Y[0],.8)]).P; bot=Path([(X[-1],Y[-1],.8),(x_out,H,1)]).P; return Path.of(np.concatenate([top[:-1],np.stack([X,Y,np.where(np.sin(a)<-.05,.79,.8)],1),bot[1:]]),14)
def rise(k): return 300+520*k**2
def hand(cx,cy,ax,ay,r,p,m=(1,2)): return lambda t:(cx+ax*math.sin(TAU*m[0]*t/T),cy+ay*math.sin(TAU*m[1]*t/T+.8),r,p)
def texts(sh,x,y,s,head,over,sub,ds,small=None):
    if over: sh.line(over,x+3,y-s*.98,s*.40,500)
    sh.line(head,x,y,s,rise,tr=-s*.02); yy=y+ds*1.98
    if small: sh.line(small,x+4,yy,ds*1.16,620); yy+=ds*1.75
    for l in sub: sh.line(l,x+4,yy,ds,500); yy+=ds*1.36
    return yy
def pillbox(o,sh,x,y,t,s): w=font(s*4,650).getlength(t)/4+s*2.1; o.append((x,y,w,s*2.1)); return (t,x+w/2,y+s*1.4,s)

def panel(name,form):
    W_=form=='wide'; W=1280 if W_ else 720; pills=[]; keys=[]; live=None; E=[]; extra=None
    def go(H,seed,ghost=None,amp=7.,dust=2400): w=World(W,H,seed,ghost,amp); E.append(Dust(w,int(dust*W*H/1e6),int(W*H/7e4))); return w
    if name=='time':
        H=184 if W_ else 176; w=go(H,2,lambda t:(place(clock(t)[0],W),70,90,20*clock(t)[1]),4.); E.append(Ruler(w,4 if W_ else 6,160 if W_ else 90,8)); text=lambda sh:None
        def live(l,t):
            q,k=clock(t); X=place(q,W); i=min(4,int(q)); f=q-i; yr=str(round(YEARS[max(0,i)]+(YEARS[min(5,i+1)]-YEARS[max(0,i)])*f)); s=42 if W_ else 38
            if k>.02: l.line(yr,X,112,s,300+420*k*(1-min(1,abs(q-round(q))*3)) if 0 else 520,anchor='m',a=k)
            for j,n in enumerate(NAMES): near=math.exp(-((q-j-1)/.33)**2); l.line(n,place(j+1,W),156 if W_ else 148,34 if W_ else 29,420+440*near,anchor='m')
    elif name=='hero':
        H=890 if W_ else 1230; hx,hy,S,out=(866,322,292,960) if W_ else (392,330,226,660); w=go(H,3,hand(hx,hy,S*1.35,S*.42,S*.36,34)); E.append(Hole(w,hx,hy,S))
        E.append(Thread(w,Path([(hx+S*1.02,hy-S*.02,7.5),(out+(34 if W_ else 0),hy+S*.98,2.1),(out,H-60,1),(out,H,1)]),density=26,fade=(.22,0)))
        ty,ts=((474,600),130) if W_ else ((690,808),122)
        def text(sh): 
            if W_: sh.line('Some build for the year. We build for generations.',44,672,36,560); sh.line('Senior AI engineer. Quantitative trader.',44,724,36,430)
            else:
                for i,(l,v) in enumerate([('Some build for the year.',580),('We build for generations.',580),('Senior AI engineer.',430),('Quantitative trader.',430)]): sh.line(l,42,888+i*52+(16 if i>1 else 0),40,v)
        keys=[pillbox(pills,None,44 if W_ else 42,762 if W_ else 1094,'Enter the house',33 if W_ else 38)]
        live=[('The house',40 if W_ else 38,ty[0],ts,lambda k:300+260*k**2,0),('of Cucer.',40 if W_ else 38,ty[1],ts,lambda k:300+420*k**2,.10)]
    elif name=='holdings':
        H=700 if W_ else 1170; cx,cy,S=(940,360,172) if W_ else (360,350,168); w=go(H,11,hand(cx,cy,S*1.2,S*.7,S*.42,24)); E.append(Cloud(w,monument(w.R,60000),cx,cy+18,S,.34,4,1,light=1.9))
        P=helix(cx,cy+16,S*1.62,S*.42,S*1.9,960,960,H) if W_ else helix(cx,cy+16,S*1.62,S*.42,S*1.9,660,664,640)
        if not W_: P=Path.of(np.concatenate([P.P[:-1],Path([(664,640,1),(660,H,1)]).P]))
        E.append(Thread(w,P,density=16)); text=lambda sh:texts(sh,40 if W_ else 38,330 if W_ else 840,122 if W_ else 116,'Holdings','Cucer',['Private capital, proprietary trading,','long-term ownership.'] if W_ else ['Private capital,','proprietary trading,','long-term ownership.'],33 if W_ else 38,'Holdings that outlive us.')
    elif name=='intelligence':
        H=860 if W_ else 1380; cx,cy,S=(322,400,262) if W_ else (360,390,288); w=go(H,5,hand(cx,cy,S*1.1,S*.9,S*.34,18)); a=960 if W_ else 660; E.append(Thread(w,Path([(a,0,1),(cx,cy-S*.86,1)]),fade=(0,.06)))
        E.append(Thread(w,Path([(cx,cy+S*.86,1),(cx,H-90,1),(320,H,1)]) if W_ else Path([(cx,cy+S*.86,1),(660,820,1),(660,H,1)]),fade=(.06,0))); E.append(Device(w,cx,cy,S,52000))
        x,y=(650,330) if W_ else (38,890); ds=33 if W_ else 38; L=['Android and iOS apps, websites,','Kotlin Multiplatform, AI assistants,','automation and integrations.'] if W_ else ['Android and iOS apps,','Kotlin Multiplatform, websites,','AI assistants, automation.']
        def text(sh): texts(sh,x,y,112,'Intelligence','Cucer',L,ds,'Intelligence that outlives us.')
        keys=[pillbox(pills,None,x+2,y+ds*(1.98+1.75+1.36*len(L)-.45),'See the app',ds)]
    elif name=='red-blocks':
        H=860 if W_ else 1430; cx,fl,c,rows=(960,745,42,12) if W_ else (360,850,46,12); r=5*c+18; top=fl-rows*c; sp=top+math.sqrt(r*r-(5*c)**2); w=go(H,8,None,3.); b=Board(w,cx,fl,c,rows); a=320 if W_ else 660; ap=sp-r
        E.append(Thread(w,Path([(a,0,1),(cx,ap,1)])))
        for q in(-1,1):
            u=np.linspace(0,TAU/4,160); X=np.r_[cx+q*r*np.sin(u),np.full(120,cx+q*r),np.linspace(cx+q*r,cx,120)]; Y=np.r_[sp-r*np.cos(u),np.linspace(sp,fl+16,120),np.full(120,fl+16)]; E.append(Arch(w,Path.of(np.stack([X,Y,np.full(X.size,.62)],1)),b,density=9))
        o=960 if W_ else 660; E.append(Thread(w,Path([(cx,fl+16,1),(o,H-(1 if W_ else 470),1),(o,H,1)]))); E.append(b)
        x,y=(40,400) if W_ else (38,1105); ds=33 if W_ else 38; L=['A falling blocks game in one colour.','Android, iOS, desktop and web.'] if W_ else ['A falling blocks game','in one colour. Android, iOS,','desktop and web.']
        text=lambda sh:texts(sh,x,y,122 if W_ else 114,'Red Blocks','Made by Intelligence',L,ds); keys=[pillbox(pills,None,x+2,y+ds*(1.98+1.36*len(L)-.35),'See the code',ds)]
    elif name=='luxury':
        H=720 if W_ else 1130; cx,cy,S=(326,330,206) if W_ else (360,330,206); w=go(H,21,hand(cx,cy,S*1.3,S*.8,S*.40,24)); a=960 if W_ else 660; o=330 if W_ else 660; E.append(Thread(w,Path([(a,0,1),(cx,cy-S*.5,.7)]),fade=(0,.05))); E.append(Cloud(w,gem(w.R,52000),cx,cy+10,S,.24,8,1,light=1.5))
        for P,k in fan(w,cx,cy-S*.45,cy+S*.98,S,H,o,w.R): E.append(Thread(w,P,fade=(.10,0),**k))
        text=lambda sh:texts(sh,650 if W_ else 38,310 if W_ else 800,122 if W_ else 116,'Luxury','Cucer',['Rare and pre-owned luxury pieces.','Jewelry with character.'] if W_ else ['Rare and pre-owned','luxury pieces.','Jewelry with character.'],33 if W_ else 38,'Luxury that outlives us.')
    elif name=='media':
        H=700 if W_ else 1090; cx,cy,S=(930,390,240) if W_ else (360,380,226); w=go(H,34,hand(cx,cy,S*1.2,S*.4,S*.34,14)); a=330 if W_ else 660; o=950 if W_ else 660; E.append(Thread(w,Path([(a,0,1),(cx,150,.8),(cx,cy-6,.45)]),fade=(0,.05))); E.append(Water(w,cx,cy,S)); E.append(Thread(w,Path([(cx,cy+S*.36,2.6),(o,H-(60 if W_ else 430),1),(o,H,1)]),fade=(.2,0)))
        text=lambda sh:texts(sh,40 if W_ else 38,330 if W_ else 770,122 if W_ else 116,'Media','Cucer',['Brand films, founder stories,','newsletters and books.'],33 if W_ else 38,'Seconds that outlive us.')
    elif name=='rules':
        H=640 if W_ else 1010; a=950 if W_ else 660; o=1196 if W_ else 660; w=go(H,55,hand(W/2,H/2,W*.42,H*.36,120,30),7,2600); E.append(Thread(w,Path([(a,0,1),(o,150,1),(o,H,1)]))); text=lambda sh:None
        L=['Built with AI, finished by hand.','Rarity over quantity.','Risk first. Return second.','Every piece, yours to keep.'] if W_ else ['Built with AI,','finished by hand.','Rarity','over quantity.','Risk first.','Return second.','Every piece,','yours to keep.']
        live=[(l,40 if W_ else 38,(210+i*108) if W_ else 190+i*78+(i//2)*36,84 if W_ else 72,lambda k:320,i*.62/len(L)) for i,l in enumerate(L)]
    elif name=='door':
        H=860 if W_ else 1260; cx,fl,r=(960,640,150) if W_ else (360,560,150); a=1196 if W_ else 660; w=go(H,89,hand(cx,fl-190,260,120,90,26)); sp=250 if W_ else 230; top=sp-r
        E.append(Thread(w,Path([(a,0,1),(cx,top,1)])))
        for q in(-1,1):
            u=np.linspace(0,TAU/4,160); X=np.r_[cx+q*r*np.sin(u),np.full(200,cx+q*r)]; Y=np.r_[sp-r*np.cos(u),np.linspace(sp,fl+20,200)]; E.append(Thread(w,Path.of(np.stack([X,Y,np.full(X.size,.8)],1)),density=17,fade=(0,.04)))
        E.append(Sun(w,cx,fl-118,112,(cx,r-16,sp,fl))); E.append(Beam(w,cx,fl+4,r-10,H)); E.append(Horizon(w,cx if W_ else 360,fl-2,2600 if W_ else 1500))
        ds=33 if W_ else 38; x,y=(40,300) if W_ else (38,860)
        def text(sh):
            sh.line('The door',x,y,122 if W_ else 116,rise,tr=-2.4)
            for i,l in enumerate(['For founders, brands and collectors','who think in decades, not quarters.'] if W_ else ['For founders, brands','and collectors who think','in decades, not quarters.']): sh.line(l,x+4,y+ds*1.75+i*ds*1.36,ds,540)
        keys=[pillbox(pills,None,x+2,y+ds*(1.75+1.36*(2 if W_ else 3)-.35),'Message me',ds)]
    return W,H,E,text,live,pills,keys,w
YEARS=[2026,2221,2416,2610,2805,3000]; NAMES=['Holdings','Intelligence','Luxury','Media']
def clock(t):
    """Time rests at every company, then moves on to the next. Returns its place (0 to 5) and its strength."""
    t=(t+.9)%T; at=.9
    if t<.9: return smooth((t/.9)*.5+.5)*2-1,smooth(t/.6)
    for i in range(1,5):
        if t<at+1.8: return float(i),1.
        at+=1.8; d=1. if i<4 else .9
        if t<at+d:
            q=(t-at)/d; return (i+float(smooth(q)),1.) if i<4 else (4+float(smooth(q*.5)*2),float(smooth((1-q)/.6)))
        at+=d
    return 5.,0.
class Ruler:
    """The line of time: marks that rise as the present passes under them."""
    def __init__(s,w,x0,n,step): s.w=w; s.g=(x0,n,step); s.k=w.R.uniform(.8,1.2,n)
    def __call__(s,t,out):
        x0,n,step=s.g; q,k=clock(t); X=place(q,s.w.W); s.X=X
        for i in range(n):
            x=x0+i*step; d=(x-X)/(s.w.W*.034); e=math.exp(-d*d)*k; h=11+44*e+1.6*math.sin(TAU*t/T*2+i*.35)*s.k[i]; out.rect(x-1,0,2,h,.42+.58*e,1)
        out.rect(X-1.7,0,3.4,66*k+.01,k,1.5)
def place(q,W): return W*(q-.5)/4
class Sun:
    def __init__(s,w,cx,cy,r,door,n=52000):
        R=w.R; s.w=w; s.g=(cx,cy,r,door); s.P=sphere(R,n)*np.where(R.random(n)<.8,1,1+R.random(n)**2.5*.5)[:,None]; s.b=(R.random(n)**1.6+.2); s.p=R.uniform(0,TAU,(2,n)); s.m=R.integers(1,3,n)
    def __call__(s,t,out):
        cx,cy,r,(dx,dw,sp,fl)=s.g; c=TAU*t/T; a=c; P=s.P; X=P[:,0]*math.cos(a)+P[:,2]*math.sin(a); Z=P[:,2]*math.cos(a)-P[:,0]*math.sin(a); Y=P[:,1]; g=1+.008*np.sin(5*X+c*2)*np.cos(4*Y-c); x=cx+X*r*g; y=cy-Y*r*g+10*math.sin(c); b=s.b*(.75+.35*np.sin(7*X+3*Y+c*2)*np.sin(6*Y-c))*np.where(Z>-.2,1,.35)
        k=(np.abs(x-dx)<dw)&(y<fl)&(y>sp-dw); x,y=s.w.push(x,y,t,.3); out.add(x[k],y[k],b[k]*1.5,0)
class Beam:
    """What the open door lets out onto the ground."""
    def __init__(s,w,cx,y,hw,H,n=17000): R=w.R; s.w=w; s.g=(cx,y,hw,H); s.u=R.random(n); s.v=R.uniform(-1,1,n); s.b=R.random(n)**2+.1; s.m=R.integers(1,3,n); s.p=R.uniform(0,TAU,n)
    def __call__(s,t,out):
        cx,y,hw,H=s.g; u=(s.u+s.m*t/T)%1; c=TAU*t/T; Y=y+(H-y)*u**1.25; X=cx+s.v*(hw+u*150)+u*60*np.sin(c+s.p)*.2; out.add(X,Y,s.b*(1-u)**1.7*(.75+.4*np.sin(c*2+s.v*9))*3.4,0)

def wave(k,t,at):
    """The light that passes over a line of words."""
    q=((t/T-at)%1)/.34*1.7-.35; return math.exp(-((k-q)/.2)**2)
STOPS=[]
def film(name,form,out,still=False,frames=None):
    W,H,E,text,live,pills,keys,w=panel(name,form); K=1.0; o=Out(W,H,K); sh=Sheet(W,H,K); text(sh); base=sh.arr(); ink=Sheet(W,H,K)
    for t_,x,y,s in keys: ink.line(t_,x,y,s,650,anchor='m')
    ink=ink.arr(); quiet=np.clip(glow(np.maximum(base,0),9*K)*2.6,0,1)
    def frame(t):
        for a in (*o.L,o.D,o.S): a[:]=0
        for e in E: e(t,o)
        q=.84; d=blur(o.L[0],.50*q)*.62+blur(o.L[1],.62*q)*1.15+blur(o.L[2],1.05*q)*3.1; d*=1/(K*K)*1.45
        tx=base
        if live:
            l=Sheet(W,H,K)
            if callable(live): live(l,t)
            for (s_,x,y,s,rest,at) in ([] if callable(live) else live): l.line(s_,x,y,s,lambda k:rest(k)+(880-rest(k))*wave(k,t,at),tr=-s*.02)
            tx=np.maximum(base,l.arr()); qq=np.clip(glow(tx,9*K)*2.6,0,1)
        else: qq=quiet
        d=d*(1-.72*qq)+blur(o.D,1.6*K)*(1-.5*qq); g=glow(d,7*K)*.55+glow(d,26*K,8)*.40; v=1-np.exp(-(d*1.55+g)); v=np.maximum(v,o.S); 
        p=Out(W,H,K) if pills else None
        if pills:
            for x,y,ww,h in pills: p.rect(x,y,ww,h,1.12,h/2)
            v=np.maximum(v*(1-np.clip(p.S,0,1)),np.clip(p.S*1.2,0,1))*(1-ink)
        return np.maximum(v,tx if not pills else tx*(1-ink))
    return frame,(o.w,o.h)
def paint(v,theme):
    a,b=(BLACK,RED) if theme!='light' else (RED,BLACK); return np.clip(a+(b-a)*v[...,None]+.5,0,255).astype(np.uint8)
_c={}
def shot(a):
    n,f,i=a
    if (n,f) not in _c: _c[n,f]=film(n,f,None)[0]
    return (np.clip(_c[n,f](i/FPS),0,1)*255+.5).astype(np.uint8).tobytes()
if __name__=='__main__':
    name,form,out=sys.argv[1:4]; fr,(w,h)=film(name,form,out)
    if '--frames' in sys.argv:
        for i in sys.argv[sys.argv.index('--frames')+1].split(','): v=fr(float(i)); Image.fromarray(paint(v,'dark')).save(f'{out}/{name}-{form}-{i}.png')
        if '--light' in sys.argv: Image.fromarray(paint(v,'light')).save(f'{out}/{name}-{form}-{i}-light.png')
    else:
        from multiprocessing import Pool
        with Pool(3) as p: parts=p.imap(shot,[(name,form,i) for i in range(N)],8); raw=open(f'{out}/{name}-{form}.gray','wb'); [raw.write(x) for x in parts]; raw.close()
        open(f'{out}/{name}-{form}.size','w').write(f'{w} {h}'); v=fr(3.2 if name=='time' else 5.2)
        for th in('dark','light'):
            im=Image.fromarray(paint(v,th))
            for k in (range(4) if name=='time' else [None]): (im if k is None else im.crop((k*w//4,0,(k+1)*w//4,h))).save(f'{out}/{name}{"" if k is None else k+1}-{form}-{th}.webp',quality=82,method=5)
