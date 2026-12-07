# 広告と公開の準備

ブラウザ版は **Google AdSense**、ストアのアプリ（Android・iPhone）は **Google AdMob** で広告を出します。
広告を出すと商用利用になるので、**市の許可がそろった自治体だけ**に出します（管理アプリの「商用利用」が「入れられる」の自治体）。

いまは準備だけで、どの自治体にも広告は出ていません。

## しくみ

| 場所 | 中身 |
| --- | --- |
| `data/ads.js` | 広告の設定。`on`（全体のスイッチ）、`munis`（広告を出してよい自治体のコード）、AdSense と AdMob の ID |
| `index.html` の「広告」 | 表示中の自治体が `munis` に入っていれば広告を出す。ブラウザ版はページの下（フッターの上）に1つだけ。ストアのアプリは画面の下にバナー。**全画面の広告は使わない** |
| `privacy.html` | プライバシーポリシー（ストアに出すときに必要。アプリの下にリンクがある） |
| `../gomiapp-store/` | AdMob の部品（`@capacitor-community/admob`）と、Android の AdMob のアプリ ID（`android/app/src/main/res/values/strings.xml` の `admob_app_id`） |

`data/ads.js` の例（周南市と下松市に広告を出す）：

```js
window.GOMI_ADS = {
  "on": true,
  "munis": ["35215", "35207"],
  "adsense": {"client": "ca-pub-1234567890123456", "slot": "1234567890"},
  "admob": {"android": "ca-app-pub-1234567890123456/1234567890", "ios": ""}
};
```

ストアのアプリも、公開ページの `data/ads.js` を読むので、**出す自治体を変えるのは公開ページを直すだけ**（ストアの審査はいらない）。

## ためしに見る

- **ブラウザ版**：アプリの URL の最後に `?ads=test` を付けて開く（例：`https://you2rapid.github.io/gomi-navi/gomiappV3.1/?ads=test`）。
  広告が出る場所に「ここに広告が出ます（ためしの表示）」の枠が出ます。**そのスマホ・パソコンだけ**で、ほかの人には出ません。
  消すときは `?ads=off` を付けて開く。（本物の広告は、AdSense に登録して審査に通るまで出せません）
- **ストアのアプリ（Android）**：`gomiapp-store` で `npm run android:adtest`。
  Google のテスト広告（「Test Ad」と書かれたバナー）が、どの自治体でも画面の下に出ます。テスト広告は押してもお金は動かないので安心です。
  ストアに出すときは、かならず `npm run android`（または `npm run sync`）で作り直す。

## 本物の広告を出すまで（ユーザーがすること）

### 1. 独自ドメインと公開先（サーバー）

AdSense は `you2rapid.github.io/gomi-navi/` のような場所では申し込めないので、**自分のドメイン**（例：`gomi-calendar.jp`）が要ります。

公開先の候補：

| | Cloudflare Pages | Firebase Hosting | GitHub Pages（今） |
| --- | --- | --- | --- |
| 料金 | 無料（通信量の上限なし） | 無料の枠は **1日 360MB・保存 10GB** まで。こえると止まるか、クレジットカードを登録した従量課金（Blaze）に | 無料（月 100GB 目安） |
| 独自ドメイン | できる（ドメインも Cloudflare で買える） | できる | できる |
| 更新のしかた | GitHub に Push すると自動で公開（今と同じ） | `firebase deploy` のコマンド（自動にするには GitHub Actions の設定が要る） | Push で自動 |
| サーバーでの処理 | Workers（無料の枠あり） | Cloud Functions（Blaze が要る） | できない |
| ほかの Google のサービス | 別 | AdMob・Google アナリティクスと同じ Google のアカウントでまとめやすい | 別 |

このアプリは1回開くとデータ（品目・地図など）を数MB読むので、利用者が増えると Firebase の無料の枠（1日 360MB）はすぐこえます。
**Push で自動で公開でき、通信量が無料の Cloudflare Pages がおすすめ**です。Firebase にするなら、Blaze（従量課金）にする前提で考えます。

### 2. AdSense（ブラウザ版）

1. 独自ドメインでアプリを公開する
2. https://adsense.google.com/ で申し込む（Google のアカウント・住所・銀行口座はご自分で入れる）
3. AdSense の画面に出る「サイト運営者 ID」（`ca-pub-…`）を `data/ads.js` の `adsense.client` に、広告ユニットの ID を `adsense.slot` に入れる
4. サイトのいちばん上（ドメインの直下）に `ads.txt` を置く。中身は AdSense の画面に出る1行（`google.com, pub-…, DIRECT, f08c47fec0942fa0`）
5. 審査に通ったら、許可がそろった自治体のコードを `munis` に入れて、`on` を `true` にする

### 3. AdMob（ストアのアプリ）

1. https://admob.google.com/ で登録し、アプリ（Android・iPhone）を足す
2. AdMob の「アプリ ID」（`ca-app-pub-…~…`）を `gomiapp-store/android/app/src/main/res/values/strings.xml` の `admob_app_id` に入れる（今は Google のテスト用の ID）
3. 「バナー」の広告ユニットを作り、その ID（`ca-app-pub-…/…`）を `data/ads.js` の `admob.android`（iPhone は `admob.ios`）に入れる
4. ドメインができたら、そのドメインの直下に `app-ads.txt` を置き、Google Play のストアの掲載情報の「ウェブサイト」にそのドメインを書く
5. 自分のスマホで本物の広告を何度も押すと、AdMob のアカウントが止められることがある。ためすときはテスト広告（`npm run android:adtest`）で
6. Google Play Console の「アプリのコンテンツ」で、「広告」は「含まれている」、「広告 ID」は「使用する（広告のため）」と答える。データ セーフティにも、広告のために Google が端末の ID を集めることを書く

### 4. 同意（クッキー・広告 ID）

- 日本の利用者だけなら、同意の画面はいりません。ヨーロッパ（EEA・イギリス・スイス）の人が使うときは同意の画面が要るので、AdSense・AdMob の画面の「プライバシーとメッセージ」で Google の同意の画面をオンにします。
- iPhone で興味に合わせた広告（トラッキング）を使うときは、App Tracking Transparency（ATT）の許可を聞く画面が要ります（iPhone 版を作るときに決める）。
- `privacy.html` に広告のことを書いてあります。アクセス解析を入れたら書き足します。
