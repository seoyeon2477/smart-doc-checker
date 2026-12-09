import re, subprocess, shutil, tempfile
from pathlib import Path
from decimal import Decimal
FIELDS={'BL 번호':'B/L NO|BL NO|HBL NO','INVOICE NO':'INV(?:OICE)? NO|INVOICE NUMBER','POL':'POL|PORT OF LOADING','POD':'POD|PORT OF DISCHARGE|PLACE OF DELIVERY','모선명':'VESSEL(?: NAME)?','항차':'VOYAGE(?: NO)?','총중량(KG)':'GROSS WEIGHT|GWT|TOTAL GROSS WEIGHT','포장 수량':'PACKAGES|PACKAGE COUNT|TOTAL PACKAGES','CBM':'CBM|MEASUREMENT|TOTAL CBM','HS CODE':'HS CODE|H\\.S\\. CODE','컨테이너 번호':'CONTAINER NO|CONTAINER NUMBER','SEAL NO':'SEAL NO|SEAL NUMBER','컨테이너별 중량':'CONTAINER WEIGHTS'}
CN=r'[A-Z]{4}\d{7}'
NUM=r'\d[\d,]*(?:\.\d+)?'
# Fields where "라벨\n값" (label alone on a line, value on the next) is safe to
# auto-fill, plus the shape a value must have to be accepted. This catches
# box/table-style transport documents where PDF text extraction puts the
# label and its value on separate lines with no colon between them.
NEXTLINE_VALIDITY={'BL 번호':r'[A-Z0-9][A-Z0-9\-/]{3,19}','POL':r'[A-Za-z][A-Za-z,.()\s]{1,59}','POD':r'[A-Za-z][A-Za-z,.()\s]{1,59}','모선명':r'[A-Za-z0-9][A-Za-z0-9 \-]{1,39}','항차':r'[A-Za-z0-9][A-Za-z0-9\-]{0,11}'}

def _dec(v):
    try:return Decimal(v.replace(',',''))
    except Exception:return None

_LABEL_RES=[re.compile(r'\s*\*?\s*(?:'+a+r')\.?\s*:?\s*',re.I) for a in FIELDS.values()]
def _is_label(line):
    # True if a line is itself one of our known field labels (with or without
    # a trailing colon) - used to stop a "value on the next line" guess from
    # grabbing the *next* label when a template prints several labels in a
    # row with no values in between.
    return any(r.fullmatch(line) for r in _LABEL_RES)

_PLACE_STOPWORDS={'to','for','by','of','the','and','in','on','at','is','as','with','from','or'}
_PLACE_DENYLIST=re.compile(r'\b(LTD|GMBH|CORP|INC|CARRIER|AGENT|FORWARDER|CO\.)\b',re.I)
def _plausible_place(s):
    # Guards the POL/POD "next line" guess against prose that merely happens
    # to be letters/commas/spaces - e.g. a trailing signature block or an
    # unrelated instruction line sitting where a port name would be.
    if _PLACE_DENYLIST.search(s):return False
    words=s.split()
    return bool(words) and words[-1].strip('.,').lower() not in _PLACE_STOPWORDS

