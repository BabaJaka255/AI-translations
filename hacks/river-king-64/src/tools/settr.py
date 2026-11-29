#!/usr/bin/env python3
"""Write English into script/*.json. Input: a text file (or stdin) of blocks
    @id
    English text (lines joined with \\n)
    blank line ends a block. "@id !SKIP reason" marks an entry as not text.
Usage: settr.py file.txt"""
import json,sys,glob,os,re
G=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','script')
src=open(sys.argv[1]).read() if len(sys.argv)>1 else sys.stdin.read()
blocks={};cur=None;buf=[]
def flush():
  if cur: blocks[cur]='\n'.join(buf).rstrip('\n')
for line in src.split('\n'):
  if line.startswith('@'):
    flush(); cur=line[1:].strip(); buf=[]
  elif cur is not None:
    if line=='' and buf==[]: continue
    buf.append(line)
flush()
byfile={}
for k,v in blocks.items():
  f=k.rsplit('_',1)[0]; byfile.setdefault(f,{})[k]=v
n=0;done_ids=set()
for f,items in byfile.items():
  p=os.path.join(G,f+'.json'); d=json.load(open(p))
  for e in d['entries']:
    if e['id'] in items:
      v=items.pop(e['id']); done_ids.add(e['id'])
      if v.startswith('!SKIP'): e['notes']='SKIP: '+v[5:].strip(); e['en']=''
      else: e['en']=v.strip('\n')
      n+=1
  # identical Japanese elsewhere in the file gets the same English
  tr={e['jp']:e['en'] for e in d['entries'] if e['id'] in done_ids and e.get('en')}
  for e in d['entries']:
    if not e.get('en') and not e['notes'].startswith('SKIP') and e['jp'] in tr: e['en']=tr[e['jp']]; n+=1
  json.dump(d,open(p,'w'),ensure_ascii=False,indent=1)
  if items: print('not found:',list(items)[:5])
print('set',n)
