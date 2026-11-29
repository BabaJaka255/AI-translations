import gzip,io
from PIL import PcfFontFile, Image
def load(path):
    f=PcfFontFile.PcfFontFile(io.BytesIO(gzip.open(path).read()) if path.endswith('.gz') else open(path,'rb'))
    gl={}
    for ch in range(32,127):
        g=f.glyph[ch]
        if g is None: continue
        (dx,dy),(x0,y0,x1,y1),(a,b,c,d),im=g
        gl[chr(ch)]=(dx,(x0,y0,x1,y1),im)
    return gl
