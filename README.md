# Smart Doc Checker Web
공개 시연용 선적서류 2개 비교 프로그램. 실제 고객 서류 사용 금지.

## 배포
GitHub 공개 저장소에 app.py, checker.py, requirements.txt, packages.txt를 업로드하고 Streamlit Community Cloud에서 app.py를 선택합니다.
## 로컬 실행
pip install -r requirements.txt
streamlit run app.py
이미지 OCR에는 Tesseract 및 영어 언어 데이터 설치가 필요합니다.
## 사용
가상 샘플 불러오기 또는 두 파일을 각각 선택하고 문자 추출을 누릅니다. 추출 텍스트를 확인하고 서류 정합성 검증을 누릅니다. CSV 다운로드 가능.
영문 라벨: 값 형식 중심이며 실제 신고 적합성은 판단하지 않습니다.
