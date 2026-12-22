"""check_wall_steps.py <spec.json> [at.log pattern ...]

Finds corners of one wall that stand 0.4 to 9 units past the face of the wall they join, where a ball can roll along that face. A ball (radius 25)
that meets such a step is thrown off its line: 2.2 units turn it by about 24 degrees of contact angle, 30 degrees in the path (lesson 91,
Elvira's right orbit: 16 of 16 balls ran between the bats). The step is too small to see in a collision picture.

With test logs it also counts the real balls that passed each place in that direction, and how many of them turned by more than 12 degrees there.
Fix a step when real balls turn there; one that no ball meets can stay. Targets, ramps and the plunger lane are not checked. Standard library only.

    python -I -X utf8 check_wall_steps.py titles/ehoh/spec.json "F:/Spike2/builder/elvira/build/<rev>/**/at.log"
"""
import json,sys,math,glob,re,collections

def sd(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]; q=dx*dx+dy*dy; u=0 if q==0 else max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/q)); return math.hypot(p[0]-a[0]-u*dx,p[1]-a[1]-u*dy)
class Poly:
    def __init__(s,c): s.c=[tuple(map(float,p)) for p in c]
    def edges(s): return list(zip(s.c,s.c[1:]+s.c[:1]))
    def inside(s,p):
        r=False
        for a,b in s.edges():
            if (a[1]>p[1])!=(b[1]>p[1]) and p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0]: r=not r
        return r
    def dist(s,p): return 0. if s.inside(p) else min(sd(p,a,b) for a,b in s.edges())
    def deep(s,p): return s.inside(p) and min(sd(p,a,b) for a,b in s.edges())>.05
class Caps:
    def __init__(s,seg,r): s.seg=seg; s.r=r; s.c=[]
    def dist(s,p): return max(0.,min(sd(p,a,b) for a,b in s.seg)-s.r)
    def deep(s,p): return s.dist(p)==0. and min(sd(p,a,b) for a,b in s.seg)<s.r-.05
def thick(g,w):
    l=[];r=[]
    for k,p in enumerate(g):
        d=[]
        if k: d.append((g[k-1],p))
        if k<len(g)-1: d.append((p,g[k+1]))
        n=[(-(b[1]-a[1])/math.dist(a,b),(b[0]-a[0])/math.dist(a,b)) for a,b in d]; m=(sum(x[0] for x in n)/len(n),sum(x[1] for x in n)/len(n)); q=m[0]**2+m[1]**2; m=(m[0]/q,m[1]/q)
        l.append((p[0]+m[0]*w/2,p[1]+m[1]*w/2)); r.append((p[0]-m[0]*w/2,p[1]-m[1]*w/2))
    return Poly(l+r[::-1])
def gap(A,B): return min(min(A.dist(v) for v in B.c),min(B.dist(v) for v in A.c))
spec=json.load(open(sys.argv[1],encoding='utf-8'))
S=[]
for p in spec['parts']:
    if p.get('collidable') is False: continue
    lo,hi=p.get('height_bottom',0),p.get('height',50)
    if p['type']=='wall':
        if lo>40 or hi<15: continue
        pts=p.get('points')
        if p.get('guide'): g=thick([tuple(x) for x in p['guide']],p.get('thick',4))
        elif pts and len(pts)>2: g=Poly(pts)
        else: continue
    elif p['type']=='post': g=Caps([((p['x'],p['y']),(p['x'],p['y']))],p.get('radius',8)+p.get('ring',0))
    elif p['type']=='rubber' and p.get('posts') and len(p['posts'])>1:
        q=[tuple(x) for x in p['posts']]; g=Caps(list(zip(q,q[1:]+q[:1])) if len(q)>2 else [(q[0],q[1])],p.get('post_r',8)+1)
    else: continue
    S.append((p['name'],p['type'],g))
