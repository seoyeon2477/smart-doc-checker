import re
import csv
import subprocess
import shutil
from decimal import Decimal, InvalidOperation

FIELDS = {'BL 번호':r'B/L NO\.?|BL NO\.?|HBL NO\.?', 'POL':r'POL|PORT OF LOADING', 'POD':r'POD|PORT OF DISCHARGE', '모선명':r'VESSEL(?: NAME)?', '항차':r'VOYAGE', '총중량(KG)':r'GROSS WEIGHT|GWT', '포장 수량':r'PACKAGES|PACKAGE COUNT', 'HS CODE':r'HS CODE|H\.S\. CODE'}

def extract(text):
    result = {}
    for name, aliases in FIELDS.items():
        m = re.search(r'^\s*(?:'+aliases+r')\s*[:：]\s*([^\r\n]+)', text, re.I|re.M)
        result[name] = m.group(1).strip() if m else ''
    return result

def normalize(name, value):
    value = ' '.join(value.upper().split())
    if name == '총중량(KG)':
        m = re.fullmatch(r'([\d,.]+)\s*(KG|KGS)', value)
        if not m: return None
        try: return Decimal(m.group(1).replace(',',''))
        except InvalidOperation: return None
    if name == '포장 수량':
        m = re.fullmatch(r'([\d,]+)\s*(?:PKGS?|PACKAGES)?', value)
        return int(m.group(1).replace(',','')) if m else None
    return value

def compare(left, right):
    rows = []
    for name in FIELDS:
        a,b = left.get(name,'').strip(),right.get(name,'').strip()
        x,y = normalize(name,a),normalize(name,b)
        status = '확인 필요' if not a or not b or x is None or y is None else ('일치' if x==y else '불일치')
        rows.append((name,a,b,status))
    return rows

def read_image(path):
    if not shutil.which('tesseract'):
        raise RuntimeError('Tesseract OCR 설치 및 PATH 설정이 필요합니다. 텍스트 직접 입력은 가능합니다.')
    p = subprocess.run(['tesseract',path,'stdout','-l','eng','--psm','6'],capture_output=True,timeout=60)
    if p.returncode: raise RuntimeError(p.stderr.decode('utf-8',errors='replace'))
    return p.stdout.decode('utf-8',errors='replace')

def read_document(path):
    from pathlib import Path
    suffix = Path(path).suffix.lower()
    if suffix == '.txt':
        return Path(path).read_text(encoding='utf-8-sig')
    if suffix == '.pdf':
        try:
            import fitz
        except ImportError:
            raise RuntimeError('PDF 지원을 위해 pip install pymupdf 를 실행하세요.')
        import tempfile
        pages = []
        with fitz.open(path) as doc, tempfile.TemporaryDirectory() as tmp:
            for i, page in enumerate(doc):
                value = page.get_text()
                if not value.strip():
                    img = str(Path(tmp) / f'page_{i}.png')
                    page.get_pixmap(dpi=250).save(img)
                    value = read_image(img)
                pages.append(value)
        return '\n'.join(pages)
    if suffix in ('.png','.jpg','.jpeg','.tif','.tiff','.bmp'):
        return read_image(path)
    raise ValueError('지원하지 않는 파일 형식입니다.')

SAMPLE_A = '''BL NO: DEMO123456
POL: BUSAN
POD: IZMIT
VESSEL: SAMPLE VESSEL
VOYAGE: 001W
GROSS WEIGHT: 11203 KG
PACKAGES: 20
HS CODE: 390120'''
SAMPLE_B = SAMPLE_A.replace('POD: IZMIT','POD: MERSIN').replace('11203 KG','11,203.00 KGS').replace('PACKAGES: 20','PACKAGES: 21').replace('HS CODE: 390120','')

