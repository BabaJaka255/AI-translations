import pickle
S={}
s1="0123456789. 、。ぁぇあいうえおかがきぎくぐけげこごさざしじすずせぜそぞただちぢっつづてでとどなにぬねのはばぱひびぴふぶぷへべぺほぼぽまみむめもゃやゅゆょよらりるれろわをんィェアイウエオカガキギクグケゲコゴサザシジスズセゼソゾタダチヂッツヅテデトドナニヌネノハバパヒビピフブプヘベペホボポマミムメモャヤュユョヨラリルレロワヲン・ー！？「」々℃"
for i,c in enumerate(s1): S[0x20+i]=c
extra={0xB0:'㎝',0xB1:'ｍ',0xB2:'ォ',0xB3:'ァ',0xB4:'＋',0xB5:'（',0xB6:'）',0xB7:'Ａ',0xB8:'㎏',0xB9:'％',0xBA:'／',0xBB:'Ｂ',0xBC:'㎜',0xBD:'ぉ',0xBE:'ぃ',0xBF:'Ｄ',0xC0:'ゥ',0xC1:'ぅ',0xC2:'：',0xC4:'Ｔ',0xC5:'＜',0xC6:'；',0xC7:'［',0xC8:'］',0xC9:'ｇ',0xCA:'Ｇ',0xCB:'Ｆ'}
for k,v in extra.items(): S[k+0x20]=v
K={}
try: K=pickle.load(open('tables/ktable.pkl','rb'))
except Exception: pass
def dec(b,i=0,end=None,stop0=False):
  o=[];end=len(b) if end is None else end
  while i<end:
    c=b[i]
    if 0xf0<=c<=0xf5 and i+1<end:
      k=((c-0xf0)<<8)|b[i+1]; o.append(K.get(k,'{%03X}'%k)); i+=2; continue
    if c==0:
      if stop0: break
      o.append('\n'); i+=1; continue
    if c==1: o.append('⏎'); i+=1; continue
    o.append(S.get(c,'[%02X]'%c)); i+=1
  return ''.join(o)
