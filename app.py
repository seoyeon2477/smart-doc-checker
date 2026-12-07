import streamlit as st
import tempfile,csv,io
from pathlib import Path
from checker import FIELDS,read_document,extract,compare,SAMPLE_A,SAMPLE_B
st.set_page_config(page_title='Smart Doc Checker v3',layout='wide')
st.title('Smart Doc Checker v3 | BL & CIPL')
st.warning('공개 시연용: 실제 고객사 기밀 문서 업로드 금지. 자동 추출값은 반드시 원본과 대조하세요.')
def populate(k,text):
    st.session_state['text_'+k]=text
    for f,v in extract(text).items():st.session_state[k+f]=v
    st.session_state.pop('rows',None)
def clear(k):populate(k,'')
if st.button('가상 샘플 불러오기'):
    populate('a',SAMPLE_A);populate('b',SAMPLE_B)
for col,k in zip(st.columns(2),('a','b')):
    with col:
        st.subheader('기준 서류 A' if k=='a' else '비교 서류 B')
        st.selectbox('서류 유형',['BL','CIPL','SR','HBL','MBL','기타'],index=0 if k=='a' else 1,key='kind_'+k)
        f=st.file_uploader('PDF / XLSX / 이미지 / TXT',type=['pdf','xlsx','png','jpg','jpeg','txt'],key='file_'+k,on_change=clear,args=(k,))
        if st.button('문자 및 데이터 추출',key='load'+k,disabled=f is None):
            try:
                if f.size>10*1024*1024:raise ValueError('10MB 제한')
                with tempfile.TemporaryDirectory() as tmp:
                    p=Path(tmp)/('doc'+Path(f.name).suffix.lower());p.write_bytes(f.getvalue());text=read_document(p)
                populate(k,text)
            except Exception as e:clear(k);st.error(str(e))
        st.text_area('원본 추출 텍스트',key='text_'+k,height=180)
        if st.button('텍스트에서 항목 다시 추출',key='parse'+k):
            for field,v in extract(st.session_state.get('text_'+k,'')).items():st.session_state[k+field]=v
            st.session_state.pop('rows',None)
        st.caption('아래 값을 원본과 대조하여 수정하세요. 컨테이너별 값은 번호=값; 번호=값 형식입니다.')
        for field in FIELDS:st.text_input(field,key=k+field,on_change=lambda:st.session_state.pop('rows',None))
if st.button('서류 정합성 검증',type='primary'):
    a,b=[{f:st.session_state.get(k+f,'') for f in FIELDS} for k in ('a','b')]
    if not any(a.values()) or not any(b.values()):st.error('두 서류의 검증 항목을 입력하세요.')
    else:st.session_state['rows']=compare(a,b)
if 'rows' in st.session_state:
    rows=st.session_state['rows']
    for c,s in zip(st.columns(3),('일치','불일치','확인 필요')):c.metric(s,sum(r[-1]==s for r in rows))
    st.table([dict(zip(['항목','기준값','비교값','판정'],[*r[:3],{'일치':'🟢 일치','불일치':'🔴 불일치','확인 필요':'🟡 확인 필요'}[r[-1]]])) for r in rows])
    out=io.StringIO();w=csv.writer(out);w.writerow(['항목','기준값','비교값','판정']);w.writerows([["'"+v if v.startswith(('=','+','-','@','\t','\r')) else v for v in r] for r in rows]);st.download_button('CSV 다운로드',out.getvalue().encode('utf-8-sig'),'comparison.csv','text/csv')
st.caption('엑셀 복잡한 표의 합계 및 병합셀은 자동 해석하지 않습니다. 일치는 신고 적합성 또는 최종 승인을 의미하지 않습니다.')
