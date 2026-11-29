import pickle,sys;sys.path.insert(0,'tools/analysis')
from n64tbl import dec
R=open('rom/original.z64','rb').read()
S=pickle.load(open('work/strings.pkl','rb'))
def nchars(o,L):
  s=dec(R,o,o+L-1); return len(s)
keep={}
offs=sorted(S)
for i,o in enumerate(offs):
  e=S[o]; n=nchars(o,e['len'])
  near=any(abs(o2-o)<=48 and o2!=o for o2 in offs[max(0,i-3):i+4])
  if n>=6 or (near and n>=2): keep[o]=e
print(len(keep), sum(e['len'] for e in keep.values()))
pickle.dump(keep,open('work/strings_f.pkl','wb'))
# coverage of dense regions
cov=bytearray(len(R))
for o,e in keep.items(): cov[o:o+e['len']]=b'\x01'*e['len']
for a,b in [(0xb3000,0xb5000),(0xbd800,0xc1800),(0xde800,0xdf800),(0xf8800,0xfa800),(0x10f000,0x111000),(0x1fa000,0x1fb800),(0x810800,0x821800),(0x9f7800,0x9fd000)]:
  print(hex(a),hex(b),'%.2f'%(sum(cov[a:b])/(b-a)))
# --- add unreferenced text found by n64scan.py + n64scan2.py (mecab-scored) ---
import re as _re, os as _os
if _os.path.exists('work/unref2.pkl'):
  exec(open('tools/analysis/n64strings.py').read().split('def valid_text')[0].split('R=open')[0])
  _segs={}
  for _l in open('tools/analysis/n64strings.py'):
    pass
  import importlib.util
  _src=open('tools/analysis/n64strings.py').read()
  _ns={}
  exec(_src.split('def valid_text')[0],_ns)
  SEGR={n:(a,ram) for n,a,b,ram in _ns['SEGS']}
  add=0
  for seg,o,L,t,sc in pickle.load(open('work/unref2.pkl','rb')):
    p=t.replace('<br>','')
    if o in keep: continue
    kan=len(_re.findall(r'[一-龯々]',p))
    if _re.search(r'(.)さ.さ|ておべ|におべ|ぶあ1',p): continue
    ok=(sc<=0.15 and (len(p)>=4 or (kan>=1 and len(p)>=2) or _re.fullmatch(r'[ァ-ヴー]{3,}',p)))
    if not ok: continue
    a,ram=SEGR[seg]
    keep[o]={'seg':seg,'ram':ram+(o-a),'len':L,'refs':[]}; add+=1
  pickle.dump(keep,open('work/strings_f.pkl','wb'))
  print('added unreferenced',add)
