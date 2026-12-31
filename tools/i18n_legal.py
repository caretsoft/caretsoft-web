# 영어·일본어 이용약관·개인정보처리방침·오픈소스 라이선스 (i18n_build.py가 en/·ja/ 페이지로 만든다)
# 한국어 원문(terms.html·privacy.html·licenses.html)이 바뀌면 여기도 같이 고친다. 효력은 한국어 원문 기준.
# 블록: "문장" · ("ul", [..]) · ("table", [머리글, 행...])

CO = {"en": "Caretbio Inc.", "ja": "株式会社カレットバイオ (Caretbio Inc.)"}

NOTE = {
    "en": "This is an English translation for convenience. If it differs from the <a href=\"{ko}\">Korean original</a>, the Korean original prevails.",
    "ja": "この文書は参考用の日本語訳です。<a href=\"{ko}\">韓国語の原文</a>と異なる場合は、原文が優先されます。",
}

LABEL = {"en": {"eff": "Effective", "asof": "As of", "glance": "At a glance"},
         "ja": {"eff": "施行日", "asof": "基準日", "glance": "ひと目でわかる要点"}}

PRIVACY = {
"en": {"title": "Privacy Policy", "date": "December 16, 2026",
 "intro": "Caretbio Inc. (the \"Company\") operates the caretsoft website (caretsoft.co.kr) and the caretsoft programs (CaretCapture, CaretImage, CaretPDF and others, the \"Programs\"). In accordance with Korea's Personal Information Protection Act, we keep this policy to protect users' personal information and to handle related concerns quickly.",
 "glance": ["There is no sign-up. We only receive what you write (such as your email) when you send an inquiry.",
            "If you leave a blog comment, you enter a nickname, the comment and a password. The password and IP address are stored only as irreversibly converted values.",
            "The Programs never send the contents of your files (captures, photos, documents) anywhere. All processing happens on your PC.",
            "Once a day, the Programs send <b>anonymous usage statistics</b>. You can turn this off in Settings at any time."],
 "sec": [
  ("1. Information we process and why", [
   ("table", [["Category", "Items", "Purpose"],
    ["Program usage statistics (can be turned off in Settings)", "A random install number created on first launch (not linked to a person), program name and version, Windows version, language setting, features used (e.g. PDF save), country of access", "Counting users and versions, fixing errors, update notices"],
    ["Downloads and banner clicks", "Date and time slot, the program downloaded or the banner/product clicked, country, referrer (previous page or site, campaign tag), device type, OS, browser type, an anonymous visitor value that changes daily", "Service usage statistics"],
    ["Website visit statistics", "Page address, previous site, campaign tag (utm), date and time slot, country, device type, OS, browser type, an anonymous visitor value that changes daily", "Visitor counts and traffic sources, site improvement"],
    ["Inquiries and development requests (inquiry form, email)", "Email (required), name, company, phone (optional), message, desired format, budget and timing for development requests (optional), country", "Replying to inquiries, development consultations, launch notifications"],
    ["Blog comments (when you comment)", "Nickname, comment (shown on the post), password (stored only as an irreversible value), an irreversible value of the IP address", "Showing comments, confirming deletion by the author or admin, preventing abuse such as repeated posting or password guessing"],
    ["Access logs", "IP address and browser information when you visit the website (processed automatically by the hosting provider for security)", "Preventing misuse, keeping the service stable"]]),
   "Country is determined from the IP address, but the Company does not store IP addresses in usage statistics or in visit, download or banner-click records. The anonymous visitor value is an irreversible conversion of the date, IP address and browser information; it changes every day and cannot be linked to visits on other days or to a specific person. Blog comment passwords and IP addresses are likewise stored only as irreversible values. The website does not use cookies. Values typed into the web tools are kept only in your browser for convenience and are not sent to the Company. Photos, PDFs and other content opened in the web tools are processed only on your device and are neither sent to nor stored on the Company's servers."]),
  ("2. Retention and deletion", [("ul", [
   "Usage statistics and visit, download and banner-click records: deleted 2 years after collection",
   "Inquiry emails: deleted 1 year after we finish replying (launch-notification requests are deleted after the notice is sent)",
   "Failed admin login records (for security): deleted automatically after 24 hours",
   "Blog comments: hidden immediately when deleted; failed comment-password records (for security) are deleted after 24 hours",
   "IP records used to prevent inquiry abuse: deleted automatically after 1 hour"]),
   "When the retention period ends or the purpose is fulfilled, information is destroyed without delay in a way that cannot be recovered."]),
  ("3. Provision to third parties", ["The Company does not provide your information to third parties, except where required by law."]),
  ("4. Outsourcing and transfer abroad", ["We use the services below to run the service, and access information may be processed on servers outside Korea.",
   ("table", [["Company (country)", "Task", "Information transferred", "Retention"],
    ["Cloudflare, Inc. (USA)", "Website operation, statistics storage, security", "The statistics and records in section 1, access IP and browser information", "The period in section 2, or until the contract ends"],
    ["GitHub, Inc. (USA)", "Distributing installer files", "Access IP and browser information when downloading an installer", "According to the provider's policy"]]),
   "Information is transferred over the network when you use the service. If you do not want it transferred abroad, turn off usage statistics in the program's Settings and stop using the website. Some features, such as update notices, may then be unavailable."]),
  ("5. Your rights", ["You may ask at any time to view, correct, delete or stop the processing of your personal information. Send your request to cs@caretbio.com and we will handle it without delay. Because an install number alone cannot identify you, we recommend turning off usage statistics directly in the program's Settings."]),
  ("6. Security measures", [("ul", ["Statistics contain no information that identifies individuals.",
   "The admin screen is protected by a password and signed sessions, and access is blocked after repeated failed logins.",
   "All transmissions are encrypted (HTTPS)."])]),
  ("7. Privacy officer", [("table", [["", ""], ["Officer", "Youngsam Kwon (CEO)"], ["Contact", "cs@caretbio.com"]]),
   "You may also report or consult about privacy violations with Korean authorities: Personal Information Infringement Report Center (privacy.kisa.or.kr / 118), Personal Information Dispute Mediation Committee (www.kopico.go.kr / 1833-6972), Supreme Prosecutors' Office (www.spo.go.kr / 1301), Korean National Police Agency (ecrm.police.go.kr / 182)."]),
  ("8. Changes to this policy", ["If this policy changes, we will post a notice on this page at least 7 days before it takes effect."])]},
"ja": {"title": "プライバシーポリシー", "date": "2026年12月16日",
 "intro": "株式会社カレットバイオ（以下「当社」）は、caretsoft ウェブサイト（caretsoft.co.kr）と caretsoft プログラム（CaretCapture、CaretImage、CaretPDF など、以下「プログラム」）を運営しており、韓国の「個人情報保護法」に基づき、利用者の個人情報を保護し関連する苦情を迅速に処理するため、次のとおりプライバシーポリシーを定めます。",
 "glance": ["会員登録はありません。メールアドレスなどは、お問い合わせの際に利用者が入力したものだけを受け取ります。",
            "ブログにコメントする場合、ニックネーム・コメント・パスワードを入力します。パスワードと IP アドレスは元に戻せない値に変換して保存します。",
            "プログラムはキャプチャ画像・写真・文書などファイルの内容を外部へ送りません。処理はすべて利用者の PC 内で行われます。",
            "プログラムは 1 日 1 回、<b>個人を特定できない利用統計</b>を送信します。設定でいつでもオフにできます。"],
 "sec": [
  ("1. 処理する情報と目的", [
   ("table", [["区分", "項目", "目的"],
    ["プログラム利用統計（設定でオフにできます）", "初回起動時に作るランダムなインストール番号（個人とは結び付きません）、プログラム名・バージョン、Windows のバージョン、言語設定、使った機能の種類（例：PDF 保存）、接続国", "利用者数・バージョン分布の把握、不具合の改善、アップデートのお知らせ"],
    ["ダウンロード・バナーのクリック", "日付・時間帯、ダウンロードしたプログラムまたはクリックしたバナー・商品、接続国、流入元（前のページ・サイト、キャンペーン表示）、端末の種類・OS・ブラウザの種類、毎日変わる匿名の訪問者値", "サービス利用状況の統計"],
    ["ウェブサイト訪問統計", "閲覧ページの URL、前のサイト、キャンペーン表示（utm）、日付・時間帯、接続国、端末の種類・OS・ブラウザの種類、毎日変わる匿名の訪問者値", "訪問者数・流入元の把握、サイトの改善"],
    ["お問い合わせ・開発依頼（お問い合わせ画面・メール）", "メールアドレス（必須）、氏名・会社名・連絡先（任意）、お問い合わせ内容、開発依頼時の希望形態・予算・時期（任意）、接続国", "お問い合わせへの回答、開発相談、リリース通知の申し込み処理"],
    ["ブログのコメント（コメントするとき）", "ニックネーム、コメント（記事ページに公開）、パスワード（元に戻せない値のみ保存）、IP アドレスを元に戻せない値に変換したもの", "コメントの表示、投稿者・管理者による削除の確認、連続投稿やパスワードの繰り返し入力などの不正防止"],
    ["アクセス記録", "ウェブサイト接続時の IP アドレス・ブラウザ情報（ホスティング事業者がセキュリティのため自動処理）", "不正利用の防止、サービスの安定性確保"]]),
   "接続国は IP アドレスから判定しますが、当社は利用統計・訪問・ダウンロード・バナークリックの記録に IP アドレスを保存しません。匿名の訪問者値は日付・IP アドレス・ブラウザ情報を元に戻せない値に変換したもので、毎日変わるため、別の日の訪問や特定の個人とは結び付きません。ブログのコメントのパスワードと IP アドレスも、元に戻せない値のみを保存します。ウェブサイトは Cookie を使いません。ウェブツールに入力した値は、便利に使えるよう利用者のブラウザ内にのみ保存され、当社へは送信されません。ウェブツールで開いた写真・PDF などの内容は利用者の端末内でのみ処理され、当社のサーバーへ送信・保存されません。"]),
  ("2. 保有期間と廃棄", [("ul", [
   "利用統計、訪問・ダウンロード・バナークリックの記録：収集日から 2 年後に廃棄",
   "お問い合わせメール：回答を終えた日から 1 年後に廃棄（リリース通知の申し込みは通知の送信後に廃棄）",
   "管理者ログイン失敗の記録（セキュリティ用）：24 時間後に自動廃棄",
   "ブログのコメント：削除するとすぐに表示されなくなり、コメントのパスワード失敗記録（セキュリティ用）は 24 時間後に廃棄",
   "お問い合わせの不正防止のための IP アドレス記録：1 時間後に自動廃棄"]),
   "保有期間が終わるか処理目的を達成したときは、復元できない方法で遅滞なく廃棄します。"]),
  ("3. 第三者への提供", ["当社は利用者の情報を第三者に提供しません。ただし、法令に基づき求められる場合を除きます。"]),
  ("4. 処理の委託と国外移転", ["サービス運営のため下記事業者のサービスを利用しており、その過程で接続情報が国外のサーバーで処理されることがあります。",
   ("table", [["事業者（国）", "委託業務", "移転される情報", "保有期間"],
    ["Cloudflare, Inc.（米国）", "ウェブサイト運営、統計の保存、セキュリティ", "第 1 項の統計・記録、接続 IP・ブラウザ情報", "第 2 項の期間または委託契約の終了まで"],
    ["GitHub, Inc.（米国）", "インストーラーの配布", "インストーラーをダウンロードする際の接続 IP・ブラウザ情報", "当該事業者のポリシーによる"]]),
   "情報はサービス利用時にネットワークを通じて送信されます。国外移転を望まない場合は、プログラムの設定で利用統計をオフにし、ウェブサイトの利用を中止してください。その場合、アップデートのお知らせなど一部の機能が使えないことがあります。"]),
  ("5. 利用者の権利", ["利用者はいつでも個人情報の閲覧・訂正・削除・処理停止を求めることができます。cs@caretbio.com までご連絡いただければ遅滞なく対応します。利用統計はインストール番号だけでは利用者を特定できないため、プログラムの設定で直接オフにする方法をおすすめします。"]),
  ("6. 安全確保のための措置", [("ul", ["統計には個人を識別できる情報を含めません。",
   "管理画面はパスワードと署名付きの接続情報で保護し、ログイン失敗が続くと接続を遮断します。",
   "すべての通信を暗号化（HTTPS）しています。"])]),
  ("7. 個人情報保護責任者", [("table", [["", ""], ["責任者", "権 永三（クォン・ヨンサム、代表取締役）"], ["連絡先", "cs@caretbio.com"]]),
   "個人情報の侵害に関する申告や相談は、韓国の次の機関にも問い合わせできます：個人情報侵害申告センター（privacy.kisa.or.kr／118）、個人情報紛争調停委員会（www.kopico.go.kr／1833-6972）、大検察庁（www.spo.go.kr／1301）、警察庁（ecrm.police.go.kr／182）。"]),
  ("8. ポリシーの変更", ["このポリシーを変更する場合は、施行の 7 日前からこのページでお知らせします。"])]},
}

