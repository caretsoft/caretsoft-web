# 칼렛멍(calm.html) 영어·일본어판 만들기: en/calm.html · ja/calm.html
#   python3 tools/i18n_calm.py        (i18n_build.py 가 끝에 불러 같이 만든다)
# calm.html(한국어 원문)을 고치면 다시 돌린다. 생성된 en/ja 파일은 손으로 고치지 않는다.
# 바꾸는 것: 화면 글자·FAQ·JSON-LD·공유 문구, 반야심경(한문 원문 + 그 나라 말 풀이),
#   한국 전용 부분(쿠팡 자리·칼렛스토어 배너·카카오톡·밴드·휴대폰 점검·한국어 장면 랜딩·앱 설치) 빼기,
#   끝 화면 배너는 마이마이미 영어·일본어판(블로그와 같은 규칙).
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://caretsoft.co.kr"
HAN = re.compile("[가-힣]")

# (한국어, English, 日本語) — 긴 것부터 바꾼다
T = [
 ("CaretCalm(칼렛멍) — 불멍·빗소리·가을 바람·파도·우주, 혼자 멍 때리는 시간 | caretsoft 칼렛소프트",
  "CaretCalm — Fireplace, rain, ocean waves and space: free relaxing screen with calming sounds | caretsoft",
  "CaretCalm — 焚き火・雨音・波・宇宙、ぼーっとする時間の無料ヒーリング画面 | caretsoft"),
 ("불멍, 비 오는 날, 가을 낙엽과 바람, 싱잉볼 명상, 목탁과 반야심경, 파도, 우주의 고요함. 설치 없이 휴대폰·PC에서 바로 켜는 무료 멍 때리기 화면과 클래식 플레이리스트, 꺼짐 타이머.",
  "Fireplace, rainy day, autumn leaves and wind, singing bowl meditation, moktak and the Heart Sutra, ocean waves, the quiet of space. A free relaxing screen with a classical playlist and sleep timer — no install, on phone or PC.",
  "焚き火、雨の日、秋の落ち葉と風、シンギングボウル瞑想、木魚と般若心経、波、宇宙の静けさ。インストール不要でスマホ・PCからすぐ使える無料のぼーっと画面。クラシックのプレイリストとオフタイマー付き。"),
 ("불멍·빗소리·가을 바람·싱잉볼·목탁·파도·우주. 설치 없이 바로 켜는 무료 멍 화면과 클래식.",
  "Fireplace, rain, autumn wind, singing bowl, moktak, waves, space. A free relaxing screen with classical music, no install.",
  "焚き火・雨音・秋風・シンギングボウル・木魚・波・宇宙。インストール不要の無料ヒーリング画面とクラシック。"),
 ("CaretCalm 칼렛멍 — 혼자 멍 때리는 시간", "CaretCalm — time to simply zone out", "CaretCalm — ひとりでぼーっとする時間"),
 ("불멍·빗소리·파도 등 멍 때리기 화면과 명상 음악 (웹)", "Relaxing scenes (fireplace, rain, waves) with meditation music (web)", "焚き火・雨音・波などのぼーっと画面と瞑想音楽（Web）"),
 ("모든 최신 브라우저", "Any modern browser", "最新のブラウザすべて"),
 ("caretsoft (㈜칼렛바이오)", "caretsoft (Caretbio Inc.)", "caretsoft（Caretbio Inc.）"),
 # FAQ (본문·JSON-LD 공통)
 ("칼렛멍(CaretCalm)은 무료인가요?", "Is CaretCalm free?", "CaretCalmは無料ですか？"),
 ("네. 설치·회원가입 없이 무료예요. 장면 위에는 광고를 띄우지 않아요.", "Yes. It is free, with no install or sign-up, and no ads are shown over the scenes.", "はい。インストールも会員登録も不要で無料です。シーンの上に広告は表示しません。"),
 ("설치 없이 휴대폰·PC에서 쓸 수 있나요?", "Can I use it on my phone or PC without installing anything?", "インストールなしでスマホ・PCで使えますか？"),
 ("네. 휴대폰·PC 브라우저에서 바로 켜져요. 휴대폰은 홈 화면에 앱처럼 설치할 수도 있어요.", "Yes. It opens right in your phone or PC browser.", "はい。スマホ・PCのブラウザですぐに開けます。"),
 ("소리와 음악은 어디서 오나요?", "Where do the sounds and music come from?", "音と音楽はどこから来ていますか？"),
 ("불·파도·싱잉볼·목탁·우주 같은 자연 소리는 이 페이지가 브라우저에서 직접 합성하고, 음악은 위키미디어 공용의 퍼블릭 도메인·CC 녹음만 재생해요. 장면 사진·영상은 Unsplash·Pexels 무료 라이선스와 직접 만든 것만 써요. 출처는 페이지의 '사진·음원 출처'에 적어 뒀어요.",
  "Nature sounds such as fire, waves, singing bowl, moktak and space are synthesized by this page in your browser, and the music is played only from public-domain or CC recordings on Wikimedia Commons. Scene photos and videos are free-licensed (Unsplash, Pexels) or our own. Sources are listed under 'Photo and music credits'.",
  "焚き火・波・シンギングボウル・木魚・宇宙などの自然音はこのページがブラウザ内で直接合成し、音楽はウィキメディア・コモンズのパブリックドメイン・CC録音だけを再生します。シーンの写真・動画はUnsplash・Pexelsの無料ライセンスか自作のものだけです。出典は「写真・音源の出典」に記載しています。"),
 ("타이머는 어떻게 끄고 켜나요?", "How do I set or turn off the timer?", "タイマーはどうやって設定・解除しますか？"),
 ("화면을 누르면 조작 버튼이 나오고, 거기서 10분·30분·1시간을 고르거나 '타이머 끔'을 누르면 돼요. 정한 시간이 지나면 '잘 쉬셨어요' 화면이 나와요.",
  "Tap the screen to show the controls, then choose 10 min, 30 min or 1 hour, or 'Timer off'. When the time is up, a 'Hope you rested well' screen appears.",
  "画面をタップすると操作ボタンが出るので、10分・30分・1時間を選ぶか「タイマーオフ」を押してください。時間になると「おつかれさまでした」の画面が出ます。"),
 ("장면은 어떤 것이 있나요?", "What scenes are there?", "どんなシーンがありますか？"),
 ("불멍, 비 오는 날, 가을 낙엽·바람, 싱잉볼 명상, 목탁·반야심경, 파도, 우주의 고요함 7가지예요. 첫 화면에서 기분(분위기 내고 싶을 때·혼자 있고 싶을 때·멍 때릴 때·마음 다스릴 때)을 골라도 알맞은 장면이 켜져요.",
  "Seven: fireplace, rainy day, autumn leaves and wind, singing bowl meditation, moktak and the Heart Sutra, ocean waves, and the quiet of space. You can also pick a mood on the first screen and a matching scene starts.",
  "焚き火、雨の日、秋の落ち葉と風、シンギングボウル瞑想、木魚と般若心経、波、宇宙の静けさの7つです。最初の画面で気分を選ぶと、合ったシーンが始まります。"),
 ("장면 주소를 친구에게 보낼 수 있나요?", "Can I send a scene to a friend?", "シーンを友だちに送れますか？"),
 ("네. 장면마다 주소가 있어요. 예를 들어 /calm#fire는 불멍, /calm#rain은 비 오는 날이에요. 공유 버튼으로 보내면 돼요.",
  "Yes. Each scene has its own address, for example /en/calm#fire for the fireplace and /en/calm#rain for the rainy day. Use the share button.",
  "はい。シーンごとにアドレスがあります。例えば /ja/calm#fire は焚き火、/ja/calm#rain は雨の日です。共有ボタンで送れます。"),
 ("광고가 나오나요?", "Are there ads?", "広告は出ますか？"),
 ("장면 위에는 광고를 띄우지 않아요. 끝 화면에만 제휴 상품이 나와요.", "No ads are shown over the scenes. The end screen shows one banner for our other free service.", "シーンの上に広告は出しません。終了画面に当社の別の無料サービスのバナーが1つ出るだけです。"),
 # 시작 화면
 ("caretsoft 칼렛소프트", "caretsoft", "caretsoft"),
 ("<b>칼렛멍</b> · 혼자 멍 때리는 시간.<br>지금 기분을 고르면 화면과 소리, 음악을 맞춰 드려요.",
  "Time to simply zone out.<br>Pick your mood and we'll set the scene, sounds and music.",
  "ひとりでぼーっとする時間。<br>今の気分を選ぶと、画面と音、音楽を合わせます。"),
 ("↗ 칼렛멍 공유하기", "↗ Share CaretCalm", "↗ CaretCalmを共有"),
 ("분위기 내고 싶을 때", "Set the mood", "雰囲気を出したいとき"),
 ("장작불 · 쇼팽 녹턴", "Fireplace · Chopin nocturne", "焚き火 · ショパンのノクターン"),
 ("혼자 있고 싶을 때", "Need some alone time", "ひとりになりたいとき"),
 ("우주의 고요함 · 사티", "Quiet of space · Satie", "宇宙の静けさ · サティ"),
 ("멍 때릴 때", "Just zone out", "ぼーっとしたいとき"),
 ("밤바다 파도 · 베토벤 월광", "Night ocean waves · Beethoven Moonlight", "夜の海の波 · ベートーヴェン「月光」"),
 ("마음 다스릴 때", "Calm your mind", "心を落ち着けたいとき"),
 ("싱잉볼 호흡 · 바흐 G선상의 아리아", "Singing bowl breathing · Bach Air on the G String", "シンギングボウル呼吸 · バッハ「G線上のアリア」"),
 ("장면 바로 고르기", "Pick a scene", "シーンを選ぶ"),
 ("설치 없이 휴대폰·PC에서 바로 돼요. 장면은 실제 사진, 소리는 이 페이지가 직접 만들어 내고, 음악은 저작권이 풀린 녹음만 써요. ",
  "Works on phone and PC with no install. Scenes are real photos, the sounds are generated by this page, and the music uses only copyright-free recordings. ",
  "インストール不要でスマホ・PCですぐ使えます。シーンは実際の写真、音はこのページが直接作り、音楽は著作権の切れた録音だけを使います。"),
 ("이어폰을 끼면 더 좋아요. 화면을 누르면 조작 버튼이 나와요.", "Even better with earphones. Tap the screen to show the controls.", "イヤホンを使うとさらにおすすめ。画面をタップすると操作ボタンが出ます。"),
 ("자주 묻는 질문", "FAQ", "よくある質問"),
 # 장면 이름 (버튼·데이터)
 ("🔥 불멍", "🔥 Fireplace", "🔥 焚き火"), ("🌧️ 비 오는 날", "🌧️ Rainy day", "🌧️ 雨の日"), ("🍂 가을 낙엽 · 바람", "🍂 Autumn leaves · wind", "🍂 秋の落ち葉 · 風"),
 ("🔔 싱잉볼 명상", "🔔 Singing bowl", "🔔 シンギングボウル"), ("🪵 목탁 · 반야심경", "🪵 Moktak · Heart Sutra", "🪵 木魚 · 般若心経"), ("🌊 파도", "🌊 Ocean waves", "🌊 波"),
 ("🌌 우주의 고요함", "🌌 Quiet of space", "🌌 宇宙の静けさ"),
 ('var SCENES = { fire: "불멍", rain: "비 오는 날", leaves: "가을 낙엽 · 바람", bowl: "싱잉볼 명상", moktak: "목탁 · 반야심경", waves: "파도", space: "우주의 고요함" };',
  'var SCENES = { fire: "Fireplace", rain: "Rainy day", leaves: "Autumn leaves · wind", bowl: "Singing bowl meditation", moktak: "Moktak · Heart Sutra", waves: "Ocean waves", space: "Quiet of space" };',
  'var SCENES = { fire: "焚き火", rain: "雨の日", leaves: "秋の落ち葉 · 風", bowl: "シンギングボウル瞑想", moktak: "木魚 · 般若心経", waves: "波", space: "宇宙の静けさ" };'),
 # 장면 위 조작
 ("← 처음으로", "← Start", "← 最初へ"), ("↗ 공유", "↗ Share", "↗ 共有"), ("전체 화면", "Full screen", "全画面"),
 ('aria-label="칼렛멍 공유하기"', 'aria-label="Share CaretCalm"', 'aria-label="CaretCalmを共有"'),
 ('<h3 id="shTitle">칼렛멍 공유하기</h3><p>지친 친구에게 멍 때리는 시간을 보내 주세요.</p>',
  '<h3 id="shTitle">Share CaretCalm</h3><p>Send a friend a moment to slow down.</p>',
  '<h3 id="shTitle">CaretCalmを共有</h3><p>疲れた友だちに、ぼーっとする時間を送りましょう。</p>'),
 ('<button type="button" id="shKakao"><i>💬</i>카카오톡</button><a id="shBand" target="_blank" rel="noopener"><i>🅑</i>밴드</a><a id="shFb" target="_blank" rel="noopener"><i>ⓕ</i>페이스북</a>',
  '<button type="button" id="shKakao" hidden></button><a id="shBand" hidden></a><a id="shFb" target="_blank" rel="noopener"><i>ⓕ</i>Facebook</a>',
  '<button type="button" id="shKakao" hidden></button><a id="shBand" hidden></a><a id="shFb" target="_blank" rel="noopener"><i>ⓕ</i>Facebook</a>'),
 ('aria-label="공유 주소"', 'aria-label="Link to share"', 'aria-label="共有するアドレス"'),
 ('id="shCopy">복사</button>', 'id="shCopy">Copy</button>', 'id="shCopy">コピー</button>'),
 ('id="shClose">닫기</button>', 'id="shClose">Close</button>', 'id="shClose">閉じる</button>'),
 ('id="credClose">닫기</button>', 'id="credClose">Close</button>', 'id="credClose">閉じる</button>'),
 ('<div class="t">마하반야바라밀다심경</div>', '<div class="t">摩訶般若波羅蜜多心經 · The Heart Sutra</div>', '<div class="t">摩訶般若波羅蜜多心經</div>'),
 ('<b id="nowScene">불멍</b><small id="nowMusic">음악 꺼짐</small>', '<b id="nowScene">Fireplace</b><small id="nowMusic">Music off</small>', '<b id="nowScene">焚き火</b><small id="nowMusic">音楽オフ</small>'),
 ('<div class="ctl">소리 <input', '<div class="ctl">Sound <input', '<div class="ctl">音 <input'),
 ('id="mToggle">음악</button>', 'id="mToggle">Music</button>', 'id="mToggle">音楽</button>'),
 ('title="다음 곡"', 'title="Next track"', 'title="次の曲"'),
 ('data-t="0">타이머 끔</button><button class="ib" data-t="10">10분</button><button class="ib" data-t="30">30분</button><button class="ib" data-t="60">1시간</button>',
  'data-t="0">Timer off</button><button class="ib" data-t="10">10 min</button><button class="ib" data-t="30">30 min</button><button class="ib" data-t="60">1 hour</button>',
  'data-t="0">タイマーオフ</button><button class="ib" data-t="10">10分</button><button class="ib" data-t="30">30分</button><button class="ib" data-t="60">1時間</button>'),
 # 끝 화면
 ('<h2 style="text-align:center">잘 쉬셨어요</h2>', '<h2 style="text-align:center">Hope you rested well</h2>', '<h2 style="text-align:center">おつかれさまでした</h2>'),
 ("오늘도 수고 많았어요. 조금 더 머물러도 괜찮아요.", "You did well today. Feel free to stay a little longer.", "今日もよくがんばりました。もう少しここにいても大丈夫です。"),
 ("조금 더 있기 (10분)", "Stay a bit longer (10 min)", "もう少しいる（10分）"),
 ('style="text-decoration:none">처음으로</a>', 'style="text-decoration:none">Start over</a>', 'style="text-decoration:none">最初へ</a>'),
 # 출처
 ("<h3>사진·음원 출처</h3>", "<h3>Photo and music credits</h3>", "<h3>写真・音源の出典</h3>"),
 ('id="credOpen">사진·음원 출처</a>', 'id="credOpen">Photo and music credits</a>', 'id="credOpen">写真・音源の出典</a>'),
 ("장면 사진은 Unsplash의 무료 사진, 비 오는 날·가을 장면은 Pexels의 무료 영상을 칼렛소프트가 반복 영상으로 편집한 것이에요(두 라이선스 모두 상업적 사용 가능, 출처 표시 의무 없음). 불러오지 못하면 그림으로 바꿔 보여 줘요.",
  "Scene photos are free Unsplash photos; the rainy day and autumn scenes are free Pexels videos that caretsoft edited into loops (both licenses allow commercial use without attribution). If they fail to load, a drawing is shown instead.",
  "シーンの写真はUnsplashの無料写真、雨の日・秋のシーンはPexelsの無料動画をcaretsoftがループ動画に編集したものです（どちらのライセンスも商用利用可・出典表示不要）。読み込めないときはイラストを表示します。"),
 ("자연 소리(장작불·비·바람·낙엽·파도·싱잉볼·목탁·우주 배경음)는 이 페이지가 브라우저에서 직접 합성해요. 녹음 파일을 쓰지 않아요.",
  "Nature sounds (fire, rain, wind, leaves, waves, singing bowl, moktak, space ambience) are synthesized by this page in your browser. No recordings are used.",
  "自然音（焚き火・雨・風・落ち葉・波・シンギングボウル・木魚・宇宙の環境音）はこのページがブラウザ内で直接合成しています。録音ファイルは使っていません。"),
 ("음악은 위키미디어 공용(Wikimedia Commons)에 올라온 저작권이 풀린 녹음을 그 서버에서 바로 재생해요.",
  "Music is streamed directly from copyright-free recordings on Wikimedia Commons.",
  "音楽はウィキメディア・コモンズにある著作権の切れた録音を、そのサーバーから直接再生しています。"),
 ("반야심경은 한문 경전을 우리말 소리로 읽은 전통 독송문이에요. 아래에 나오는 쉬운 풀이는 칼렛소프트가 뜻을 우리말로 옮겨 쓴 것이에요.",
  "The Heart Sutra is shown in its traditional classical Chinese text. The plain-English line under it is caretsoft's own rendering of the meaning.",
  "般若心経は伝統的な漢文の経文で表示しています。下に出るやさしい訳は、caretsoftが意味を日本語にしたものです。"),
 # 음악 목록
 ('trk("사티 — 짐노페디 1번", "Musopen", "퍼블릭 도메인"', 'trk("Satie — Gymnopédie No. 1", "Musopen", "Public domain"', 'trk("サティ — ジムノペディ第1番", "Musopen", "パブリックドメイン"'),
 ('trk("바흐 — G선상의 아리아", "미 공군 현악단 (US Air Force Strings)", "퍼블릭 도메인 (미국 정부 저작물)"',
  'trk("Bach — Air on the G String", "US Air Force Strings", "Public domain (US government work)"',
  'trk("バッハ — G線上のアリア", "アメリカ空軍弦楽団 (US Air Force Strings)", "パブリックドメイン（米国政府著作物）"'),
 ('trk("베토벤 — 월광 소나타 1악장", "Musopen", "퍼블릭 도메인"', 'trk("Beethoven — Moonlight Sonata, 1st mvt.", "Musopen", "Public domain"', 'trk("ベートーヴェン — 月光ソナタ 第1楽章", "Musopen", "パブリックドメイン"'),
 ('trk("쇼팽 — 녹턴 20번 (유작)", "Musopen", "퍼블릭 도메인"', 'trk("Chopin — Nocturne No. 20 (posth.)", "Musopen", "Public domain"', 'trk("ショパン — ノクターン第20番（遺作）", "Musopen", "パブリックドメイン"'),
 ('trk("쇼팽 — 녹턴 Op.9 No.2"', 'trk("Chopin — Nocturne Op. 9 No. 2"', 'trk("ショパン — ノクターン Op.9 No.2"'),
 # 사진 설명
 ('what: "장작불"', 'what: "Campfire"', 'what: "焚き火"'), ('what: "싱잉볼"', 'what: "Singing bowl"', 'what: "シンギングボウル"'),
 ('what: "산사의 등 (DOKYUNG KIM)"', 'what: "Temple lanterns (DOKYUNG KIM)"', 'what: "山寺の灯り (DOKYUNG KIM)"'),
 ('what: "달 뜬 밤바다"', 'what: "Moonlit night sea"', 'what: "月夜の海"'), ('what: "은하수"', 'what: "Milky Way"', 'what: "天の川"'),
 # 스크립트 안 문구
 ('"이 장면은 음악 없이 들어요"', '"This scene plays without music"', '"このシーンは音楽なしで聴きます"'),
 ('"음악 꺼짐"', '"Music off"', '"音楽オフ"'),
 ('"지금은 음악을 불러오지 못했어요 · 자연 소리만 들려요"', '"Couldn\'t load the music right now · nature sounds only"', '"今は音楽を読み込めませんでした · 自然音のみ再生します"'),
 ('"음악을 불러오지 못했어요 · 다음 곡으로"', '"Couldn\'t load the music · skipping to the next track"', '"音楽を読み込めませんでした · 次の曲へ"'),
 ('"들이쉬고" : "내쉬고"', '"Breathe in" : "Breathe out"', '"吸って" : "吐いて"'),
 ('"코로 천천히, 넷까지" : "입으로 길게, 여섯까지"', '"Slowly through the nose, count to four" : "Long through the mouth, count to six"', '"鼻からゆっくり、4つ数えて" : "口から長く、6つ数えて"'),
 ('Math.ceil(left / 60000) + "분 뒤 꺼져요"', '"Turns off in " + Math.ceil(left / 60000) + " min"', 'Math.ceil(left / 60000) + "分後にオフ"'),
 ('" · 연주 "', '" · performed by "', '" · 演奏 "'),
 (">출처</a>", ">source</a>", ">出典</a>"),
 ('"칼렛멍 · " + SCENES[sc] : "칼렛멍 · 혼자 멍 때리는 시간"', '"CaretCalm · " + SCENES[sc] : "CaretCalm · time to simply zone out"', '"CaretCalm · " + SCENES[sc] : "CaretCalm · ひとりでぼーっとする時間"'),
 ('SCENES[sc] + " 틀어 놓고 잠깐 쉬어 가요. 설치 없이 바로 켜져요." : "불멍·빗소리·가을 바람·파도·우주. 설치 없이 바로 켜는 무료 멍 때리기 화면이에요."',
  'SCENES[sc] + " — put it on and take a short break. Opens instantly, no install." : "Fireplace, rain, autumn wind, waves, space. A free relaxing screen that opens instantly, no install."',
  'SCENES[sc] + "を流して、ひと休みしましょう。インストール不要ですぐ開けます。" : "焚き火・雨音・秋風・波・宇宙。インストール不要ですぐ使える無料のぼーっと画面です。"'),
 ('"‘" + SCENES[info.sc] + "’ 공유하기" : "칼렛멍 공유하기"', '"Share ‘" + SCENES[info.sc] + "’" : "Share CaretCalm"', '"「" + SCENES[info.sc] + "」を共有" : "CaretCalmを共有"'),
 ('toast("주소를 복사했어요")', 'toast("Link copied")', 'toast("アドレスをコピーしました")'),
 ('toast("주소를 길게 눌러 복사해 주세요")', 'toast("Press and hold the link to copy it")', 'toast("アドレスを長押ししてコピーしてください")'),
 ('toast("복사했어요 · 카카오톡 대화창에 붙여 넣어 주세요")', 'toast("Copied")', 'toast("コピーしました")'),
 ('toast("주소를 복사해 카카오톡에 붙여 넣어 주세요")', 'toast("Copy the link to share it")', 'toast("アドレスをコピーして共有してください")'),
]