def extract(text):
    out={}
    lines=text.splitlines()
    for k,a in FIELDS.items():
        cands=[m.group(1).strip() for m in re.finditer(r'^\s*\*?\s*(?:'+a+r')\.?\s*[:：]\s*([^\r\n]+)',text,re.I|re.M)]
        if k in NEXTLINE_VALIDITY:
            label_re=re.compile(r'\s*\*?\s*(?:'+a+r')\.?\s*:?\s*',re.I)
            for i,line in enumerate(lines):
                if line.strip() and label_re.fullmatch(line):
                    j=i+1
                    while j<len(lines) and not lines[j].strip():j+=1
                    if j<len(lines) and not _is_label(lines[j]) and re.fullmatch(NEXTLINE_VALIDITY[k],lines[j].strip()) and (k not in ('POL','POD') or _plausible_place(lines[j].strip())):
                        cands.append(lines[j].strip())
        cands=list(dict.fromkeys(c for c in cands if c))
        out[k]=cands[0] if len(cands)==1 else ''

    # Fallback for documents where vessel/voyage/POL/POD have no text label at
    # all (pre-printed form graphics) but still follow the common
    # "VESSEL / VOYAGE" line directly above two location lines.
    if not (out['모선명'] and out['항차'] and out['POL'] and out['POD']):
        for i,line in enumerate(lines):
            m=re.fullmatch(r'([A-Z][A-Z0-9 ]{2,30}) / ([A-Z0-9]{2,12})',line.strip(),re.I)
            if not m or i+2>=len(lines):continue
            pol,pod=lines[i+1].strip(),lines[i+2].strip()
            if re.fullmatch(NEXTLINE_VALIDITY['POL'],pol) and re.fullmatch(NEXTLINE_VALIDITY['POD'],pod) and _plausible_place(pol) and _plausible_place(pod):
                out['모선명']=out['모선명'] or m.group(1).strip()
                out['항차']=out['항차'] or m.group(2).strip()
                out['POL']=out['POL'] or pol
                out['POD']=out['POD'] or pod
                break

    # Fallback for templates where the label block is printed well apart from
    # (and in a different order than) the value block, so no line-adjacency
    # heuristic can line them up. Vessel/voyage is still self-identifying via
    # the "<name> V# <voyage>" convention several carriers use, and the two
    # location lines that immediately follow it in the text stream are that
    # row's ports - regardless of where the printed labels end up.
    if not (out['모선명'] and out['항차'] and out['POL'] and out['POD']):
        for i,line in enumerate(lines):
            m=re.fullmatch(r'([A-Za-z][A-Za-z0-9 ]{1,30})\s+V#\s*([A-Z0-9]+)',line.strip())
            if not m or i+2>=len(lines):continue
            pol,pod=lines[i+1].strip(),lines[i+2].strip()
            if re.fullmatch(NEXTLINE_VALIDITY['POL'],pol) and re.fullmatch(NEXTLINE_VALIDITY['POD'],pod) and _plausible_place(pol) and _plausible_place(pod):
                out['모선명']=out['모선명'] or m.group(1).strip()
                out['항차']=out['항차'] or m.group(2).strip()
                out['POL']=out['POL'] or pol
                out['POD']=out['POD'] or pod
                break

    # Fallback for a bare reference code with no label, directly under a
    # generic "Page N of M" header (common PDF export convention).
    if not out['BL 번호']:
        m=re.search(r'^\s*Page\s+\d+\s+of\s+\d+\s*\n([A-Z0-9]{6,20})\s*$',text,re.I|re.M)
        if m:out['BL 번호']=m.group(1)

    # Container numbers/seals: accepts "CONTAINER/SEAL" or "CONTAINER SEAL"
    # layouts, independent of which carrier's template produced the text.
    pairs=list(dict.fromkeys(re.findall(r'\b('+CN+r')[\s/]+([A-Z0-9][A-Z0-9\-]{2,14})\b',text)))
    if pairs:
        out['컨테이너 번호']=out['컨테이너 번호'] or ', '.join(sorted(set(a for a,b in pairs)))
        out['SEAL NO']=out['SEAL NO'] or '; '.join(f'{a}={b}' for a,b in pairs)

    # Per-container weight/CBM/packages: take the nearest matching value that
    # follows each container-number mention (up to the next container number
    # or 400 chars), regardless of what sits between them on the page -
    # works whether a row is one line or spread across several.
    positions=[(m.start(),m.group()) for m in re.finditer(r'\b'+CN+r'\b',text)]
    wre,cre,pre=(re.compile(r'('+NUM+r')\s*'+u+r'\b',re.I) for u in (r'KGS?',r'CBM',r'PACKAGES?'))
    cweight,ccbm,cpkg={},{},{}
    for idx,(pos,cno) in enumerate(positions):
        end=positions[idx+1][0] if idx+1<len(positions) else min(len(text),pos+400)
        window=text[pos:end]
        for store,rx in ((cweight,wre),(ccbm,cre),(cpkg,pre)):
            m=rx.search(window)
            if m:store.setdefault(cno,m.group(1))
    if cweight and not out['컨테이너별 중량']:
        out['컨테이너별 중량']='; '.join(f'{c}={v} KG' for c,v in cweight.items())

    # Grand totals: a line that is *only* "<number> UNIT", excluding any
    # value already attributed to a single container above - those are line
    # items, not the total, even though they're also formatted as a bare
    # "<number> UNIT" line in some templates.
    def grand_total(unit,per_container):
        used={_dec(v) for v in per_container.values()}
        for line in lines:
            m=re.fullmatch(r'\s*('+NUM+r')\s*('+unit+r')\s*',line,re.I)
            if not m:continue
            val=_dec(m.group(1))
            # A wrapped line fragment (e.g. a weight split across two lines by
            # the PDF's column width) often leaves a bare "0 KG" remainder;
            # a real shipment total is never exactly zero, so skip it.
            if val not in used and val:return f'{m.group(1)} {m.group(2).upper()}'
        return ''
    if not out['총중량(KG)']:out['총중량(KG)']=grand_total(r'KGS?',cweight)
    if not out['CBM']:out['CBM']=grand_total(r'CBM',ccbm)
    if not out['포장 수량']:
        total=grand_total(r'PACKAGES?',cpkg)
        if not total:
            m=re.search(r'CONTAIN\D{0,10}('+NUM+r')\s*PACKAGES?\b',text,re.I)
            if m:total=m.group(1)
        out['포장 수량']=total
    return out