TERMS = {
"en": {"title": "Terms of Use", "date": "December 16, 2026",
 "glance": ["caretsoft programs are <b>free</b> for individuals, businesses and public institutions, with no time or usage limits.",
            "The programs show <b>banners</b> for the Company's own services.",
            "The programs are provided as is. Always keep the originals of important files."],
 "sec": [
  ("Article 1 (Purpose)", ["These terms set out the conditions for using the caretsoft website (caretsoft.co.kr), the caretsoft programs (CaretCapture, CaretImage, CaretPDF and others, the \"Programs\") and the web tools (together with the Programs, the \"Service\") provided by Caretbio Inc. (the \"Company\")."]),
  ("Article 2 (Free use)", [("ul", ["You may use the Service free of charge for personal, business or commercial purposes.",
   "The Programs are released under the MIT License, and the source code is available on <a href=\"https://github.com/caretsoft/caretsoft-web\">GitHub</a>. Open-source software included in the Programs follows its own license (<a href=\"{lic}\">open-source licenses</a>).",
   "When telling others about the Programs, please share the official site (caretsoft.co.kr). Files downloaded from anywhere else may have been tampered with."])]),
  ("Article 3 (Advertising)", ["The Programs and the website may show advertising for products and services of the Company and its affiliates. Clicking an ad takes you to that website, whose own terms apply."]),
  ("Article 4 (Updates and changes)", [("ul", ["The Company updates the Programs to improve features and fix errors, and lets you know inside the Programs when a new version is available.",
   "Where necessary, for example for security, the Company may require an update from an older version.",
   "The Company may change or discontinue all or part of the Service for operational reasons, and will announce this on the website in advance."])]),
  ("Article 5 (User obligations)", ["You must not use the Service for unlawful purposes (such as infringing others' copyrights or personal information, or forging documents). You are responsible for how you use what you create with the Programs (captures, converted photos, PDFs, documents with stamps or signatures, etc.)."]),
  ("Article 6 (Warranty and limitation of liability)", [("ul", ["The Service is provided free of charge and \"as is\". The Company does not warrant fitness for a particular purpose or that it is error-free.",
   "The Programs are designed not to overwrite original files, but please keep your own originals of important files.",
   "Unless there is intent or gross negligence, the Company is not liable for damage arising from use of the free Service, except for liability that cannot be limited under applicable law."])]),
  ("Article 7 (Personal information)", ["The Company protects your information in accordance with its <a href=\"{priv}\">Privacy Policy</a>."]),
  ("Article 8 (Changes to these terms)", ["The Company may change these terms when necessary and will announce the changed terms on the website at least 7 days before they take effect."]),
  ("Article 9 (Governing law and disputes)", ["These terms are governed by the laws of the Republic of Korea, and disputes are resolved by the competent court under Korea's Civil Procedure Act. Please send inquiries and objections to cs@caretbio.com."])]},
"ja": {"title": "利用規約", "date": "2026年12月16日",
 "glance": ["caretsoft のプログラムは個人・企業・公共機関のいずれも<b>無料</b>です。期間や回数の制限はありません。",
            "プログラム内に当社サービスの<b>広告バナー</b>が表示されます。",
            "プログラムは現状のまま提供されます。大切なファイルは必ず元のファイルを保管してください。"],
 "sec": [
  ("第1条（目的）", ["この規約は、株式会社カレットバイオ（以下「当社」）が提供する caretsoft ウェブサイト（caretsoft.co.kr）、caretsoft プログラム（CaretCapture、CaretImage、CaretPDF など、以下「プログラム」）およびウェブツール（プログラムと合わせて以下「サービス」）の利用条件を定めます。"]),
  ("第2条（無料での利用）", [("ul", ["利用者は、個人・業務・営利の目的を問わず、サービスを無料で利用できます。",
   "プログラムは MIT ライセンスで公開されており、ソースコードは <a href=\"https://github.com/caretsoft/caretsoft-web\">GitHub</a> で閲覧できます。プログラムに含まれるオープンソースソフトウェアは、それぞれのライセンスに従います（<a href=\"{lic}\">オープンソースライセンス</a>）。",
   "プログラムを紹介するときは、公式サイト（caretsoft.co.kr）のアドレスをご案内ください。公式サイト以外から入手したファイルは改ざんされているおそれがあります。"])]),
  ("第3条（広告）", ["プログラムとウェブサイトには、当社および関係会社の商品・サービスの広告が表示されることがあります。広告をクリックすると該当のウェブサイトへ移動し、そのサイトの利用はそのサイトの規約に従います。"]),
  ("第4条（アップデートとサービスの変更）", [("ul", ["当社は機能改善と不具合修正のためプログラムをアップデートし、新しいバージョンが出るとプログラム内でお知らせします。",
   "セキュリティ上の問題など必要な場合は、旧バージョンからのアップデートを求めることがあります。",
   "当社は運営上の必要に応じてサービスの全部または一部を変更・中止することがあり、その場合はウェブサイトで事前にお知らせします。"])]),
  ("第5条（利用者の義務）", ["利用者は、サービスを法令に反する目的（他人の著作権・個人情報の侵害、文書の偽造など）で使用してはなりません。プログラムで作成した成果物（キャプチャ、変換した写真、PDF、印影・署名を入れた文書など）の使用責任は利用者にあります。"]),
  ("第6条（保証と責任の制限）", [("ul", ["サービスは無料で「現状のまま」提供され、当社は特定目的への適合性や不具合がないことを保証しません。",
   "プログラムは元のファイルを上書きしないよう設計されていますが、大切なファイルは利用者ご自身で元のファイルを保管してください。",
   "当社は、故意または重大な過失がない限り、無料のサービス利用により生じた損害について責任を負いません。ただし、関係法令上制限できない責任は除きます。"])]),
  ("第7条（個人情報）", ["当社は<a href=\"{priv}\">プライバシーポリシー</a>に従って利用者の情報を保護します。"]),
  ("第8条（規約の変更）", ["当社は必要に応じてこの規約を変更でき、変更後の規約は施行の 7 日前からウェブサイトでお知らせします。"]),
  ("第9条（準拠法と紛争の解決）", ["この規約は大韓民国の法律に準拠し、紛争が生じた場合は韓国の「民事訴訟法」に基づく管轄裁判所で解決します。お問い合わせや異議申し立ては cs@caretbio.com までお送りください。"])]},
}