SUTRA_HANJA = ["觀自在菩薩 行深般若波羅蜜多時", "照見五蘊皆空 度一切苦厄", "舍利子 色不異空 空不異色", "色卽是空 空卽是色", "受想行識 亦復如是",
  "舍利子 是諸法空相", "不生不滅 不垢不淨 不增不減", "是故 空中無色 無受想行識", "無眼耳鼻舌身意 無色聲香味觸法", "無眼界 乃至無意識界",
  "無無明 亦無無明盡", "乃至無老死 亦無老死盡", "無苦集滅道 無智亦無得", "以無所得故 菩提薩埵", "依般若波羅蜜多故 心無罣礙",
  "無罣礙故 無有恐怖", "遠離顚倒夢想 究竟涅槃", "三世諸佛 依般若波羅蜜多故", "得阿耨多羅三藐三菩提", "故知 般若波羅蜜多",
  "是大神呪 是大明呪", "是無上呪 是無等等呪", "能除一切苦 眞實不虛", "故說 般若波羅蜜多呪 卽說呪曰",
  "揭諦揭諦 波羅揭諦 波羅僧揭諦 菩提娑婆訶", "揭諦揭諦 波羅揭諦 波羅僧揭諦 菩提娑婆訶", "揭諦揭諦 波羅揭諦 波羅僧揭諦 菩提娑婆訶"]

