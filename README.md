# Smart Doc Checker v3.0
PDF BL / XLSX CIPL 비교용 공개 시연 프로그램. 실제 고객 문서 업로드 금지.
## 배포
기존 GitHub 저장소에 ZIP 내부 7개 파일을 같은 이름으로 덮어쓰고 Commit changes. 기존 Streamlit URL 유지. requirements.txt 변경으로 재설치될 수 있음.
로컬: pip install -r requirements.txt; streamlit run app.py. 이미지 OCR은 Tesseract 별도 설치.
## 사용
두 파일을 선택하고 각각 문자 및 데이터 추출. 추출 텍스트 및 13개 검증 항목을 원본과 대조하여 수정 후 비교, CSV 다운로드.
일반 XLSX의 모든 시트를 읽고 인접 라벨/값을 추출한다. 복잡한 표, 병합셀, 수식 캐시 누락, 합계 계산은 수동 확인 필요. 암호화/DRM 파일은 지원하지 않는다. 컨테이너별 중량과 seal은 컨테이너번호=값; 컨테이너번호=값 형식. HS 코드는 순서 무관 비교하되 자릿수 차이는 불일치. 서류 유형 선택은 표시용이다.
테스트는 로컬 로직 중심이며 실제 Streamlit 배포 및 OCR 통합 검증은 미완료. 실제 첨부 서류는 배포 파일에 포함하지 않음.
