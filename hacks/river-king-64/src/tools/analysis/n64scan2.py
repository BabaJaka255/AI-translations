import pickle,json,glob,re,collections,MeCab
out=pickle.load(open('work/unref.pkl','rb'))
rng=collections.defaultdict(list)
segmap={'boot':'system'}
for f in glob.glob('script/*.json'):
  d=json.load(open(f))
  for e in d['entries']:
    if not e['notes'].startswith('SKIP'): rng[d['segment']].append(int(e['offset'],16))
t=MeCab.Tagger('-r /etc/mecabrc -d /var/lib/mecab/dic/debian')
def score(s):
  s=s.replace('<br>','').replace('<name>','')
  n=t.parseToNode(s);tot=0;unk=0
  while n:
    if n.surface:
      tot+=len(n.surface)
      if n.stat==1 or n.feature.startswith('記号'): unk+=len(n.surface)
    n=n.next
  return unk/max(1,tot)
keep=[]
for seg,o,L,txt in out:
  r=rng.get(seg)
  if not r: continue
  if not (min(r)-0x3000<=o<=max(r)+0x3000): continue
  plain=txt.replace('<br>','')
  if len(plain)<2: continue
  sc=score(txt)
  if sc<0.25 and re.search(r'[ぁ-んァ-ヴ一-龯]{2}',plain): keep.append((seg,o,L,txt,sc))
pickle.dump(keep,open('work/unref2.pkl','wb'))
print(len(keep),collections.Counter(k[0] for k in keep))
for k in keep: print(k[0],hex(k[1]),k[2],'%.2f'%k[4],k[3][:60])
