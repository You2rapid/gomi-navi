// 神奈川県 寒川町（14321）の設定：分別区分（色・出し方）、カレンダーの表示、出し方のルール、問い合わせ先
// 手で直してよいファイル（JSON の書き方を守る）。項目の説明は tools/README.md
// 出し方の文は、寒川町の冊子「家庭から出たごみと資源物の正しい分け方・出し方」を、アプリ用に自分のことばで短くまとめたもの。
// 色：収集日のある区分は、ごみ分別収集日程表のカレンダーの区分のマスの色。大型ごみ #8cc642 と町で収集・処理できないもの #939598 は、
//     冊子の「大型ごみ・特別大型ごみ」「町で収集・処理できないもの」のページの見出しの帯の色。
gomiData("14321", "city", /*CITY-START*/{
 "cut": [
  8,
  0
 ],
 "order": [
  "もえる",
  "プラ",
  "不燃",
  "ペット",
  "古紙",
  "かん",
  "びん",
  "金属",
  "剪定",
  "粗大",
  "×"
 ],
 "calOrder": [
  "もえる",
  "プラ",
  "不燃",
  "ペット",
  "古紙",
  "かん",
  "びん",
  "金属",
  "剪定"
 ],
 "short": {
  "もえる": "可燃",
  "プラ": "プラ",
  "不燃": "不燃",
  "ペット": "ペット",
  "古紙": "古紙",
  "かん": "かん・段ボール",
  "びん": "びん・衣類",
  "金属": "金属類など",
  "剪定": "剪定枝など"
 },
 "long": {
  "もえる": "可燃ごみ",
  "プラ": "プラスチック製容器包装",
  "不燃": "不燃ごみ",
  "ペット": "ペットボトル",
  "古紙": "古紙",
  "かん": "かん・段ボール",
  "びん": "びん・衣類布類",
  "金属": "金属類・廃食用油・蛍光灯",
  "剪定": "剪定枝・スプレーかん"
 },
 "bag": {
  "もえる": "ごみ指定袋（可燃・不燃兼用）",
  "プラ": "プラスチック製容器包装指定袋",
  "不燃": "ごみ指定袋（可燃・不燃兼用）",
  "ペット": "中身が見える透明な袋",
  "古紙": "種類ごとにひもで十字に縛る",
  "かん": "かんは中身が見える透明な袋。段ボールはたたんでひもで縛る",
  "びん": "びんは中身が見える透明な袋。衣類布類は中身が見える透明な袋",
  "金属": "廃食用油はペットボトルに入れてふたをする。蛍光灯は購入時の箱や新聞紙に包む",
  "剪定": "剪定枝はひもで束ねる。スプレーかんは中身が見える透明な袋"
 },
 "darkInk": [
  "もえる",
  "プラ",
  "不燃",
  "ペット",
  "古紙",
  "かん",
  "びん",
  "金属",
  "剪定"
 ],
 "dayAs": {},
 "regions": [],
 "regionSuffix": "",
 "schedHide": false,
 "schedPick": "",
 "hint": "区域で探す（区域1〜4）。町名でも探せます",
 "contact": "寒川町 環境課 資源廃棄物担当（0467-74-1111）",
 "aiCat": {},
 "footer": "このアプリは、寒川町の「ごみ分別収集日程表」、冊子「家庭から出たごみと資源物の正しい分け方・出し方」をもとに、アプリ用にまとめた非公式ツールです。<br>\n      最新の情報は、寒川町ホームページでご確認ください。<br>\n      お問い合わせ：寒川町 環境課 資源廃棄物担当 <a href=\"tel:0467741111\">0467-74-1111</a>",
 "rules": "\n  <div class=\"rules\">\n    <h2>ごみを出すときのルール</h2>\n    <ul>\n      <li>収集日の<b>朝8時まで</b>に、決められたごみ集積所に出す。</li>\n      <li>可燃ごみ・不燃ごみは<b>ごみ指定袋（可燃・不燃兼用）</b>、プラスチック製容器包装は<b>プラスチック製容器包装指定袋</b>。資源物は中身が見える透明な袋。</li>\n      <li>祝日も収集します（年末年始は日程表のとおり）。</li>\n      <li>宮山・岡田・大曲・一之宮9丁目は川や県道で区域が分かれます。町の区域の説明を確かめてください。</li>\n      <li>ごみ集積所の管理は利用する人みんなで。</li>\n    </ul>\n    <p class=\"small\">くわしくは <a href=\"https://www.town.samukawa.kanagawa.jp/soshiki/kankyokeizai/kankyo/shigenhaikibutsu/info/gomi/shushu/1393052843966.html\" target=\"_blank\" rel=\"noopener\">寒川町「ごみ分別収集日程表」</a> をごらんください。</p>\n  </div>",
 "cats": {
  "もえる": {
   "name": "可燃ごみ",
   "color": [
    "#d3bfdd",
    "#d3bfdd"
   ],
   "bag": "ごみ指定袋（可燃・不燃兼用）",
   "page": "https://www.town.samukawa.kanagawa.jp/soshiki/kankyokeizai/kankyo/shigenhaikibutsu/info/gomi/kateigominowakekatadasikata/syusyuka/1393046708268.html",
   "how": [
    "週2回。収集日の朝8時までにごみ集積所へ",
    "生ごみは水を切る",
    "ごみ指定袋に入らないもの・20kgをこえるものは大型ごみ"
   ],
   "ex": [
    "生ごみ",
    "資源に出せない紙",
    "CD・DVD・ビデオテープ",
    "ビニール製品",
    "葉・草・花"
   ],
   "ng": [
    "剪定した庭木の枝 → 剪定枝の日"
   ]
  },
  "プラ": {
   "name": "プラスチック製容器包装",
   "color": [
    "#d1e391",
    "#d1e391"
   ],
   "bag": "プラスチック製容器包装指定袋",
   "page": "https://www.town.samukawa.kanagawa.jp/soshiki/kankyokeizai/kankyo/shigenhaikibutsu/info/gomi/kateigominowakekatadasikata/syusyuka/1393050739851.html",
   "how": [
    "週1回。朝8時までにごみ集積所へ",
    "中身を使い切り、すすいで汚れを落とす"
   ],
   "ex": [
    "ボトル類・チューブ類",
    "トレイ・カップ・パック",
    "発泡スチロール・エアーキャップ",
    "ネット類・キャップ"
   ],
   "ng": [
    "電池・ライター・注射器・カミソリ",
    "プラスチック製品（容器包装でないもの）→ 不燃ごみ"
   ]
  },
  "不燃": {
   "name": "不燃ごみ",
   "color": [
    "#fbc9c4",
    "#fbc9c4"
   ],
   "bag": "ごみ指定袋（可燃・不燃兼用）",
   "page": "https://www.town.samukawa.kanagawa.jp/soshiki/kankyokeizai/kankyo/shigenhaikibutsu/info/gomi/kateigominowakekatadasikata/syusyuka/1393049250078.html",
   "how": [
    "月2回。朝8時までにごみ集積所へ",
    "刃物は紙で包んで袋に「危険」と書く",
    "ごみ指定袋に入らないもの・20kgをこえるものは大型ごみ"
   ],
   "ex": [
    "プラスチック製品",
    "家電製品（小型家電の指定品目以外）",
    "陶磁器・ガラス製品",
    "乾電池"
   ],
   "ng": [
    "充電式電池・モバイルバッテリー → 町で収集・処理できない（回収協力店へ）"
   ]
  },
  "ペット": {
   "name": "ペットボトル",
   "color": [
    "#a1d2e7",
    "#a1d2e7"
   ],
   "bag": "中身が見える透明な袋",
   "page": "https://www.town.samukawa.kanagawa.jp/soshiki/kankyokeizai/kankyo/shigenhaikibutsu/info/gomi/kateigominowakekatadasikata/basic_garbage_disposal_rules/17688.html",
   "how": [
    "月2回。朝8時までにごみ集積所へ",
    "中を空にしてすすぐ",
    "キャップとラベルはプラスチック製容器包装へ"
   ],
   "ex": [
    "飲料・しょうゆなどのペットボトル"
   ]
  },
  "古紙": {
   "name": "古紙",
   "color": [
    "#f3e8b3",
    "#f3e8b3"
   ],
   "bag": "種類ごとにひもで十字に縛る",
   "page": "https://www.town.samukawa.kanagawa.jp/soshiki/kankyokeizai/kankyo/shigenhaikibutsu/info/gomi/kateigominowakekatadasikata/syusyuka/1393050294939.html",
   "how": [
    "月2回。朝8時までにごみ集積所へ",
    "新聞・飲料用紙パック・本・雑誌・ざつ紙の3種類に分ける"
   ],
   "ex": [
    "新聞・チラシ",
    "飲料用紙パック",
    "本・雑誌・ざつ紙（封筒・紙袋・厚紙など）"
   ]
  },
  "かん": {
   "name": "かん・段ボール",
   "color": [
    "#fdd2b9",
    "#fdd2b9"
   ],
   "bag": "かんは中身が見える透明な袋。段ボールはたたんでひもで縛る",
   "page": "https://www.town.samukawa.kanagawa.jp/soshiki/kankyokeizai/kankyo/shigenhaikibutsu/info/gomi/kateigominowakekatadasikata/syusyuka/18846.html",
   "how": [
    "月2回（かんと段ボールは同じ日）。朝8時までにごみ集積所へ",
    "かんは中を空にしてすすぐ",
    "段ボールは雨の日も袋に入れずに出す"
   ],
   "ex": [
    "飲料・食料品のかん",
    "段ボール"
   ],
   "ng": [
    "スプレーかん → 剪定枝・スプレーかんの日",
    "一斗かん・塗料のかん"
   ]
  },
  "びん": {
   "name": "びん・衣類布類",
   "color": [
    "#89d0c8",
    "#89d0c8"
   ],
   "bag": "びんは中身が見える透明な袋。衣類布類は中身が見える透明な袋",
   "page": "https://www.town.samukawa.kanagawa.jp/soshiki/kankyokeizai/kankyo/shigenhaikibutsu/info/gomi/kateigominowakekatadasikata/syusyuka/18845.html",
   "how": [
    "月2回（びんと衣類布類は同じ日）。朝8時までにごみ集積所へ",
    "びんは中を空にしてすすぎ、ふたを取る",
    "衣類布類はきれいで使えるもの"
   ],
   "ex": [
    "食料・飲料・化粧品・医薬品のびん",
    "きれいな衣類・布類・かばん・くつ"
   ],
   "ng": [
    "乳白色のびん → 不燃ごみ",
    "破れた・汚れた衣類 → 可燃ごみ"
   ]
  },
  "金属": {
   "name": "金属類・廃食用油・蛍光灯",
   "color": [
    "#d8d8c9",
    "#d8d8c9"
   ],
   "bag": "廃食用油はペットボトルに入れてふたをする。蛍光灯は購入時の箱や新聞紙に包む",
   "page": "https://www.town.samukawa.kanagawa.jp/soshiki/kankyokeizai/kankyo/shigenhaikibutsu/info/gomi/kateigominowakekatadasikata/basic_garbage_disposal_rules/17688.html",
   "how": [
    "月1回。朝8時までにごみ集積所へ",
    "金属類は50cm以下のもの（2m未満までは持ち込みか大型ごみ）",
    "蛍光灯・水銀式体温（血圧）計も同じ日"
   ],
   "ex": [
    "なべ・やかん・金属製品",
    "サラダ油などの食用油",
    "蛍光灯・水銀式体温計"
   ],
   "ng": [
    "LED ランプ・白熱灯 → 不燃ごみ"
   ]
  },
  "剪定": {
   "name": "剪定枝・スプレーかん",
   "color": [
    "#bac9e7",
    "#bac9e7"
   ],
   "bag": "剪定枝はひもで束ねる。スプレーかんは中身が見える透明な袋",
   "page": "https://www.town.samukawa.kanagawa.jp/soshiki/kankyokeizai/kankyo/shigenhaikibutsu/info/gomi/kateigominowakekatadasikata/syusyuka/1393049387660.html",
   "how": [
    "月1回。朝8時までにごみ集積所へ",
    "剪定枝は長さ50cm以下・直径10cm以下。泥や土を落とす",
    "スプレーかん・カセットボンベは使い切る"
   ],
   "ex": [
    "庭木の枝・幹",
    "スプレーかん・カセットボンベ"
   ],
   "ng": [
    "木材（加工したもの）→ 可燃ごみか大型ごみ"
   ]
  },
  "粗大": {
   "name": "大型ごみ・特別大型ごみ",
   "color": [
    "#8cc642",
    "#8cc642"
   ],
   "bag": "寒川町証紙を1点ごとに貼る（大型ごみ1枚、特別大型ごみ2枚）",
   "page": "https://www.town.samukawa.kanagawa.jp/soshiki/kankyokeizai/kankyo/shigenhaikibutsu/info/gomi/kateigominowakekatadasikata/syusyuka/12078.html",
   "how": [
    "町の委託業者に電話で予約（収集は月〜金曜日）",
    "証紙に氏名を書いて貼り、朝8時までに家の外へ",
    "2m 未満のものに限る"
   ],
   "ex": [
    "タンス・ベッド・ソファー",
    "食器棚・机・テーブル",
    "自転車"
   ]
  },
  "×": {
   "name": "町で収集・処理できないもの",
   "color": [
    "#939598",
    "#939598"
   ],
   "bag": "販売店・専門業者・回収協力店へ",
   "page": "https://www.town.samukawa.kanagawa.jp/soshiki/kankyokeizai/kankyo/shigenhaikibutsu/info/gomi/kateigominowakekatadasikata/syusyuhuka/index.html",
   "how": [
    "エアコン・テレビ・冷蔵庫・洗濯機などは家電リサイクル（販売店へ）",
    "パソコンはメーカーなどの回収",
    "小型家電は町の回収ボックスか宅配回収へ",
    "充電式電池は回収協力店へ"
   ],
   "ex": [
    "家電4品目・パソコン",
    "小型家電（回収ボックス）",
    "消火器・タイヤ・ピアノ",
    "石・コンクリート・塗料"
   ]
  }
 }
}/*CITY-END*/);