SUTRA_MEAN = {
 "en": ["When Avalokiteshvara practiced deep wisdom", "he saw that the five parts of body and mind are all empty, and passed beyond all suffering",
  "Shariputra, form is not other than emptiness, and emptiness is not other than form", "Form is emptiness, and emptiness is form",
  "So too are feeling, perception, formation and consciousness", "Shariputra, all things are empty by nature",
  "Not born, not ending; not impure, not pure; not growing, not shrinking", "So in emptiness there is no form, no feeling, perception, formation or consciousness",
  "No eye, ear, nose, tongue, body or mind; no sight, sound, smell, taste, touch or thought", "No world of sight, not even a world of consciousness",
  "No ignorance, and no end of ignorance", "No old age and death, and no end of old age and death",
  "No suffering, no cause, no ending, no path; no knowing and no attaining", "Because there is nothing to attain, the one who seeks awakening",
  "relies on wisdom, and the mind is free of obstacles", "With no obstacles, there is no fear",
  "Far from upside-down, empty thoughts, at last there is peace", "All buddhas of past, present and future rely on this wisdom",
  "and reach the highest, truest awakening", "So know that this wisdom", "is a great sacred mantra, a great bright mantra",
  "the highest mantra, a mantra beyond compare", "It removes all suffering, and it is true, not false", "So the mantra of wisdom is spoken, like this",
  "Gone, gone, gone beyond, gone altogether beyond — awakening, so be it", "Gone, gone, gone beyond, gone altogether beyond — awakening, so be it",
  "Gone, gone, gone beyond, gone altogether beyond — awakening, so be it"],
 "ja": ["観音さまが深い智慧の行をされていたとき", "体と心をつくる五つがみな空であると見て、すべての苦しみを越えられた",
  "舎利子よ、形あるものは空と異ならず、空は形あるものと異ならない", "形あるものはそのまま空であり、空はそのまま形あるものである",
  "感じること・思うこと・行うこと・知ることもまた同じである", "舎利子よ、すべてのものは本来空である",
  "生まれることも滅することもなく、汚れることも清らかになることもなく、増えることも減ることもない", "だから空の中には形もなく、感じ・思い・行い・知ることもない",
  "目・耳・鼻・舌・体・心もなく、色・音・香り・味・触れるもの・思うこともない", "見える世界もなく、意識の世界もない",
  "迷いもなく、迷いが尽きることもない", "老いと死もなく、老いと死が尽きることもない",
  "苦しみもその原因も、その消滅もそこへの道もなく、知ることも得ることもない", "得るものがないからこそ、悟りを求める人は",
  "智慧に頼って心にこだわりがない", "こだわりがないから恐れもない",
  "さかさまの空しい思いから遠く離れ、ついに安らぎに至る", "過去・現在・未来のすべての仏もこの智慧に頼って",
  "この上ない正しい悟りを得られた", "だから知りなさい、この智慧は", "大いなる神秘の真言であり、大いなる明るい真言であり",
  "この上ない真言であり、比べるもののない真言である", "すべての苦しみを取り除き、真実で偽りがない", "そこで智慧の真言を説く、それはこうである",
  "行こう、行こう、彼岸へ行こう、皆で彼岸へ渡ろう、悟りよ、幸いあれ", "行こう、行こう、彼岸へ行こう、皆で彼岸へ渡ろう、悟りよ、幸いあれ",
  "行こう、行こう、彼岸へ行こう、皆で彼岸へ渡ろう、悟りよ、幸いあれ"],
}

