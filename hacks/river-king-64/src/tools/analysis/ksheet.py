import pickle,sys,numpy as np
sys.path.insert(0,'tools/analysis')
import n64font
from PIL import Image,ImageDraw,ImageFont
final,unsure=pickle.load(open('work/kcomb.pkl','rb'))
m2=pickle.load(open('work/kmatch2.pkl','rb'));o=pickle.load(open('work/kocr2.pkl','rb'))
F=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',34,index=0)
Fs=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',16,index=0)
def sheet(start,n=96,cols=12,path=None):
  cw,ch=104,66
  im=Image.new('RGB',(cols*cw,(n//cols)*ch),(255,255,255));d=ImageDraw.Draw(im)
  for k in range(n):
    i=start+k
    if i>=0x520: break
    x0=(k%cols)*cw;y0=(k//cols)*ch
    g=np.array(n64font.glyph(i,True))
    gi=Image.fromarray(((1-g)*255).astype('uint8')).resize((48,48),Image.NEAREST)
    im.paste(gi.convert('RGB'),(x0+2,y0+2))
    c=final.get(i)
    if c: d.text((x0+54,y0+2),c,font=F,fill=(0,0,160))
    else:
      cs=(o.get(i) or '')[:1]+''.join(x[0] for x in m2[i][:3]) if m2.get(i) else ''
      d.text((x0+52,y0+4),cs[:2],font=Fs,fill=(200,0,0)); d.text((x0+52,y0+24),cs[2:4],font=Fs,fill=(200,0,0))
    d.text((x0+2,y0+51),'%03X'%i,font=Fs,fill=(120,120,120))
    d.rectangle([x0,y0,x0+cw-1,y0+ch-1],outline=(200,200,200))
  im.save(path)
s=int(sys.argv[1],16); sheet(s,path='work/ks_%03X.png'%s)
