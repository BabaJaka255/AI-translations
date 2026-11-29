import pickle,sys,json,os
P='tables/kfix.json'
fx=json.load(open(P)) if os.path.exists(P) else {}
s=sys.argv[1]
for tok in s.split():
  k,v=tok.split('=');fx[k.upper()]=v
json.dump(fx,open(P,'w'),ensure_ascii=False,indent=0)
print(len(fx))