R=25.; out=[]
def corners(g): return g.c
def ccw(c): return sum((b[0]-a[0])*(b[1]+a[1]) for a,b in zip(c,c[1:]+c[:1]))<0
for na,ta,A in S:
    if ta!='wall': continue
    c=corners(A); c=c if ccw(c) else c[::-1]
    for a,b in zip(c,c[1:]+c[:1]):
        L=math.dist(a,b)
        if L<12: continue
        t=((b[0]-a[0])/L,(b[1]-a[1])/L); n=(t[1],-t[0])   # outward for ccw in this winding
        m=((a[0]+b[0])/2+n[0]*.5,(a[1]+b[1])/2+n[1]*.5)
        if A.inside(m): n=(-n[0],-n[1])
        for nb,tb,B in S:
            if nb==na or tb!='wall' or gap(A,B)>6: continue
            for v in corners(B):
                h=(v[0]-a[0])*n[0]+(v[1]-a[1])*n[1]; s=(v[0]-a[0])*t[0]+(v[1]-a[1])*t[1]
                if not(.4<h<9) or s<-6 or s>L+6: continue
                if any(x is not B and x.deep(v) for _,_,x in S): continue
                w=math.sqrt(R*R-(R-h)**2)
                for sg in(1,-1):       # the ball comes along +t (sg 1) or -t
                    f=s-sg*w; C=(a[0]+t[0]*f+n[0]*R,a[1]+t[1]*f+n[1]*R)
                    if f<2 or f>L-2: continue                          # it must still lie on this face
                    P=C
                    if any(x.dist(P)<R-.35 for _,_,x in S): continue    # another part is in the way
                    back=(C[0]-sg*t[0]*12,C[1]-sg*t[1]*12)
                    if any(x.dist(back)<R-.6 for _,_,x in S): continue   # the ball can't come from there
                    if not(20<C[0]<930 and 0<C[1]<1900): continue
                    out.append((round(math.degrees(math.acos(1-h/R))),round(h,1),na,nb,(round(v[0],1),round(v[1],1)),(round(C[0]),round(C[1])),(round(sg*t[0],2),round(sg*t[1],2)),v))
seen=set(); res=[]
for o in sorted(out,key=lambda o:-o[0]):
    k=(o[3],o[4],round(o[5][0]/6),round(o[5][1]/6))
    if k in seen: continue
    seen.add(k); res.append(o)
hits=collections.Counter(); turn=collections.defaultdict(list)
if len(sys.argv)>2:
    for f in sys.argv[2:]:
        for g in glob.glob(f,recursive=True):
            P=[(float(m[1]),float(m[2]),float(m[3]),float(m[4])) for m in re.finditer(r'AT ([\d.]+)s TR (-?[\d.]+),(-?[\d.]+),(-?[\d.]+)',open(g,encoding='utf-8',errors='replace').read())]
            for i in range(2,len(P)-2):
                p=P[i]
                if p[3]>15: continue
                for k,o in enumerate(res):
                    if abs(p[1]-o[5][0])<14 and abs(p[2]-o[5][1])<14:
                        u=(P[i][1]-P[i-2][1],P[i][2]-P[i-2][2]); w=(P[i+2][1]-P[i][1],P[i+2][2]-P[i][2])
                        if math.hypot(*u)<4 or math.hypot(*w)<4 or P[i+2][0]-P[i-2][0]>.12: continue
                        d=math.degrees(math.atan2(u[0]*w[1]-u[1]*w[0],u[0]*w[0]+u[1]*w[1]))
                        if u[0]*o[6][0]+u[1]*o[6][1]>.8*math.hypot(*u): turn[k].append((g,round(P[i][0],1),d))
for k,o in enumerate(res):
    T={}
    for g,t,d in turn[k]:
        q=(g,round(t)); T[q]=max(T.get(q,0),abs(d))
    print('turn %2d deg, step %.1f: ball along %s meets corner %s of %s; ball at %s moving %s'%(o[0],o[1],o[2],o[4],o[3],o[5],o[6])+('| real balls %d, turned more than 12 degrees: %d'%(len(T),sum(1 for v in T.values() if v>12)) if len(sys.argv)>2 else '| no logs given'))
print(len(res),'steps')
