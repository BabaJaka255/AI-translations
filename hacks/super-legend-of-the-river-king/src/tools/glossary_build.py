"""Step 2 of the glossary: write docs/glossary.csv, .xlsx and a searchable .html from out/glossary_rows.json."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'build'))
import paths as P
import json
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
rows=json.load(open(P.out('glossary_rows.json'),encoding='utf-8'))
for r in rows:
    if r['cat']=='Characters' and not r['romaji'] and r.get('src') not in ('string 536','string 530','string 533'): r['romaji']=r['en']
ORDER=['Terms','Fish','Other catch','Creatures','Bait','Hooks','Floats & sinkers','Lures','Flies','Rods','Food','Items','Places','Characters','Fishing Note: uses']
rows.sort(key=lambda r:ORDER.index(r['cat']))
wb=Workbook(); ws=wb.active; ws.title='Glossary'
H=['Category','Japanese','Romaji','English','Map label','Fishery label','Scientific name (reference)','Notes']
ws.append(H)
for r in rows: ws.append([r['cat'],r['jp'],r['romaji'],r['en'],r.get('map',''),r.get('fishery',''),r.get('sci',''),r.get('note','')])
hf=PatternFill('solid',fgColor='1F4E5A')
for c in ws[1]: c.font=Font(bold=True,color='FFFFFF'); c.fill=hf
for col,w in zip('ABCDEFGH',(23,34,28,36,14,18,50,78)): ws.column_dimensions[col].width=w
for row in ws.iter_rows(min_row=2):
    row[1].font=Font(name='Meiryo')
    row[7].alignment=Alignment(wrap_text=True,vertical='top')
    if row[7].value and len(row[7].value) > 70: ws.row_dimensions[row[7].row].height=34
ws.freeze_panes='B2'; ws.auto_filter.ref=ws.dimensions
n=wb.create_sheet('Read me')
for l in [
    "Super Legend of the River King | English patch v1.4", "",
    "Compare Japanese labels with the active script, including all 72 catches and their short forms.",
    "Map labels fit 9 letters. The fishery uses 13. The creel uses the fishery name if the full name exceeds 16 letters.",
    "The Fishing Note shows full catch names. The first 66 entries have descriptions, including the River Prawn.",
    "Postcard addresses list the district first. The game prints it beside the postal code.",
    "Romanized personal names follow the translation. The game does not give readings for every name.",
    "Scientific names are reference labels from earlier editions, outside the game text.",
    "For series-wide decisions and English game readings, see docs/river-king in the project repository.",
]:
    n.append([l])
n.column_dimensions['A'].width=120
import os,csv
DOCS=os.path.join(os.path.dirname(P.ROOT),'docs'); os.makedirs(DOCS,exist_ok=True)
wb.save(os.path.join(DOCS,'glossary.xlsx'))
with open(os.path.join(DOCS,'glossary.csv'),'w',newline='',encoding='utf-8') as f:
    w=csv.writer(f,lineterminator='\n'); w.writerow(H)
    for r in rows: w.writerow([r['cat'],r['jp'],r['romaji'],r['en'],r.get('map',''),r.get('fishery',''),r.get('sci',''),r.get('note','')])
tpl=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'glossary_page_template.html'),encoding='utf-8').read()
open(os.path.join(DOCS,'glossary.html'),'w',encoding='utf-8',newline='\n').write(tpl.replace('__DATA__',json.dumps(rows,ensure_ascii=False).replace('</','<\\/')))
print(len(rows))
