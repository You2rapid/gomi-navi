# 公開先（サーバー）と計測の準備

決めた分け方：

| | 使うもの | すること |
| --- | --- | --- |
| ブラウザ版（ウェブ） | **Cloudflare Pages**（独自ドメイン） | アプリを公開する。AdSense の広告もここ。収集日・品目・地図のデータもここから配る |
| ストアのアプリ | **Firebase**（置き場所には使わない） | 使われ方の計測（Google Analytics for Firebase。AdMob とつなぐ）と、アプリが落ちたときの報告（Crashlytics） |

Firebase Hosting を使わないのは、無料で配れるのが1日 360MB までだからです（このアプリは1回開くと数MBのデータを読みます）。
Cloudflare Pages は通信量が無料で、GitHub にプッシュすると自動で公開されます。

アカウント作り・ドメインの購入・お金や住所の入力は、ご自分でします。下の「ご自分ですること」の順に進めてください。

---

## 1. Cloudflare Pages で公開する

### ご自分ですること

1. https://dash.cloudflare.com/sign-up で Cloudflare のアカウントを作る（無料）
2. 左のメニューの「Workers & Pages」→「作成」→「Pages」→「Git に接続」（「Import an existing Git repository」）
   - 「Workers」をすすめられることがありますが、**Pages** をえらびます
3. GitHub とつなぎ、リポジトリ `gomi-navi` だけをえらぶ（「すべてのリポジトリ」ではなく「選んだリポジトリだけ」に）
4. 設定はこのとおりに入れる：

   | 項目 | 入れるもの |
   | --- | --- |
   | プロジェクト名 | すきな名前（例：`gomi-calendar`。`gomi-calendar.pages.dev` のアドレスになる） |
   | 本番のブランチ（Production branch） | `main` |
   | フレームワーク（Framework preset） | `None` |
   | ビルドのコマンド（Build command） | 空のまま |
   | 出力のフォルダ（Build output directory） | `gomiappV3.1` |

5. 「保存してデプロイ」。1〜2分で `https://（プロジェクト名）.pages.dev/` にアプリが出ます
6. これからは、**GitHub Desktop でプッシュすると自動で公開**されます（今の GitHub Pages と同じ）

`gomiappV3.1` のフォルダの中身が、そのままドメインのいちばん上（`https://ドメイン/`）になります。
ファイルの数（今 約530、上限 2万）と大きさ（いちばん大きいもので 約20MB 未満、上限 25MB）は、Cloudflare Pages の上限に入っています。

### 独自ドメインをつなぐ

1. ドメインを買う。Cloudflare で買う（「ドメインの登録」）と、つなぐのがいちばん簡単です
   - `.jp` は Cloudflare では買えないので、`.jp` にするならほかの会社（お名前.com・ムームードメインなど）で買い、ネームサーバーを Cloudflare にします
2. Pages のプロジェクト →「カスタム ドメイン」→「カスタム ドメインを設定」で、買ったドメインを入れる
3. 数分〜1日で `https://ドメイン/` でアプリが開くようになります（https の証明書も自動）

### ドメインができたら、こちらで直すこと（ドメイン名を教えてください）

- `index.html` の `REMOTE`（ストアのアプリがデータを読む場所）を `https://ドメイン/` にする
  - 今のアプリは GitHub Pages から読んでいるので、**GitHub Pages も消さずに残します**（古いアプリと、ホーム画面に入れた人のため）
- `gomiappV3.1/ads.txt`（AdSense）と `gomiappV3.1/app-ads.txt`（AdMob）を置く（ドメインのいちばん上に出る）
- `privacy.html` のアドレス（`https://ドメイン/privacy.html`）を、Google Play のプライバシーポリシーの欄に入れる
- `manifest.webmanifest` の名前などを、公開用に見直す

### ウェブ版の計測（入れるときに決める）

Cloudflare Pages のプロジェクトの「Metrics」→「Web Analytics」をオンにすると、クッキーを使わずに、見られた回数を数えられます（無料、コードを書き足す必要はありません）。
オンにしたら、`privacy.html` の「5. アクセスの数を数えること」を書き足します。

---

## 2. Firebase（ストアのアプリの計測とクラッシュ報告）

アプリには、Firebase の部品（`@capacitor-firebase/analytics`・`@capacitor-firebase/crashlytics`）を入れてあります。
**`google-services.json` を置くまでは、Firebase は動きません**（今のままでもアプリは作れて、ふつうに動きます）。

### ご自分ですること

1. https://console.firebase.google.com/ で「プロジェクトを作成」
   - AdMob と**同じ Google のアカウント**で作ると、あとでつなぎやすいです
   - 「Google アナリティクス」は**オン**にする（地域は日本）
   - 料金のプランは無料の **Spark** のまま（クレジットカードはいりません）
2. プロジェクトに Android のアプリを足す
   - パッケージ名：`io.github.you2rapid.gomicalendar`（`gomiapp-store/capacitor.config.json` の `appId` と同じ）
   - アプリの名前：ごみ出しカレンダー
3. ダウンロードした `google-services.json` を `gomiapp-store/android/app/` に置く
   - **このファイルは GitHub に上げません**（`.gitignore` に入れてあるので、GitHub Desktop にも出てきません）
   - パソコンを変えるときは、Firebase の画面からもう一度ダウンロードします
4. Firebase の画面の左のメニュー「Crashlytics」をひらき、「有効にする」
5. AdMob とつなぐ：AdMob の画面 →「アプリ」→ このアプリ →「アプリの設定」→「Firebase にリンク」
6. `gomiapp-store` で `npm run android` → Android Studio で ▶ を押してアプリを動かす
   - 数分〜1日で、Firebase の画面に「アクティブ ユーザー」が出ます
   - Crashlytics の画面は、アプリを1回動かしてから、もう一度開き直すと出ます

### 集めること・集めないこと

- 自動で集めるのは、アプリを開いた回数、使った時間、スマホの機種・OS・国や地域（だいたい）、アプリが落ちたときの記録です
- 名前・メールアドレス・正確な位置・えらんだ地区は送りません
- Google Play Console の「データ セーフティ」で答えること：
  - 「アプリのアクティビティ」（アプリの操作）・「アプリの情報とパフォーマンス」（クラッシュ ログ・診断）・「デバイスまたはその他の ID」（広告と計測のため）を集める
  - 集めたデータは「分析」と「広告」に使う。送るときは暗号化される
  - くわしい答え方は、Firebase と AdMob の「Google Play のデータ セーフティ」の説明のページを見て、そのときに決めます

### iPhone 版を作るとき

Firebase に iOS のアプリを足し、`GoogleService-Info.plist` を Xcode の `App` に入れます（これも GitHub に上げません）。
Crashlytics の dSYM の設定もそのときにします。