_LIC_ROWS = [
 ("Python · Tcl/Tk", "*", "PSF License · Tcl/Tk License (BSD-style)"),
 ("Pillow", "*", "MIT-CMU (HPND)"),
 ("PyInstaller (bootloader)", "*", "GPL-2.0 + bootloader exception"),
 ("Inno Setup (installer)", "*", "Inno Setup License"),
 ("pystray", "CaretCapture", "LGPL-3.0"),
 ("pillow-heif · libheif · libde265", "CaretImage, CaretPDF, CaretView, CaretDup", "BSD-3-Clause · LGPL-3.0"),
 ("pypdf", "CaretPDF", "BSD-3-Clause"),
 ("pypdfium2 · PDFium", "CaretPDF", "Apache-2.0 / BSD-3-Clause"),
 ("img2pdf", "CaretPDF", "LGPL-3.0"),
 ("rawpy · LibRaw · NumPy", "CaretView", "MIT · LGPL-2.1 / CDDL-1.0 (LibRaw) · BSD-3-Clause"),
 ("pillow-jxl-plugin · libjxl", "CaretView", "MIT / BSD-3-Clause"),
 ("resvg-py · resvg", "CaretView", "MIT · Apache-2.0 / MIT"),
 ("7-Zip (7z.exe · 7z.dll)", "CaretZip", "GNU LGPL-2.1 + unRAR restriction · BSD-3-Clause (parts)"),
 ("FFmpeg (ffmpeg.exe, LGPL build · source: git.ffmpeg.org)", "CaretRecord", "GNU LGPL-2.1 or later (called as a separate executable)"),
 ("SoundCard · CFFI · NumPy", "CaretRecord", "BSD-3-Clause · MIT · BSD-3-Clause"),
 ("ONNX Runtime", "CaretImage (bg)", "MIT"),
 ("IS-Net (DIS) model · rembg ONNX conversion (q8)", "CaretImage (bg)", "Apache-2.0 · MIT"),
 ("psutil", "CaretCare", "BSD-3-Clause"),
 ("openpyxl · et_xmlfile", "CaretSheet", "MIT"),
 ("xlrd", "CaretSheet", "BSD-3-Clause"),
 ("Tesseract.js · Tesseract OCR · tessdata (kor·eng)", "CaretMask (web)", "Apache-2.0"),
 ("PDF.js", "CaretMask · CaretPDF web", "Apache-2.0"),
 ("pdf-lib", "CaretPDF web", "MIT"),
 ("SheetJS Community Edition (xlsx 0.18.5)", "CaretSheet web", "Apache-2.0"),
 ("fflate", "CaretImage web · CaretPDF web · CaretSheet web (ZIP)", "MIT"),
 ("heic-to · libheif · libde265", "CaretImage web (HEIC, loaded only when needed)", "GNU LGPL-3.0 (separate file /vendor/heic/heic-to.js, unmodified)"),
 ("jsPDF", "CaretMask · CaretQR (web)", "MIT"),
 ("qrcode-generator", "CaretQR (web)", "MIT"),
 ("JsBarcode", "CaretQR (web)", "MIT"),
 ("Noto Sans KR / JP (web fonts)", "web", "SIL Open Font License 1.1"),
]

