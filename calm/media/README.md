# 칼렛멍 영상·사진 넣는 곳

뮤즈가 만든 파일을 이 폴더에 넣고 `manifest.json`에 적으면 칼렛멍이 바로 씁니다.
적힌 것이 없으면 Unsplash 사진 → 그림 순서로 대신 보여 줍니다.

```json
{
  "fire":   { "video": "fire.mp4",   "video_v": "fire-v.mp4",   "photo": "fire.jpg",   "credit": "뮤즈 제작 (AI)" },
  "bowl":   { "video": "bowl.mp4",   "video_v": "bowl-v.mp4",   "photo": "bowl.jpg",   "credit": "뮤즈 제작 (AI)" },
  "moktak": { "video": "moktak.mp4", "video_v": "moktak-v.mp4", "photo": "moktak.jpg", "credit": "뮤즈 제작 (AI)" },
  "waves":  { "video": "waves.mp4",  "video_v": "waves-v.mp4",  "photo": "waves.jpg",  "credit": "뮤즈 제작 (AI)" },
  "space":  { "video": "space.mp4",  "video_v": "space-v.mp4",  "photo": "space.jpg",  "credit": "뮤즈 제작 (AI)" }
}
```

## 실제 영상 (비 오는 날 · 가을 낙엽)

`sources.json`에 Pexels 영상 번호를 적어 `claude/...` 브랜치에 올리면, GitHub Actions(`칼렛멍 영상 만들기`)가
받아서 이음새 없는 반복 영상(가로 1920 · 세로 720×1280)과 첫 화면 사진을 만들어 같은 브랜치에 커밋합니다.
`preview`에 후보를 적으면 장면 6장과 움직임 확인 그림만 만듭니다. 편집기는 `tools/calm_media.py`.
