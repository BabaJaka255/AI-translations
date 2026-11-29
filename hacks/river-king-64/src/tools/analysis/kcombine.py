import pickle
o=pickle.load(open('work/kocr2.pkl','rb'))
m2=pickle.load(open('work/kmatch2.pkl','rb'))
m3=pickle.load(open('work/kmatch3.pkl','rb'))
final={};unsure=[]
for i in range(0x520):
  if m2.get(i) is None: continue
  c=o.get(i,'')
  cands=[x[0] for x in m2[i]]+[x[0] for x in m3[i]]
  if c and c in cands: final[i]=c
  elif m2[i][0][0]==m3[i][0][0] and m2[i][0][1]>0.85: final[i]=m2[i][0][0]
  else: unsure.append(i); final[i]=None
pickle.dump((final,unsure),open('work/kcomb.pkl','wb'))
print(len(final),len(unsure))
