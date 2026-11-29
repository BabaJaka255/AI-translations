import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from hudpcf import load
from PIL import Image
TER='/usr/share/fonts/X11/misc/ter-u12n_iso-8859-1.pcf.gz'
def bitmap_font(path, base=10):
    gl=load(path); out={}
    for c,(dx,(x0,y0,x1,y1),im) in gl.items():
        # place into a cell of height 12 with baseline at row `base`
        W=max(dx,1); cell=[[0]*W for _ in range(14)]
        if im.size[0]:
            px=im.load()
            for yy in range(im.size[1]):
                for xx in range(im.size[0]):
                    if px[xx,yy]:
                        X=xx+x0; Y=base+y0+yy
                        if 0<=X<W and 0<=Y<14: cell[Y][X]=1
        cols=[x for x in range(W) if any(cell[y][x] for y in range(14))]
        if not cols: out[c]=[[0]*3 for _ in range(14)]; continue
        a,b=min(cols),max(cols)
        out[c]=[row[a:b+1] for row in cell]
    return out
def condense(font):
    # drop one interior column from glyphs 5+ wide (choose column most similar to neighbour)
    out={}
    for c,g in font.items():
        w=len(g[0])
        if w>=5 and c not in 'mwMW':
            best=None
            for k in range(1,w-1):
                diff=sum(g[y][k]!=g[y][k-1] for y in range(len(g)))+sum(g[y][k]!=g[y][k+1] for y in range(len(g)))
                if best is None or diff<best[0]: best=(diff,k)
            k=best[1]; out[c]=[row[:k]+row[k+1:] for row in g]
        else: out[c]=g
    return out
def measure(font,text,gap=1,space=3):
    w=0
    for i,c in enumerate(text):
        w+= space if c==' ' else len(font[c][0])
        if i<len(text)-1 and c!=' ' and text[i+1]!=' ': w+=gap
    return w
def render(font,text,gap=1,space=3):
    W=measure(font,text,gap,space); H=len(next(iter(font.values())))
    rows=[[0]*W for _ in range(H)]; x=0
    for i,c in enumerate(text):
        if c==' ': x+=space; continue
        g=font[c]
        for y in range(H):
            for k,v in enumerate(g[y]):
                if v: rows[y][x+k]=1
        x+=len(g[0])
        if i<len(text)-1 and text[i+1]!=' ': x+=gap
    return rows