MYMY = {
 "en": ('<a class="house" href="https://mymyme.app/?lang=en&amp;utm_source=caretsoft&amp;utm_medium=calm_end&amp;utm_campaign=calm_en" target="_blank" rel="noopener"><div><b>MyMyMe — get to know yourself</b><small>Free personality and fortune tests, in English</small></div><span class="go">Try it →</span></a>'),
 "ja": ('<a class="house" href="https://mymyme.app/?lang=ja&amp;utm_source=caretsoft&amp;utm_medium=calm_end&amp;utm_campaign=calm_ja" target="_blank" rel="noopener"><div><b>MyMyMe — 自分を知るための無料テスト</b><small>性格・運勢の無料テスト（日本語）</small></div><span class="go">試してみる →</span></a>'),
}
MORE = {
 "en": '<p style="margin-top:26px;font-size:13px;color:#6f757e">Take a break from PC chores too — <a href="/en/" style="color:#9aa0a8">free Windows tools from caretsoft</a></p>',
 "ja": '<p style="margin-top:26px;font-size:13px;color:#6f757e">PCの作業もひと休み — <a href="/ja/" style="color:#9aa0a8">caretsoftの無料Windowsソフト</a></p>',
}
LANGSW_CSS = ".langs{margin-top:10px;font-size:13px;color:#8a8f98}.langs a{color:#9aa0a8;text-decoration:none;margin:0 6px}.langs a.on{color:#e9ecef;font-weight:700}"


