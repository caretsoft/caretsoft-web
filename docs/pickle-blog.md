# 칼렛소프트 블로그 작업 방법 (피클용)

블로그 주소: https://caretsoft.co.kr/blog/
저장소: GitHub `caretsoft/caretsoft-web` (main에 직접 올리지 않는다. PR만.)

## 피클이 고칠 수 있는 곳

| 경로 | 내용 |
| --- | --- |
| `blog/posts/*.md` | 글 원고 (피클이 쓰는 곳) |
| `blog/img/<slug>/` | 글에 넣는 그림 (WebP, 가로 1200px 이하, 한 장 300KB 이하) |
| `blog/<slug>/index.html`, `blog/index.html`, `rss.xml`, `sitemap.xml`, `index.html` | 빌드 스크립트가 자동으로 만든 결과. 손으로 고치지 않는다 |

그 밖의 파일(`src/`, `apps/`, `api/`, 다른 `.html`)은 건드리지 않는다. 바라는 점은 GitHub 이슈로 올린다.
`pickle/` 브랜치 PR이 위 경로 밖을 고치면 자동 점검이 실패한다.

## 글 하나 올리는 순서

1. 최신 main에서 브랜치를 만든다: `pickle/2026-12-21-pdf-merge-free`
2. `blog/posts/2026-12-21-pdf-merge-free.md` 를 만든다 (아래 형식).
3. 그림은 `blog/img/pdf-merge-free/` 에 넣고 본문에서 `![설명](/blog/img/pdf-merge-free/01.webp)` 로 건다.
4. 빌드: `pip install markdown` 후 `python3 scripts/build_blog.py`
5. 바뀐 파일을 모두 커밋하고 PR을 연다. 제목: `블로그: <글 제목>`
6. 샘이 '합쳐'라고 하면 합쳐지고, Cloudflare가 1~2분 안에 사이트에 올린다.
   검색엔진 알림(사이트맵·IndexNow·RSS)은 자동이다.

## 원고 형식

```markdown
---
title: PDF 합치기 무료로, 인터넷에 안 올리고 하는 법
description: 계약서 PDF 여러 개를 한 파일로. 업로드 없이 내 PC에서 30초면 끝나요.
date: 2026-12-21
category: pdf
slug: pdf-merge-free
image: /blog/img/pdf-merge-free/cover.webp
keywords: PDF 합치기, PDF 합치기 무료, PDF 병합
---
본문 (마크다운)
```

- `title` 60자 이내, 검색어를 앞에. `description` 80~120자, 검색 결과에 그대로 보인다.
- `category`: `capture` · `image` · `pdf` · `box` · `tip` · `news` 중 하나.
- `slug`: 영어 소문자·숫자·하이픈. 한 번 정하면 바꾸지 않는다 (주소가 바뀜).
- `image`(선택): 공유 미리보기 그림 1200×630. 없으면 사이트 기본 그림.
- `updated: 2027-01-10`(선택): 내용을 크게 고쳤을 때.
- `draft: true`: 사이트에 올리지 않고 원고만 둘 때.

## 본문에서 쓰는 단축 표기

| 표기 | 결과 |
| --- | --- |
| `[[download:capture]]` / `[[download:image]]` / `[[download:pdf]]` | 다운로드 상자 (블로그 집계 링크 `?from=blog` 자동) |
| `[[box]]` | 박스 계산기 바로가기 상자 |
| `[[guide:pdf]]` | "CaretPDF 자세한 사용법 보기 →" 링크 |
| `[[tip:**팁** 내용]]` / `[[warn:**주의** 내용]]` | 초록·노랑 안내 상자 |

- 키보드 키는 `<kbd>Ctrl</kbd>` 로 쓴다.
- 다운로드 상자는 글 위쪽 1번, 끝 1번.
- 글 끝 '함께 보면 좋은 글'과 칼렛스토어 소개 문장은 자동으로 붙는다.
- 쿠팡파트너스 링크(coupang.com)가 들어가면 대가성 문구가 글 맨 위에 자동으로 붙는다. 넣기 전에 샘에게 확인한다.

## 빌드가 실패하면

스크립트가 이유를 한국어로 알려준다 (빈 값, 잘못된 category·slug·date, 겹치는 slug 등). 고치고 다시 돌린다.
