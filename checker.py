import re, subprocess, shutil, tempfile
from pathlib import Path
from decimal import Decimal
FIELDS={'BL 번호':'B/L NO|BL NO|HBL NO','INVOICE NO':'INV(?:OICE)? NO|INVOICE NUMBER','POL':'POL|PORT OF LOADING','POD':'POD|PORT OF DISCHARGE','모선명':'VESSEL(?: NAME)?','항차':'VOYAGE','총중량(KG)':'GROSS WEIGHT|GWT|TOTAL GROSS WEIGHT','포장 수량':'PACKAGES|PACKAGE COUNT|TOTAL PACKAGES','CBM':'CBM|MEASUREMENT|TOTAL CBM','HS CODE':'HS CODE|H\\.S\\. CODE','컨테이너 번호':'CONTAINER NO|CONTAINER NUMBER','SEAL NO':'SEAL NO|SEAL NUMBER','컨테이너별 중량':'CONTAINER WEIGHTS'}
CN=r'[A-Z]{4}\d{7}'
NUM=r'\d[\d,]*(?:\.\d+)?'
def extract(text):
    out={}
    for k,a in FIELDS.items():
        vals=re.findall(r'^\s*\*?\s*(?:'+a+r')\.?\s*[:：]\s*([^\r\n]+)',text,re.I|re.M)
        vals=list(dict.fromkeys(v.strip() for v in vals))
        out[k]=vals[0] if len(vals)==1 else ''
    # Recognize the supplied BL layout only when its distinctive markers exist.
    if 'SHIPPER\'S LOAD AND COUNT' in text and 'LADEN ON BOARD' in text:
        def put(k,p):
            m=re.search(p,text,re.M|re.I)
            if m and not out[k]: out[k]=m.group(1).strip()
        put('BL 번호',r'^Page \d+ of \d+\s*\n([A-Z0-9]+)\s*$')
        put('포장 수량',r'^\s*('+NUM+r') PACKAGES\s*\nSHIPPER')
        put('총중량(KG)',r'SAID TO CONTAIN\s*\n\s*('+NUM+r' KGS?)')
        put('CBM',r'^\s*('+NUM+r' CBM)\s*$')
        m=re.search(r'^([^\n/]+) / ([A-Z0-9]+)\s*\n([^\n]+)\n([^\n]+)\nSURRENDER',text,re.M)
        if m:
            for k,v in zip(('모선명','항차','POL','POD'),m.groups()): out[k]=out[k] or v.strip()
    pairs=re.findall(r'\b('+CN+r')\s*/\s*([A-Z0-9]+)\b',text)
    details=re.findall(r'\b('+CN+r')\s+([A-Z0-9]+)\s+\d[\d,]*\s+PACKAGES?\s+('+NUM+r')\s+KGS?\b',text,re.I)
    if pairs or details:
        p=list(dict.fromkeys(pairs+[(a,b) for a,b,c in details]))
        out['컨테이너 번호']=out['컨테이너 번호'] or ', '.join(sorted(set(a for a,b in p)))
        out['SEAL NO']=out['SEAL NO'] or '; '.join(f'{a}={b}' for a,b in p)
    if details: out['컨테이너별 중량']=out['컨테이너별 중량'] or '; '.join(f'{a}={c} KG' for a,b,c in details)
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
            val=normalize('총중량(KG)',b) if k=='컨테이너별 중량' else b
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
                for i,row in enumerate(s.iter_rows(values_only=True)):
                    if i>=10000:raise ValueError('시트당 10,000행 제한')
                    vals=[str(v).strip() for v in row if v is not None and str(v).strip()]
                    if vals:lines.append(' | '.join(vals))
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