def langs_html(cur):
    items = [("ko", "한국어", "/calm"), ("en", "EN", "/en/calm"), ("ja", "日本語", "/ja/calm")]
    return '<div class="langs">' + "".join(f'<a href="{u}" hreflang="{k}" lang="{k}"{" class=\"on\"" if k == cur else ""}>{n}</a>' for k, n, u in items) + "</div>"


def alts():
    return (f'<link rel="alternate" hreflang="ko" href="{SITE}/calm">\n<link rel="alternate" hreflang="en" href="{SITE}/en/calm">\n'
            f'<link rel="alternate" hreflang="ja" href="{SITE}/ja/calm">\n<link rel="alternate" hreflang="x-default" href="{SITE}/calm">')


def js_list(xs):
    return "[\n    " + ",\n    ".join('"' + x.replace('"', '\\"') + '"' for x in xs) + "\n  ]"


def build(lang):
    s = open(os.path.join(ROOT, "calm.html"), encoding="utf-8").read()
    i = 1 if lang == "en" else 2
    # 한국어 원문에 붙은 언어 고르기·hreflang 은 빼고 시작
    s = re.sub(r'\n?<link rel="alternate" hreflang="[^"]+" href="[^"]+">', "", s)
    s = re.sub(r'<div class="langs">.*?</div>', "", s)
    for row in sorted(T, key=lambda r: -len(r[0])):
        s = s.replace(row[0], row[i])
    # 반야심경
    s = re.sub(r"var SUTRA = \[.*?\];", "var SUTRA = " + js_list(SUTRA_HANJA) + ";", s, flags=re.S)
    s = re.sub(r"var SUTRA_KO = \[.*?\];", "var SUTRA_KO = " + js_list(SUTRA_MEAN[lang]) + ";", s, flags=re.S)
    # 문서 머리
    s = s.replace('<html lang="ko">', f'<html lang="{lang}">')
    s = s.replace(f'href="{SITE}/calm"', f'href="{SITE}/{lang}/calm"').replace(f'content="{SITE}/calm"', f'content="{SITE}/{lang}/calm"')
    s = s.replace('<link rel="canonical"', alts() + '\n<link rel="canonical"', 1)
    s = s.replace('content="ko_KR"', 'content="' + ("en_US" if lang == "en" else "ja_JP") + '"')
    s = s.replace('<link rel="manifest" href="/calm.webmanifest">', "")  # 앱 설치(PWA)는 한국어판만
    s = s.replace("family=Noto+Sans+KR", "family=Noto+Sans+" + ("JP" if lang == "ja" else "KR"))
    s = s.replace("'Noto Sans KR'", "'Noto Sans JP'" if lang == "ja" else "'Noto Sans KR'")
    # 주소
    s = s.replace('href="/calm"', f'href="/{lang}/calm"').replace('"/calm#"', f'"/{lang}/calm#"')
    s = s.replace('"https://caretsoft.co.kr/calm?from=share"', f'"https://caretsoft.co.kr/{lang}/calm?from=share"')
    s = s.replace('<a class="brand" href="/">', f'<a class="brand" href="/{lang}/">')
    s = s.replace('navigator.serviceWorker.register("/calm-sw.js"', 'false && navigator.serviceWorker.register("/calm-sw.js"')
    s = re.sub(r'<div id="install" class="hide">.*?</div>\n', "", s, flags=re.S)  # 앱 설치 상자 없음 → 스크립트가 알아서 건너뜀
    s = re.sub(r'tip\.innerHTML = "[^"]*";', 'tip.innerHTML = "";', s)
    s = s.replace('content="칼렛멍"', 'content="CaretCalm"')
    s = s.replace('"alternateName": "칼렛멍", ', "").replace('"url": "https://caretsoft.co.kr/calm"', f'"url": "https://caretsoft.co.kr/{lang}/calm"')
    s = s.replace('"inLanguage": "ko"', f'"inLanguage": "{lang}"')
    # 한국어 장면 랜딩(/calm/fire 등) 묶음은 뺀다
    s = re.sub(r'<div class="sub-h">[^<]*</div>\s*<div class="scenes">\s*(<a class="seolink"[^>]*>[^<]*</a>\s*)+</div>\n?', "", s)
    # 끝 화면: 쿠팡 자리·칼렛스토어 배너·한국 전용 링크 → 마이마이미·caretsoft 해당 언어 홈
    s = s.replace('<div class="aff" data-slot="calm"></div>\n', "")
    s = re.sub(r'<a class="house" href="https://www\.caretstore\.co\.kr/[^"]*"[^>]*>.*?</a>', MYMY[lang], s, flags=re.S)
    s = re.sub(r'<p style="margin-top:26px;font-size:13px;color:#6f757e">PC 정리도 쉬엄쉬엄.*?</p>', MORE[lang], s, flags=re.S)
    s = s.replace('<script src="/aff.js" defer></script>', "")
    # 언어 고르기
    s = s.replace("</style>", LANGSW_CSS + "</style>", 1)
    s = s.replace('<h1>CaretCalm</h1>', '<h1>CaretCalm</h1>' + langs_html(lang), 1)
    return s


