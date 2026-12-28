"""Export the translation to an editable workbook, and import an edited workbook back.

    python3 script_io.py export out.xlsx
    python3 script_io.py import edited.xlsx      -> writes user_edits.py (picked up by build_patch2.py)
"""
import paths as P
import hashlib, sys, tempfile
from pathlib import Path
import text_rules as rules
from text_rules import POSTCARD, FIXED, CODES, ZONE_LIMIT
sys.path.insert(0,P.BUILD)
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

NOTES={4:'Four cells including the colon.',5:'Title menu; keep the trailing spaces.',
 12:'Two menu options at fixed columns; keep the spacing.',52:'Four column headers, each padded to its column width.',
 53:'Eight labels run together; the contents page maps each column. Edit the matching tilemap in content_page.py first.',
 281:'Three column headers run together.',297:'Prompt plus Yes/No at fixed columns; keep the spacing.',
 299:'Two keys, one per 16px slot; keep the space between them.',
 6:'Default name. Max 8 letters.',7:'Default name. Max 8 letters.',8:'Default name. Max 8 letters.',9:'Default name. Max 8 letters.'}
ZONE_LABEL={'fish':'Fish','bait':'Bait','hook':'Hook','float':'Float','lure':'Lure','rod':'Rod','fly':'Fly','food':'Food',
 'item':'Item','animal':'Creature','use':'Uses'}



def current():
    # This is a complete script. Never fall back to an older draft for a missing edit.
    import runpy
    module = runpy.run_path(P.b('user_edits.py'))
    return tuple(module[key] for key in ('EN_USER','Z_USER','FD_USER','FISHERY_SHORT_USER','MAP_SHORT_USER'))


def note_rows(rom, data, labels, notes):
    from knt2lib import load_single, load_kanji, japanese
    _, locations, descriptions, fish = data
    single, kanji = load_single(), load_kanji()
    result = []
    for i, p in enumerate(descriptions):
        use = locations[rules.use_address(rom, i)][1]
        result.append((i, labels[locations[fish[i]][1]], japanese(rom, p, single, kanji), notes[i],
                       use, labels[use]))
    return result


SHORT = (('Fishery window (max 13)', 13), ('Map label (max 9)', 9))


def short_rows(data, labels, prices, maps):
    names = sorted(labels[j] for group, j in data[1].values() if group == 'fish')
    return [(title, name, table.get(name, ''), cap)
            for (title, cap), table in zip(SHORT, (prices, maps)) for name in names]


