// 言語の一覧（このアプリで用意している言語）
// ・GOMI_LANG_ON：アプリに出す言語。管理アプリの「外国語（3.2）」の表でえらぶと、この行が書きかわる（日本語はいつも出す）
// ・言語ごとの訳は i18n/lang/<code>.js（日本語は index.html の中）
// ・name：言語の一覧に出す名前（その言語で書く）。short：右上のボタンに出す短い名前
// ・hl：画面の lang（字の形が正しく出るように）。match：スマホの言語の設定（例 ko-KR）に合うか見る形
// ・ja：日本語のなかま（区分の名前の下に訳を付けない）。roma：地区・市の名前にローマ字を付ける
window.GOMI_LANG_LIST = [
  {code: "ja", name: "日本語", short: "日本語", ja: true, hl: "ja", match: "^ja\\b", jp: "日本語"},
  {code: "ej", name: "やさしい にほんご", short: "やさしい", ja: true, hl: "ja", jp: "やさしい日本語"},
  {code: "en", name: "English", short: "EN", hl: "en", roma: true, match: "^en\\b", jp: "英語"},
  {code: "zh", name: "简体中文", short: "简中", hl: "zh-Hans", match: "^zh(?!-(?:TW|HK|MO|Hant))", jp: "中国語（簡体字）"},
  {code: "zt", name: "繁體中文", short: "繁中", hl: "zh-Hant", match: "^zh-(?:TW|HK|MO|Hant)", jp: "中国語（繁体字）"},
  {code: "ko", name: "한국어", short: "한국어", hl: "ko", roma: true, match: "^ko\\b", jp: "韓国語"},
  {code: "vi", name: "Tiếng Việt", short: "VI", hl: "vi", roma: true, match: "^vi\\b", jp: "ベトナム語"},
  {code: "pt", name: "Português", short: "PT", hl: "pt-BR", roma: true, match: "^pt\\b", jp: "ポルトガル語"},
  {code: "es", name: "Español", short: "ES", hl: "es", roma: true, match: "^es\\b", jp: "スペイン語"},
  {code: "tl", name: "Tagalog", short: "TL", hl: "tl", roma: true, match: "^(?:tl|fil)\\b", jp: "タガログ語"},
  {code: "ne", name: "नेपाली", short: "नेपाली", hl: "ne", roma: true, match: "^ne\\b", jp: "ネパール語"},
  {code: "id", name: "Bahasa Indonesia", short: "ID", hl: "id", roma: true, match: "^(?:id|in)\\b", jp: "インドネシア語"}
];
window.GOMI_LANG_ON = ["ja", "ej", "en", "zh", "zt", "ko", "vi", "pt", "es", "tl", "ne", "id"];

// 言語のファイル（i18n/lang/<code>.js）が自分をここに入れる
function gomiLang(d){
  (window.GOMI_LANG_DEFS = window.GOMI_LANG_DEFS || {})[d.code] = d;
  const T = window.GOMI_TERMS = window.GOMI_TERMS || {sep: {}, ng: {}, paren: {}};
  if (d.terms){ T[d.code] = d.terms.words; T.sep[d.code] = d.terms.sep || {}; T.ng[d.code] = d.terms.ng || []; T.paren[d.code] = d.paren || [" (", ")"]; }
}

// 収集の決まり（毎週月・木曜日、第1・3水曜日、月1回 など）を訳す共通のしくみ。言語ごとの書き方は P でわたす
//   P.days([1, 4]) → "Mon, Thu" のような曜日の書き方（0 が日曜日）
//   P.weekly(曜日) P.biweekly(曜日) P.nth([1, 3], 曜日) P.month(n) P.monthRange(a, b) P.year(n) P.seeCal P.seeDates P.sep
// 訳しきれないもの（日本語が残るもの）は日本語のまま。漢字を使う言語は P.left に「日本語が残った」とみなす字を入れる（例 /[ぁ-んァ-ヶ曜毎]/）
function gomiRuleText(s, P){
  if (!s) return s;
  const days = m => P.days(m.replace(/曜日?$/, "").split(/[・、]/).map(c => "日月火水木金土".indexOf(c)));
  const D = "([月火水木金土日](?:[・、][月火水木金土日])*)曜日?";
  let r = s.normalize("NFKC").trim().replace(/\s+/g, "\u0001")
    .replace(/（日はカレンダーで確認）|\(日はカレンダーで確認\)/g, P.seeDates).replace(/（カレンダーで確認）|\(カレンダーで確認\)/g, P.seeCal)
    .replace(/月(\d+)[〜~](\d+)回/g, (m, a, b) => P.monthRange(+a, +b)).replace(/月(\d+)回/g, (m, n) => P.month(+n)).replace(/年(\d+)回/g, (m, n) => P.year(+n))
    .replace(new RegExp("(?:毎月)?第(\\d+(?:[・、]\\d+)*)" + D, "g"), (m, n, d) => P.nth(n.split(/[・、]/).map(Number), days(d)))
    .replace(new RegExp("毎週" + D, "g"), (m, d) => P.weekly(days(d))).replace(new RegExp("隔週" + D, "g"), (m, d) => P.biweekly(days(d)))
    .replace(new RegExp(D, "g"), (m, d) => days(d));
  r = r.replace(/\u0001/g, P.sep == null ? ", " : P.sep).trim();
  return (P.left || /[ぁ-んァ-ヶ一-龠々]/).test(r) ? s : r;
}
