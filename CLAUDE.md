# caretsoft-web 작업 규칙

- 대표 이름은 영문(CaretCapture·CaretImage·CaretPDF·CaretZip·CaretCare·CaretView·CaretBox·CaretCalm)으로 쓰고, 국문 이름(칼렛캡처·칼렛이미지·칼렛PDF·칼렛압축·칼렛케어·칼렛뷰·칼렛박스·칼렛멍)은 부연 설명 줄에 붙인다(홈 카드 '칼렛캡처 · 화면 캡처 · Windows', 프로그램 머리글 아랫줄, 다운로드 메뉴 설명). 해외 언어판도 같은 방식(대표 영문 + 그 나라 말 설명). 프로그램 안에서는 `APP`·`APP_KO`. 설치 이름·다운로드 주소·집계 키·데이터는 영문 그대로 유지한다.
- 사용자에게 보이는 기능을 새로 내거나 고치면 `updates.html`(caretsoft.co.kr/updates) 맨 위에 항목을 추가하고(날짜·프로그램·제목·바뀐 점, id는 앵커), 큰 것은 홈 '업데이트 · 공지' 최신 목록도 바꾼다. 피클 지시서의 '업데이트 소식 글' 목록에도 넣는다.
- 사이트 반영은 main에 바로 올리지 않는다. `claude/...` 브랜치로 PR만 만든다.
- 합치기(merge)는 샘이 '합쳐'라고 할 때만 한다. main에 합쳐지면 Cloudflare Workers가 자동 배포한다.
- 공유 이미지(og_*.jpg)를 바꾸면 카카오 공유 디버거에서 캐시를 초기화해야 카톡 미리보기가 바뀐다.
- `api/apps.json`은 설치된 프로그램이 읽는 원격 설정(배너·최신 버전·공지)이다. 형식을 바꾸면 프로그램이 깨질 수 있으니 필드는 추가만 한다.
- `apps/`는 프로그램 소스다(사이트에 공개되지 않음). 여기를 고친 PR은 GitHub Actions가 Windows 설치 파일을 빌드·자체 점검하고, main에 합쳐지면 릴리스를 발행한다. 다운로드 주소는 `caretsoft.co.kr/download/<앱>`(Worker가 최신 릴리스로 연결·집계).
- 프로그램 버전은 각 `.py`의 `VERSION`, 설치 마법사 GUID는 `apps/installer/apps.json`(바꾸지 않는다).
- 제휴 상품 카드(`aff.js`, 쿠팡파트너스 · 토스쇼핑 쉐어링크, 자리: 페이지의 `<div class="aff" data-slot="…">`, 블로그는 `blog` 자리로 목록·모든 글에 같이 나옴)는 관리자 '제휴 상품' 탭에서 관리한다. 쿠팡파트너스는 샘 개인 명의. 쉐어링크는 토스쇼핑 앱 [쉐어링크 공유하기]로 만든 toss.im/_m/·toss.shopping/ 링크만 받는다(Open API 상품 조회는 토스 인증 크리에이터 전용, 링크 발급 API는 고정 서버 IP 필요라 Workers에선 안 씀). 대가성 문구는 제휴사별로 자동, 토스 사진은 자르거나 고치지 않고 가격은 적지 않는다(가격 나열형 사이트 금지). 칼렛스토어가 파는 상품은 넣지 않고, 프로그램 안 배너에는 넣지 않는다. 떠다니는 배너·자동 실행 금지.
- 블로그(caretsoft.co.kr/blog)는 D1 `blog_posts`에 있고 관리자 '블로그' 탭에서 쓴다(`src/blog.js`). 피클은 블로그 작성자 계정(아이디 pickle, 비밀 값 BLOG_KEY)으로 블로그 탭만 쓴다. sitemap.xml·rss.xml은 Worker가 정적 파일에 발행 글을 덧붙여 내보낸다.
- 분석 데이터(`src/analytics.js`): 방문은 `hit.js`→`/api/hit`→`pageviews`, 다운로드는 `downloads`(유입·기기·시간대·익명 방문자 값), 설치 사용자는 `pings`·`first_seen`(무작위 설치 번호). IP·쿠키는 저장하지 않는다. 새 사이트 페이지에는 `<script src="/hit.js" defer></script>`를 넣는다.
- CaretZip(한글 이름 칼렛압축, `apps/caretzip.py`, 엔진 `apps/zipengine.py`)은 7-Zip(7z.exe·7z.dll, LGPL)을 함께 넣는다. 빌드 때 GitHub Actions가 러너의 7-Zip을 `apps/vendor/7z/`로 복사한다(저장소에는 넣지 않음). 오른쪽 클릭 메뉴는 `installer/build.py`의 `context_menu()`가 만든다.
- CaretCare(`apps/caretcare.py`, 엔진 `apps/careengine.py`)는 자체 백신 엔진 없이 Microsoft Defender 상태를 읽고 검사를 맡긴다. 레지스트리 청소·메모리 부스터는 넣지 않는다. 누를 때만 일하고 상주 감시는 없다(광고 없애기의 '기다렸다 잡기'도 사용자가 누른 뒤 창이 켜져 있는 30분 동안만). 광고 차단은 창 닫기·자동 실행 끄기·예약 작업 끄기·HKCU Windows 광고 값만 쓰고, 다른 프로그램 파일을 지우거나 고치지 않는다. 지우는 건 고른 것만, 사용자 파일은 휴지통으로.
- 칼렛멍(`calm.html`, caretsoft.co.kr/calm)은 웹 멍 화면이다. 자연 소리(불·파도·싱잉볼·목탁·우주)는 Web Audio로 직접 합성하고, 음악은 위키미디어 공용의 퍼블릭 도메인·CC 녹음만 그 서버에서 재생한다(출처는 페이지 '음원 출처'). 장면 위에는 광고를 띄우지 않고 끝 화면에만 쿠팡(`calm` 자리)·칼렛스토어 배너를 둔다. 반야심경은 전통 한문 독송문만 쓴다.
- 프로그램 하단 배너는 3칸(`caretui.BannerRow`): 1번 main(칼렛스토어), 2번 side(마이마이미), 3번 third(칼렛소프트 서비스: 칼렛멍·휴대폰 점검 등). 창이 좁으면 2칸·1칸으로 줄고, CaretCapture 홈은 좁아서 한 자리에서 세 칸을 차례로 돌린다. 배너 연결 주소는 caretstore.co.kr·mymyme.app·caretsoft.co.kr만.
- CaretView(한글 이름 칼렛뷰, `apps/caretview.py`, 엔진 `apps/viewengine.py`)는 사진 뷰어·간단 편집·인쇄. 사진 위에는 광고를 띄우지 않고, 전체 화면·슬라이드쇼에서는 하단 배너도 숨긴다. 무거운 부품(rawpy·pillow-jxl·resvg·pillow-heif)은 그 형식을 열 때만 불러온다. 인쇄는 Windows 인쇄 창(PrintDlgW)+GDI로 직접(pywin32 없음). 원본은 묻고 나서만 덮어쓰고, 일괄 변환은 원본 옆 `CaretView` 폴더에 저장. 파일 연결·오른쪽 클릭 메뉴는 `installer/apps.json`의 `assoc`.