def visible_korean(s):
    t = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    t = re.sub(r"(?m)^\s*//.*$", "", t)
    t = re.sub(r"\s//\s.*$", "", t, flags=re.M)
    t = t.replace('lang="ko">한국어</a>', "")
    return sorted(set(m.group(0) for m in re.finditer(r"[^<>\"'`\n]{0,20}[가-힣][^<>\"'`\n]{0,20}", t)))


def add_ko_links():
    p = os.path.join(ROOT, "calm.html")
    s = open(p, encoding="utf-8").read()
    s = re.sub(r'\n?<link rel="alternate" hreflang="[^"]+" href="[^"]+">', "", s)
    s = s.replace('<link rel="canonical"', alts() + '\n<link rel="canonical"', 1)
    if '<div class="langs">' not in s:
        s = s.replace('<h1>CaretCalm</h1>', '<h1>CaretCalm</h1>' + langs_html("ko"), 1)
        s = s.replace("</style>", LANGSW_CSS + "</style>", 1)
    open(p, "w", encoding="utf-8").write(s)


def main():
    add_ko_links()
    bad = 0
    for lang in ("en", "ja"):
        out = build(lang)
        left = visible_korean(out)
        if left:
            bad += 1
            print(lang, "한국어가 남았어요:", *left[:30], sep="\n  ")
        open(os.path.join(ROOT, lang, "calm.html"), "w", encoding="utf-8").write(out)
    print("calm en/ja", "ok" if not bad else "확인 필요")
    return bad


if __name__ == "__main__":
    sys.exit(main())
