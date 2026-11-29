# flag kanji whose occurrences often land in mecab unknown or odd single-kanji tokens
import json,glob,subprocess,collections,pickle,re
K=pickle.load(open('tables/ktable.pkl','rb'))
lines=[]
for f in glob.glob('script/*.json'):
  for e in json.load(open(f))['entries']:
    if e['notes'].startswith('SKIP'): continue
    for l in re.split(r'<br>|<name>|\n',e['jp']):
      if l.strip(): lines.append(l)
inp='\n'.join(lines)+'\n'
out=subprocess.run(['mecab','-F','%m\t%f[0]\t%f[1]\n','-U','%m\tUNK\tUNK\n'],input=inp,capture_output=True,text=True).stdout
bad=collections.Counter(); tot=collections.Counter(); ctx=collections.defaultdict(list)
toks=[];cur=[]
for l in out.split('\n'):
  if l=='EOS': toks.append(cur);cur=[];continue
  if '\t' in l: cur.append(l.split('\t'))
for li,ts in zip(lines,toks):
  for t in ts:
    s=t[0]
    for ch in s:
      if '一'<=ch<='鿿':
        tot[ch]+=1
        if t[1]=='UNK' or (len(s)==1 and t[1]=='名詞' and t[2] in ('一般','固有名詞')):
          bad[ch]+=1; ctx[ch].append(li)
rank=sorted(tot,key=lambda c:-(bad[c]/tot[c])*min(tot[c],5))
inv={v:k for k,v in K.items()}
for c in rank[:80]:
  if bad[c]==0: break
  print('%03X %s %d/%d  %s'%(inv.get(c,-1),c,bad[c],tot[c],' / '.join(sorted(set(ctx[c]))[:3])[:90]))
