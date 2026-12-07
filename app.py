import streamlit as st
import tempfile, csv, io
from pathlib import Path
from checker import read_document, extract, compare, SAMPLE_A, SAMPLE_B
st.set_page_config(page_title='Smart Doc Checker', layout='wide')
st.title('Smart Doc Checker | 선적서류 검증')
st.warning('공개 시연용입니다. 실제 고객 정보나 기밀 서류를 업로드하지 마세요. 비교 결과는 최종 승인이나 신고 적합성을 의미하지 않습니다.')
if st.button('가상 샘플 불러오기'):
    st.session_state['text_a']=SAMPLE_A
    st.session_state['text_b']=SAMPLE_B
    st.session_state.pop('rows',None)
cols=st.columns(2)
for col,key,label in zip(cols,['a','b'],['기준 서류 A','비교 서류 B']):
    with col:
        st.subheader(label)
        st.selectbox('서류 유형',['SR','Draft BL','HBL','MBL','CIPL','기타'],index=0 if key=='a' else 1,key='kind_'+key)
        f=st.file_uploader('PDF / 이미지 / TXT',type=['pdf','png','jpg','jpeg','txt'],key='file_'+key)
        if st.button('문자 추출',key='extract_'+key,disabled=f is None):
            try:
                if f.size>10*1024*1024: raise ValueError('파일은 10MB 이하로 제한됩니다.')
                with tempfile.TemporaryDirectory() as tmp:
                    p=Path(tmp)/('document'+Path(f.name).suffix.lower()); p.write_bytes(f.getvalue())
                    st.session_state['text_'+key]=read_document(str(p))
                st.session_state.pop('rows',None)
            except Exception as e:
                st.error(str(e)); st.session_state['text_'+key]=''; st.session_state.pop('rows',None)
        st.text_area('추출 텍스트 (원본과 대조 후 수정)',height=280,key='text_'+key,on_change=lambda:st.session_state.pop('rows',None))
if st.button('서류 정합성 검증',type='primary'):
    a,b=[st.session_state.get('text_'+k,'') for k in ['a','b']]
    if not a.strip() or not b.strip(): st.error('두 서류의 텍스트가 필요합니다.')
    else: st.session_state['rows']=compare(extract(a),extract(b))
if 'rows' in st.session_state:
    rows=st.session_state['rows']
    for col,status in zip(st.columns(3),['일치','불일치','확인 필요']): col.metric(status,sum(r[-1]==status for r in rows))
    st.table([dict(zip(['항목','기준값','비교값','판정'],[*r[:3],{'일치':'🟢 일치','불일치':'🔴 불일치','확인 필요':'🟡 확인 필요'}[r[-1]]])) for r in rows])
    out=io.StringIO(); w=csv.writer(out); w.writerow(['항목','기준값','비교값','판정']); w.writerows([["'"+v if v.startswith(('=','+','-','@','\t','\r')) else v for v in r] for r in rows]); st.download_button('CSV 다운로드',out.getvalue().encode('utf-8-sig'),'comparison.csv','text/csv')
st.caption('영문 라벨과 콜론 형식 중심의 초기 버전입니다. 복잡한 표, 복수 품목 및 OCR 오인식은 수동 확인이 필요합니다.')