def main():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    root=tk.Tk(); root.title('Smart Doc Checker | 선적서류 검증'); root.geometry('1050x800')
    ttk.Label(root,text='Smart Doc Checker',font=('Arial',22,'bold')).pack(pady=10)
    ttk.Label(root,text='서류 최대 2개 비교 · OCR 결과를 원본과 대조 후 수정하세요.').pack()
    top=ttk.Frame(root); top.pack(fill='both',expand=True,padx=15,pady=10)
    boxes=[]
    def load(box, filename):
        path=filedialog.askopenfilename(filetypes=[('Documents','*.pdf *.txt *.png *.jpg *.jpeg *.tif *.tiff *.bmp')])
        if not path:return
        try:
            value=read_document(path); box.delete('1.0','end'); box.insert('1.0',value); filename.set(__import__('os').path.basename(path))
        except Exception as e: messagebox.showerror('OCR 오류',str(e))
    filenames=[]
    for label in ('기준 서류 A','비교 서류 B'):
        frame=ttk.LabelFrame(top,text=label); frame.pack(side='left',fill='both',expand=True,padx=5)
        kind=ttk.Combobox(frame,values=('SR','Draft BL','HBL','MBL','CIPL','기타'),state='readonly'); kind.set('SR' if not boxes else 'Draft BL'); kind.pack(pady=3)
        filename=tk.StringVar(value='파일 미선택'); filenames.append(filename); ttk.Label(frame,textvariable=filename).pack()
        box=tk.Text(frame,height=12,width=45,wrap='word'); box.pack(fill='both',expand=True,padx=5,pady=5); boxes.append(box)
        ttk.Button(frame,text='서류 파일 선택 (PDF / 이미지 / TXT)',command=lambda b=box,f=filename:load(b,f)).pack(pady=5)
    controls=ttk.Frame(root); controls.pack(pady=5)
    tree=ttk.Treeview(root,columns=('field','a','b','status'),show='headings',height=8)
    for key,title,width in [('field','항목',150),('a','기준값',300),('b','비교값',300),('status','판정',120)]:
        tree.heading(key,text=title); tree.column(key,width=width)
    tree.tag_configure('불일치',foreground='#b42318'); tree.tag_configure('확인 필요',foreground='#9a6700')
    summary=tk.StringVar(value='비교 전')
    rows=[]
    def run():
        if any(not b.get('1.0','end').strip() for b in boxes):
            return messagebox.showinfo('안내','서류 2개의 내용을 입력하거나 불러오세요.')
        rows[:]=compare(*(extract(b.get('1.0','end')) for b in boxes))
        tree.delete(*tree.get_children())
        for row in rows: tree.insert('','end',values=row,tags=(row[-1],))
        summary.set(' / '.join(f'{s}: {sum(r[-1]==s for r in rows)}건' for s in ('일치','불일치','확인 필요')))
    def sample():
        for box,value in zip(boxes,(SAMPLE_A,SAMPLE_B)):
            box.delete('1.0','end');box.insert('1.0',value)
        for f in filenames: f.set('시연용 샘플')
        run()
    def save():
        if any(not b.get('1.0','end').strip() for b in boxes): return messagebox.showinfo('안내','서류 2개가 필요합니다.')
        run()
        if not rows: return messagebox.showinfo('안내','먼저 비교하세요.')
        path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if path:
            with open(path,'w',encoding='utf-8-sig',newline='') as f:
                w=csv.writer(f);w.writerow(['항목','기준값','비교값','판정']);w.writerows([["'"+v if v.startswith(('=','+','-','@','\t','\r')) else v for v in r] for r in rows])
    for label,fn in [('예시 불러오기',sample),('서류 비교',run),('CSV 저장',save)]: ttk.Button(controls,text=label,command=fn).pack(side='left',padx=6)
    ttk.Label(root,textvariable=summary).pack(pady=5);tree.pack(fill='x',padx=20,pady=5)
    ttk.Label(root,text='누락·형식 오류는 확인 필요로 표시합니다. 일치는 서류 승인이나 신고 적합성을 의미하지 않습니다.').pack(pady=10)
    root.mainloop()

if __name__=='__main__': main()
