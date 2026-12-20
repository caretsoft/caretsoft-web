# caretsoft-web 작업 규칙

- 사이트 반영은 main에 바로 올리지 않는다. `claude/...` 브랜치로 PR만 만든다.
- 합치기(merge)는 샘이 '합쳐'라고 할 때만 한다. main에 합쳐지면 Cloudflare Workers가 자동 배포한다.
- 공유 이미지(og_*.jpg)를 바꾸면 카카오 공유 디버거에서 캐시를 초기화해야 카톡 미리보기가 바뀐다.
- `api/apps.json`은 설치된 프로그램이 읽는 원격 설정(배너·최신 버전·공지)이다. 형식을 바꾸면 프로그램이 깨질 수 있으니 필드는 추가만 한다.
- `apps/`는 프로그램 소스다(사이트에 공개되지 않음). 여기를 고친 PR은 GitHub Actions가 Windows 설치 파일을 빌드·자체 점검하고, main에 합쳐지면 릴리스를 발행한다. 다운로드 주소는 `caretsoft.co.kr/download/<앱>`(Worker가 최신 릴리스로 연결·집계).
- 프로그램 버전은 각 `.py`의 `VERSION`, 설치 마법사 GUID는 `apps/installer/apps.json`(바꾸지 않는다).
- 블로그(caretsoft.co.kr/blog)는 피클이 `blog/posts/*.md`에 글을 쓰고 `python3 scripts/build_blog.py`로 만든다. 방법은 `docs/pickle-blog.md`. 피클 PR은 `pickle/...` 브랜치, 블로그 경로만 고친다(자동 점검). 합치기는 똑같이 샘의 '합쳐'.
- 홈 '사용 팁' 카드(`<!-- blog:start -->`~`end`)와 rss.xml·sitemap.xml의 블로그 줄은 빌드 스크립트가 고친다. 손으로 고치지 않는다.