FONT='Arial'
HDR=Font(name=FONT,bold=True,color='FFFFFF'); HFILL=PatternFill('solid',fgColor='1F4E78')
EDIT=PatternFill('solid',fgColor='FFF2CC'); LOCK=PatternFill('solid',fgColor='F2F2F2'); WARN=PatternFill('solid',fgColor='FCE4D6')
THIN=Side(style='thin',color='BFBFBF'); BOX=Border(left=THIN,right=THIN,top=THIN,bottom=THIN)
def table(ws,headers,widths,rows,edit_cols,wrap_cols=()):
    ws.sheet_view.showGridLines=False
    ws.append(headers)
    for c,w in enumerate(widths,1):
        ws.column_dimensions[ws.cell(1,c).column_letter].width=w
        cell=ws.cell(1,c); cell.font=HDR; cell.fill=HFILL; cell.alignment=Alignment(vertical='center',wrap_text=True)
    for r in rows:
        ws.append(list(r))
        lines=max((sum(max(1, (len(line)+widths[c]-4)//(widths[c]-3))
                       for line in str(v).splitlines()) for c,v in enumerate(r) if c+1 in wrap_cols), default=1)
        if ws.title=='Fish Notes': lines=max(lines,5)
        ws.row_dimensions[ws.max_row].height=min(405,18*lines+3)
    for row in ws.iter_rows(min_row=2):
        for c in row:
            if c.data_type=='f': c.data_type='s'
            c.font=Font(name=FONT,size=10); c.border=BOX
            c.alignment=Alignment(vertical='top',wrap_text=(c.column in wrap_cols))
            c.fill=EDIT if c.column in edit_cols else LOCK
    ws.row_dimensions[1].height=30
    ws.freeze_panes='B2'; ws.auto_filter.ref=ws.dimensions

def note(i):
    note=NOTES.get(i,'Fixed layout - edit with care.' if i in FIXED else '')
    if 54 <= i <= 59: note='Match the area in ID 53, content_page.PARTS and labels.LABELS.'
    if i in rules.BOARDS: note='One line. Must fit 176 pixels at build time.'
    if i in rules.LEADERS: note='Contest ranking. One line up to 11 letters.'
    if i in rules.SENDERS: note='Sender. One line up to 16 letters.'
    if i in POSTCARD: note='Shown on a postcard: max 5 lines of 28 characters.'
    if i in rules.postcard_regions.IDS: note='Address. Region above (max 13), town below (max 16).'
    return note


def export(path):
    EN,Z,FD,FS,MS=current()
    rom=P.check_rom()
    data=rules.sources(rom)
    script=data[0]
    sizes=rules.validate(data,EN,Z,FD,FS,MS)
    wb=Workbook()
    # --- instructions
    ws=wb.active; ws.title='How to edit'
    lines=[
     ('Super Legend of the River King - script workbook',True),
     (revision((EN,Z,FD,FS,MS)),False),
     ('Edit only the yellow cells (the English columns). Keep the grey reference cells intact. Export a new workbook after each import.',False),
     ('Keep all IDs and rows. If you change Loach or Frog, edit both rows for that Japanese name together.',False),
     ('',False),
     ('LINE BREAKS',True),
     ('In Dialogue, each line of a cell is one line in the game. Start a new line with Alt+Enter (Excel/LibreOffice) or Ctrl+Enter (Google Sheets).',False),
     ('Dialogue lines can be at most 23 characters (a few special strings allow more; see the Limit column).',False),
     ('A dialogue box shows 2 lines at a time and scrolls, so a message can have more than 4 lines.',False),
     ('Longest line uses the longest inserts at export. Import checks all edits with the updated widths.',False),
     ('',False),
     ('CODES - copy them exactly, including braces',True)]
    lines+=[('  {%s}  =  %s'%(k,v),False) for k,v in CODES.items()]
    lines+=[('A code that inserts a name should usually sit on its own line or near the start of one, because names can be long.',False),
     ('',False),
     ('ALLOWED CHARACTERS',True),
     ('Use ASCII letters, digits, spaces and ! " # $ % & \' ( ) * + , - . / : ; < = > ? @ [ \\ ] ^ _ ` | ~',False),
     ('The importer converts curly quotes and long dashes. Use braces only around insert codes.',False),
     ('',False),
     ('THE SHEETS',True),
     ('Dialogue  - 511 strings. Screen graphics, keyboards and bare inserts are listed separately in strings.csv.',False),
     ('Names     - catches, bait, gear, items and creatures. Edit the Uses rows here to change the last line of a Fishing Note page.',False),
     ('Fish Notes - edit descriptions here. Text wraps at 22 letters on line one and 27 on the next three. The Uses columns are references.',False),
     ('Short Names - shorter forms used on the map (9) and at the fishery (13). The creel uses the fishery form for names longer than 16.',False),
     ('',False),
     ('Fill in a short form only when the new full name exceeds the limit. Each catch has a row for both screens.',False),
     ('Example (Dialogue sheet): ID 27, English  "That settled it." + Alt+Enter + "{CD} was going" + Alt+Enter + "after the River King," + Alt+Enter + "too."',False),
     ('Save as .xlsx and run python build/script_io.py import your-file.xlsx. Errors leave the current script intact.',False)]
    for i,(t,b) in enumerate(lines,1):
        c=ws.cell(i,1,t); c.font=Font(name=FONT,bold=b,size=12 if i==1 else 10)
        c.alignment=Alignment(wrap_text=True,vertical='center')
        ws.row_dimensions[i].height=34 if len(t)>112 else 20
        if b: c.font=Font(name=FONT,bold=True,color='FFFFFF',size=12 if i==1 else 10); c.fill=HFILL
    ws.column_dimensions['A'].width=121
    ws.sheet_view.showGridLines=False
    # --- dialogue
    ws=wb.create_sheet('Dialogue')
    rows=[]
    for i in sorted(EN):
        jp=script[i]['jp']; lim=rules.limit(i)
        rows.append((i,jp,EN[i],lim,None,note(i)))
    table(ws,['ID','Japanese (reference)','English (edit)','Limit','Longest line','Notes'],[7,48,36,8,12,42],rows,{3},{2,3,6})
    for r in range(2,ws.max_row+1):
        sub='C%d'%r
        for code, width in rules.line_sizes(ws.cell(r, 1).value, sizes).items():
            sub='SUBSTITUTE(%s,"{%s}","%s")'%(sub,code,'#'*width)
        # longest of up to 32 lines: MID/FIND on CHAR(10)
        f=('=SUMPRODUCT(MAX(LEN(TRIM(MID(SUBSTITUTE(SUBSTITUTE(%s," ","~"),CHAR(10),REPT(" ",1024)),(ROW($1:$32)-1)*1024+1,1024)))))'%sub)
        ws['E%d'%r]=f
        ws['E%d'%r].font=Font(name=FONT,size=10); ws['E%d'%r].border=BOX; ws['E%d'%r].fill=LOCK
    from openpyxl.formatting.rule import FormulaRule
    ws.conditional_formatting.add('E2:E%d'%ws.max_row,FormulaRule(formula=['E2>D2'],fill=PatternFill('solid',fgColor='FF9999'),font=Font(name=FONT,bold=True,color='9C0006')))
    # --- names
    ws=wb.create_sheet('Names')
    rows=[(ZONE_LABEL[group],jp,Z[jp],ZONE_LIMIT[group]) for group,jp in dict.fromkeys(data[1].values())]
    table(ws,['Kind','Japanese (reference)','English (edit)','Max length'],[11,30,30,11],rows,{3})
    ws.conditional_formatting.add('C2:C%d'%ws.max_row,FormulaRule(formula=['LEN(C2)>D2'],fill=PatternFill('solid',fgColor='FF9999')))
    # --- fish notes
    ws=wb.create_sheet('Fish Notes')
    rows=note_rows(rom,data,Z,FD)
    table(ws,['#','Fish','Japanese (reference)','English description (edit)','Uses (reference)','Uses (edit on Names)'],
          [6,28,60,54,28,28],rows,{4},{3,4,5,6})
    # --- short names
    ws=wb.create_sheet('Short Names')
    rows=short_rows(data,Z,FS,MS)
    table(ws,['Used in','Full name (reference)','Short form (edit)','Max length'],[28,30,22,12],rows,{3})
    ws.conditional_formatting.add('C2:C%d'%ws.max_row,FormulaRule(formula=['LEN(C2)>D2'],fill=PatternFill('solid',fgColor='FF9999')))
    wb.save(path)

FIX={'‘':"'",'’':"'",'“':'"','”':'"','–':'-','—':'-','…':'...',' ':' ','\r':''}
def clean(t):
    t='' if t is None else str(t)
    for a,b in FIX.items(): t=t.replace(a,b)
    return t
def render_source(values):
    parts = ['# Active English script, including the tester edits and the v1.4 review.\n']
    for name, d in zip(('EN_USER','Z_USER','FD_USER','FISHERY_SHORT_USER','MAP_SHORT_USER'), values):
        parts.append('\n' + name + ' = {\n')
        parts.extend(f'    {k!r}: {v!r},\n' for k,v in sorted(d.items()))
        parts.append('}\n')
    return ''.join(parts)


def revision(values):
    return 'Source revision ' + hashlib.sha256(('SRK-1.4-4\n'+render_source(values)).encode('utf-8')).hexdigest()[:16]


def import_(path, out=P.b('user_edits.py')):
    """Validate all sheets together. A failed edit cannot replace the working script."""
    original = current()
    old_en, old_z, old_fd, old_fs, old_ms = original
    wb = load_workbook(path)
    required = {'How to edit', 'Dialogue', 'Names', 'Fish Notes', 'Short Names'}
    if not required.issubset(wb.sheetnames) or wb['How to edit']['A2'].value != revision(original):
        return [], ['This workbook is incomplete or out of date. Export a fresh copy and transfer your changes.']
    errors, changed = [], []
    en, z, fd, fs, ms = {}, {}, {}, {}, {}
    rom = P.check_rom()
    data = rules.sources(rom)

    def add(dst, before, key, value, sheet):
        dst[key] = value
        if before.get(key) != value:
            changed.append((sheet, key, before.get(key), value))

    def rows(sheet, expected, key_columns, edit_column):
        # Keep complete rows sortable. Ignore the calculated longest-line
        # column. A swapped ID, changed reference or missing row is an error.
        seen = set()
        for cells in wb[sheet].iter_rows(min_row=2):
            values = tuple(c.value for c in cells)
            if not any(v is not None for v in values):
                continue
            key = values[:key_columns]
            where = f'{sheet} row {cells[0].row}'
            if key not in expected:
                errors.append(f'{where}: unknown key {key!r}')
                continue
            if key in seen:
                errors.append(f'{where}: duplicate key {key!r}')
                continue
            seen.add(key)
            for col, ref in expected[key].items():
                if len(cells) <= col or values[col] != ref:
                    errors.append(f'{where}: changed reference in column {col+1}')
            if len(cells) <= edit_column or cells[edit_column].data_type in ('e', 'f'):
                errors.append(f'{where}: use plain text in the English column')
                continue
            yield key, clean(values[edit_column])
        if seen != expected.keys():
            errors.append(f'{sheet}: {len(expected.keys()-seen)} missing rows')

    refs = {(i,): {1: data[0][i]['jp'], 3: rules.limit(i), 5: note(i) or None} for i in old_en}
    for (i,), value in rows('Dialogue', refs, 1, 2):
        add(en, old_en, i, value, 'Dialogue')

    refs = {(ZONE_LABEL[g], j): {3: ZONE_LIMIT[g]} for g, j in data[1].values()}
    for (_, jp), value in rows('Names', refs, 2, 2):
        if jp not in z:
            add(z, old_z, jp, value, 'Names')
        elif z[jp] != value:
            errors.append(f'The bait and catch names for {jp} must agree.')

    refs = {(i,): {1: fish, 2: jp, 4: use, 5: english}
            for i, fish, jp, _, use, english in note_rows(rom, data, old_z, old_fd)}
    for (i,), value in rows('Fish Notes', refs, 1, 3):
        add(fd, old_fd, i, ' '.join(value.split()), 'Fish Notes')

    # Short forms belong to species. Keep them paired after renaming a fish.
    renamed = {old_z[j]: z.get(j, '') for group, j in data[1].values() if group == 'fish'}
    refs = {(label, name): {3: cap} for label, name, _, cap in short_rows(data, old_z, old_fs, old_ms)}
    for (label, before), value in rows('Short Names', refs, 2, 2):
        dest, old = (fs, old_fs) if label == SHORT[0][0] else (ms, old_ms)
        name = renamed[before]
        if len(name) > refs[label, before][3]:
            add(dest, old, name, value, label)
        elif value and old.get(before) != value:
            errors.append(f'{label}: {name} fits in full. Leave the short form blank.')

    candidate = en, z, fd, fs, ms
    try:
        rules.validate(data, *candidate)
    except ValueError as exc:
        errors.extend(str(exc).splitlines())
    if errors:
        return changed, errors

    source = render_source(candidate)
    output = Path(out)
    compile(source, str(output), 'exec')
    with tempfile.NamedTemporaryFile('w', dir=output.parent, delete=False,
                                     encoding='utf-8', newline='\n') as tmp:
        tmp.write(source)
    Path(tmp.name).replace(output)
    return changed, []


if __name__=='__main__':
    if len(sys.argv)!=3 or sys.argv[1] not in ('export','import'):
        raise SystemExit('Usage: python build/script_io.py export|import workbook.xlsx')
    if sys.argv[1]=='export':
        export(sys.argv[2])
    else:
        changes,errors=import_(sys.argv[2])
        if errors:
            print('\n'.join(errors))
            raise SystemExit('The translation was not changed.')
        print('changed',len(changes))
        for item in changes[:50]:
            print(' ',item)
