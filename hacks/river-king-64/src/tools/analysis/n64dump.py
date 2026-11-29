import pickle,sys,json,os,collections
sys.path.insert(0,'tools/analysis')
from n64tbl import S,K
R=open('rom/original.z64','rb').read()
keep=pickle.load(open('work/strings_f.pkl','rb'))
def jp(o,L):
  out=[];i=o;end=o+L-1
  while i<end:
    c=R[i]
    if 0xf0<=c<=0xf5: out.append(K[((c-0xf0)<<8)|R[i+1]]);i+=2;continue
    if c==1: out.append('<br>')
    elif c==6: out.append('<name>')
    elif c==0x2b: out.append('　')
    elif c in S: out.append(S[c])
    else: out.append('[%02X]'%c)
    i+=1
  return ''.join(out)
NAMES={'boot':'system','ov0BDD60':'fish_guide','ov0C2BC0':'lures','ov0DCC40':'food','ov0DEAC0':'menus','ov0E3730':'bait','ov0EBDA0':'flies','ov0F0CB0':'hooks','ov0F3C80':'rods','ov0F6AA0':'floats','ov0F8B10':'animals','ov10EF00':'insects','ov7CE6D0':'story','ov97AEA0':'events'}
GAME='script'
bys=collections.defaultdict(list)
for o,e in sorted(keep.items()): bys[e['seg']].append((o,e))
for seg,lst in bys.items():
  name=NAMES.get(seg,seg.lower())
  path=os.path.join(GAME,name+'.json')
  old={}
  if os.path.exists(path):
    for x in json.load(open(path))['entries']: old[x['offset']]=x
  ents=[]
  for o,e in lst:
    off='0x%06X'%o
    x={'id':'%s_%04d'%(name,len(ents)),'offset':off,'ram':'0x%08X'%e['ram'],'length':e['len'],
       'refs':['%s:0x%06X'%(k,b) for k,a,b in e['refs']],'jp':jp(o,e['len']),'en':'','notes':''}
    if off in old: x['en']=old[off].get('en','');x['notes']=old[off].get('notes','')
    ents.append(x)
  json.dump({'block':name,'segment':seg,'entries':ents},open(path,'w'),ensure_ascii=False,indent=1)
  print(name,len(ents))
