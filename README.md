# caretsoft-web

caretsoft 소개 사이트 (caretsoft.co.kr 예정). ㈜칼렛바이오 운영.

## 구성
- `index.html` — 메인 페이지 (프로그램 소개, 다운로드, 사용 팁, 공지)
- `box.html` — CaretBox 택배박스 계산기
- `banners/` — 칼렛스토어·리펄프테이프·스텝포넷제로 하우스 배너
- `img/` — 스크린샷

## 배포
Cloudflare Workers(정적 자산)가 `main` 브랜치를 자동 배포합니다. 빌드 과정 없음.
- `api/apps.json` — 프로그램이 읽는 원격 설정(배너·최신 버전·공지)

문의: cs@caretbio.com
