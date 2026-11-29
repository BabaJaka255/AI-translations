import sys,subprocess,numpy as np,pickle,os
sys.path.insert(0,'tools/analysis')
import n64font
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
def line_img(idxs,scale=3,pad=12,gap=6):
  cw=16*scale+gap*scale
  im=Image.new('L',(len(idxs)*cw+2*pad,16*scale+2*pad),255)
  for n,i in enumerate(idxs):
    g=np.array(n64font.glyph(i,True))
    im.paste(Image.fromarray(((1-g)*255).astype('uint8')).resize((16*scale,16*scale),Image.NEAREST),(pad+n*cw,pad))
  return im
def ocr(idxs,tag):
  p='work/ol_%s.png'%tag; line_img(idxs).save(p)
  return subprocess.run(['tesseract',p,'-','-l','jpn','--psm','7'],capture_output=True,text=True,env=dict(os.environ,OMP_THREAD_LIMIT='1')).stdout.strip().replace(' ','')
res={}
def job(s):
  idxs=[i for i in range(s,s+8) if np.array(n64font.glyph(i,True)).sum()>0]
  t=ocr(idxs,s)
  out={}
  if len(t)==len(idxs):
    for i,c in zip(idxs,t): out[i]=c
  else:
    for i in idxs: out[i]=ocr([i],'%d_%d'%(s,i))[:1]
  return out
with ThreadPoolExecutor(4) as ex:
  for o in ex.map(job,range(0,0x520,8)): res.update(o)
pickle.dump(res,open('work/kocr2.pkl','wb'))
print(''.join(res.get(i,'_') or '?' for i in range(256)))