LICENSES = {
"en": {"title": "Open-source licenses", "date": "December 21, 2026", "all": "All programs", "bg": "background removal", "web": "Website",
 "intro": "caretsoft programs use the open-source software below. Thank you to everyone who made it. The programs' own source code is published under the MIT License on <a href=\"https://github.com/caretsoft/caretsoft-web\">GitHub</a>.",
 "head": ["Software", "Used by", "License"],
 "sec": [("LGPL components", ["LGPL components (pystray, libheif, libde265, img2pdf, 7-Zip, LibRaw) are installed as separate files in the install folder (%LOCALAPPDATA%\\caretsoft\\&lt;program&gt;\\_internal), so you can replace them with other versions yourself. Source code for each component is available from its project, and on request (cs@caretbio.com) we will send the source code of the version we used."]),
         ("About 7-Zip", ["CaretZip installs 7-Zip by Igor Pavlov (Copyright © 1999-2026 Igor Pavlov) as its compression engine. Most of 7-Zip is licensed under the GNU LGPL, and its RAR extraction code may not be used to create RAR archives under the unRAR restriction (CaretZip only extracts RAR). The full license is in _internal\\7z\\License.txt in the install folder and at <a href=\"https://www.7-zip.org/license.txt\">7-zip.org/license.txt</a>."])]},
"ja": {"title": "オープンソースライセンス", "date": "2026年12月21日", "all": "すべてのプログラム", "bg": "背景の削除", "web": "ウェブサイト",
 "intro": "caretsoft のプログラムは下記のオープンソースソフトウェアを使用しています。開発者の皆さまに感謝します。プログラム自体のソースコードは MIT ライセンスで <a href=\"https://github.com/caretsoft/caretsoft-web\">GitHub</a> に公開しています。",
 "head": ["ソフトウェア", "使用するプログラム", "ライセンス"],
 "sec": [("LGPL コンポーネントについて", ["LGPL ライセンスのコンポーネント（pystray、libheif、libde265、img2pdf、7-Zip、LibRaw）はインストールフォルダー（%LOCALAPPDATA%\\caretsoft\\&lt;プログラム名&gt;\\_internal）内に別ファイルとして入っているため、利用者が自分で別のバージョンに置き換えられます。各コンポーネントのソースコードは各プロジェクトから入手でき、ご依頼（cs@caretbio.com）があれば当社が使用したバージョンのソースコードをお送りします。"]),
         ("7-Zip について", ["CaretZip は Igor Pavlov 氏が開発した 7-Zip（Copyright © 1999-2026 Igor Pavlov）を圧縮エンジンとして一緒にインストールします。7-Zip の大部分は GNU LGPL ライセンスで、RAR 展開コードは「unRAR 制限」により RAR 圧縮の作成には使用できません（CaretZip は RAR の展開のみ行います）。ライセンス全文はインストールフォルダーの _internal\\7z\\License.txt と <a href=\"https://www.7-zip.org/license.txt\">7-zip.org/license.txt</a> で確認できます。"])]},
}


def lic_rows(lang):
    L = LICENSES[lang]
    out = [L["head"]]
    for sw, used, lic in _LIC_ROWS:
        used = L["web"] if used == "web" else used.replace("*", L["all"]).replace("(bg)", "(" + L["bg"] + ")").replace("(web)", "(" + {"en": "web", "ja": "ウェブ"}[lang] + ")")
        out.append([sw, used, lic])
    return out
