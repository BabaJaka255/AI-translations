import json,glob,re,os
HIRA=re.compile(r'[ぁ-ん]{2,}');KANJI=re.compile(r'[一-龯々]');KATA=re.compile(r'^[ァ-ヴー・　 ]{3,}$')
PUNC=re.compile(r'[。、！？]')
def junk(s):
  t=s.replace('<br>','').replace('<name>','')
  if re.search(r'エ[0-9]',t): return True
  if re.search(r'\[(?!0[34578A]\])[0-9A-F]{2}\]',t): return True
  good=bool(KANJI.search(t) or HIRA.search(t) or KATA.match(t) or PUNC.search(t))
  if not good: return True
  if len(t)<=2 and not KANJI.search(t): return True
  return False
tot=0;j=0
for f in sorted(glob.glob('script/*.json')):
  d=json.load(open(f))
  for e in d['entries']:
    if junk(e['jp']):
      if not e['notes']: e['notes']='SKIP: not text (code/data bytes)'
      j+=1
    elif e['notes']=='SKIP: not text (code/data bytes)': e['notes']=''
    tot+=1
  json.dump(d,open(f,'w'),ensure_ascii=False,indent=1)
print(tot,j)
