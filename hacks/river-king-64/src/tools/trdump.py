#!/usr/bin/env python3
"""Print untranslated strings of a script file, one per distinct Japanese text.
Usage: trdump.py story [count] [start_id]"""
import json,sys,os
G=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','script')
f=sys.argv[1]; n=int(sys.argv[2]) if len(sys.argv)>2 else 100
start=sys.argv[3] if len(sys.argv)>3 else ''
d=json.load(open(os.path.join(G,f+'.json')))
done={e['jp']:e['en'] for e in d['entries'] if e.get('en')}
seen=set();k=0
for e in d['entries']:
  if e['notes'].startswith('SKIP') or e.get('en') or e['jp'] in seen or e['jp'] in done: continue
  if start and e['id']<start: continue
  seen.add(e['jp'])
  print('@%s %s'%(e['id'],e['jp']))
  k+=1
  if k>=n: break