def normalize(k,v):
    v=' '.join(v.upper().split())
    if not v:return None
    if k in ('총중량(KG)','포장 수량','CBM'):
        units={'총중량(KG)':r'KGS?','포장 수량':r'PKGS?|PACKAGES?','CBM':r'CBM|M3'}[k]
        m=re.fullmatch(r'(\d+(?:,\d{3})*(?:\.\d+)?)\s*(?:'+units+r')?',v)
        return Decimal(m[1].replace(',','')) if m else None
    if k=='HS CODE':
        parts=re.split(r'[,;\s]+',v); return frozenset(parts) if all(re.fullmatch(r'\d{6,10}',p) for p in parts) else None
    if k=='컨테이너 번호':
        parts=re.split(r'[,;\s]+',v); return frozenset(parts) if all(re.fullmatch(CN,p) for p in parts) else None
    if k in ('SEAL NO','컨테이너별 중량'):
        result={}
        for part in v.split(';'):
            a,sep,b=part.strip().partition('='); a=a.strip(); b=b.strip()
            if not sep or not re.fullmatch(CN,a):return None
            # Maersk waybills prefix the seal with the carrier's line code
            # (e.g. "ML-KR1292377"); strip it so it still matches the same
            # seal written plainly ("KR1292377") on a house B/L.
            val=normalize('총중량(KG)',b) if k=='컨테이너별 중량' else re.sub(r'^ML-','',b)
            if not val or (a in result and result[a]!=val):return None
            result[a]=val
        return result
    if k in ('POL','POD'):
        v=re.sub(r',\s*(?:REPUBLIC OF KOREA|SOUTH KOREA|KOREA|TURKIYE|TURKEY)$','',v)
    return v

def compare(a,b):
    rows=[]
    for k in FIELDS:
        x,y=str(a.get(k,'') or ''),str(b.get(k,'') or '')
        u,w=normalize(k,x),normalize(k,y)
        rows.append((k,x,y,'확인 필요' if u is None or w is None else '일치' if u==w else '불일치'))
    return rows

def read_image(path):
    if not shutil.which('tesseract'):raise ValueError('Tesseract 설치 필요')
    p=subprocess.run(['tesseract',str(path),'stdout','-l','eng'],capture_output=True,timeout=60,check=True)
    return p.stdout.decode('utf-8',errors='replace')

def read_document(path):
    p=Path(path); ext=p.suffix.lower()
    if ext=='.xlsx':
        if p.read_bytes()[:8]==bytes.fromhex('D0CF11E0A1B11AE1'):raise ValueError('암호화/DRM 또는 구형 Excel 형식입니다. 회사 승인된 일반 XLSX 사본을 사용하세요.')
        from openpyxl import load_workbook
        wb=load_workbook(p,read_only=True,data_only=True)
        lines=[]
        try:
            for s in wb:
                lines.append('[SHEET: '+s.title+']')
                data_rows=0
                for i,row in enumerate(s.iter_rows(values_only=True)):
                    # Excel's "used range" often extends far past the real data
                    # (e.g. formatting applied to whole columns), so a sheet can
                    # report tens of thousands of trailing blank rows. Only rows
                    # that actually contain something count toward the limit;
                    # the raw scan itself is still capped so a truly huge or
                    # corrupted sheet can't hang the app.
                    if i>=200000:raise ValueError('시트 스캔 범위가 너무 큽니다 (20만 행 초과).')
                    vals=[str(v).strip() for v in row if v is not None and str(v).strip()]
                    if not vals:continue
                    data_rows+=1
                    if data_rows>10000:raise ValueError('시트당 실제 데이터 10,000행 제한')
                    lines.append(' | '.join(vals))
                    # adjacent label/value pairs only; ambiguous tables remain manual
                    for j in range(len(vals)-1):
                        for k,alias in FIELDS.items():
                            if re.fullmatch(alias+r'\.?\s*:?',vals[j],re.I):lines.append(vals[j].rstrip(':')+': '+vals[j+1])
        finally:wb.close()
        return '\n'.join(lines)
    if ext=='.txt':return p.read_text(encoding='utf-8-sig')
    if ext=='.pdf':
        import fitz
        with fitz.open(p) as doc,tempfile.TemporaryDirectory() as tmp:
            if doc.needs_pass:raise ValueError('암호화 PDF는 지원하지 않습니다.')
            if len(doc)>30:raise ValueError('PDF 30페이지 제한')
            pages=[]
            for i,page in enumerate(doc):
                t=page.get_text()
                if not t.strip():
                    img=Path(tmp)/f'{i}.png';page.get_pixmap(dpi=200).save(img);t=read_image(img)
                pages.append(t)
            return '\n'.join(pages)
    if ext in ('.png','.jpg','.jpeg'):return read_image(p)
    raise ValueError('지원하지 않는 형식')
SAMPLE_A='''INV NO: DEMO-001
POL: BUSAN
POD: IZMIT
GROSS WEIGHT: 12000 KG
PACKAGES: 20
CBM: 45.5
HS CODE: 870829, 731815
CONTAINER NO: ABCU1234567
SEAL NO: ABCU1234567=DEMO1
CONTAINER WEIGHTS: ABCU1234567=12000 KG'''
SAMPLE_B=SAMPLE_A.replace('12000 KG','12,000.00 KGS').replace('IZMIT','MERSIN').replace('870829, 731815','731815, 870829')
