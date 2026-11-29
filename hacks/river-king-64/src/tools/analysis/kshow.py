import sys,pickle,json,glob
sys.path.insert(0,'tools/analysis')
from n64font import glyph
from n64tbl import S
K=pickle.load(open('tables/ktable.pkl','rb'))
R=open('rom/original.z64','rb').read()
ents=[]
for f in glob.glob('script/*.json'):
  for e in json.load(open(f))['entries']:
    if not e['notes'].startswith('SKIP'): ents.append(e)
def ctx(k,n=3):
  out=[]
  for e in ents:
    o=int(e['offset'],16); end=o+e['length']-1; s='';hit=-1
    while o<end:
      c=R[o]
      if 0xf0<=c<=0xf5:
        kk=((c-0xf0)<<8)|R[o+1]; 
        if kk==k: hit=len(s); s+='【'+K[kk]+'】'
        else: s+=K[kk]
        o+=2; continue
      s+=S.get(c,'/') if c>=0x20 else '/'; o+=1
    if hit>=0: out.append(s[max(0,hit-14):hit+18])
    if len(out)>=n: break
  return out
for a in sys.argv[1:]:
  k=int(a,16); g=glyph(k,True)
  rows=[''.join('#' if v else '.' for v in r) for r in g]
  c=ctx(k)
  print('%03X %s'%(k,K[k]))
  for i in range(2,16,1): print('  '+rows[i]+'   '+(c[i-2] if i-2<len(c) else ''))
