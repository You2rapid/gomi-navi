// 訳のたしかめ：区分の名前の訳の抜けと、出し方の訳（i18n/<言語>/<自治体コード>.js）の抜け・ずれを数える
// 使い方（gomiappV3.2 のフォルダで）：
//   node tools/check_tr.js            … 全部の市町村のまとめ
//   node tools/check_tr.js 35215      … その市の、訳のない文を全部出す（訳を足すときに使う）
//   GOMI_LANG=zh node tools/check_tr.js … 中国語で数える（はじめは en）
// 画面の文字の辞書（index.html の EN・ZH）の抜けと、TR_FILES（訳のファイルの一覧）が本当のファイルと合っているかも見る
// 訳のファイルのある市は、品目の名前・注意、主なもの・出せないもの、問い合わせ先、ルール（__rules）・フッター（__footer）の訳も数える
// 訳のファイルの左側（日本語）は、city.js の bag・how・long・cats の bag とまったく同じ文にする。
// 市の資料が直されて日本語が変わると「ずれ」に出るので、そのときは訳も直す。
const fs = require("fs"), path = require("path");
const ROOT = path.join(__dirname, "..");
const DATA = path.join(ROOT, "..", "gomiappV3.1", "data");
const LANG = process.env.GOMI_LANG || "en";

global.window = {};
eval(fs.readFileSync(path.join(ROOT, "i18n", "terms.js"), "utf8"));
const html = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
eval(html.match(/\/\/ 区分の名前の訳（i18n[\s\S]*?\n}\n/)[0]);
const TR = {};
global.gomiTr = (lang, code, map) => { const L = TR[lang] = TR[lang] || {}; L[code] = Object.assign(L[code] || {}, map); };

const cities = [];
(function walk(d){
  for (const f of fs.readdirSync(d)){
    const p = path.join(d, f);
    if (fs.statSync(p).isDirectory()) walk(p);
    else if (f === "city.js"){
      global.gomiData = (code, kind, x) => cities.push({code, x});
      eval(fs.readFileSync(p, "utf8"));
      // 品目（items.js）も読む（品目の名前・注意の訳を数えるため）
      const ip = path.join(d, "items.js");
      if (fs.existsSync(ip)){ global.gomiData = (code, kind, it) => { cities[cities.length - 1].items = it; }; eval(fs.readFileSync(ip, "utf8")); }
    }
  }
})(DATA);

const only = process.argv[2];
let catMiss = 0, lines = 0, done = 0, withTr = 0;
const rows = [];
let itemAll = 0, itemDone = 0;
for (const {code, x, items} of cities.sort((a, b) => a.code.localeCompare(b.code))){
  const names = new Set(Object.values(x.long || {}).concat(Object.values(x.cats).map(c => c.name)));
  const nm = [...names].filter(n => !catTr(n, LANG));
  catMiss += nm.length;
  const texts = new Set();
  for (const c of Object.values(x.cats)){ if (c.bag) texts.add(c.bag); (c.how || []).forEach(h => texts.add(h)); }
  for (const v of Object.values(x.bag || {})) texts.add(v);
  // 品目の名前・注意、主なもの・出せないもの・ひとこと、問い合わせ先などは、訳のファイルがある市だけ数える
  const more = new Set();
  for (const c of Object.values(x.cats)){ ["ex", "ng"].forEach(k => (c[k] || []).forEach(h => more.add(h))); if (c.tip) more.add(c.tip); if (c.link) more.add(c.link.text); }
  [x.contact, x.schedPick].concat(x.regions || []).forEach(v => v && more.add(v));
  (items || []).forEach(it => { const a = Array.isArray(it) ? it : [it.n, it.c, it.y, it.d]; more.add(a[0]); if (a[3]) more.add(a[3]); });
  ["__rules", "__footer"].forEach(k => more.add(k));
  texts.forEach(t => more.delete(t));
  const f = path.join(ROOT, "i18n", LANG, code + ".js");
  if (fs.existsSync(f)){ eval(fs.readFileSync(f, "utf8")); withTr++; }
  const m = (TR[LANG] || {})[code] || {};
  const has = Object.keys(m).length > 0;
  const miss = [...texts].filter(t => !m[t]), extra = Object.keys(m).filter(k => !texts.has(k) && !more.has(k));
  const moreMiss = has ? [...more].filter(t => !m[t]) : [];
  if (has){ itemAll += more.size; itemDone += more.size - moreMiss.length; }
  lines += texts.size; done += texts.size - miss.length;
  if (only === code){
    console.log(`${code}：区分の名前で訳のないもの ${nm.length}`); nm.forEach(n => console.log("  " + n));
    console.log(`出し方・袋の文で訳のないもの ${miss.length}`); miss.forEach(t => console.log("  " + t));
    console.log(`品目・主なもの・ルールなどで訳のないもの ${moreMiss.length}`); moreMiss.forEach(t => console.log("  " + t));
    console.log(`訳のファイルにあるが、市の資料にない文（ずれ） ${extra.length}`); extra.forEach(t => console.log("  " + t));
  }
  rows.push(`${code}\t区分の名前の抜け ${nm.length}\t出し方 ${texts.size - miss.length}/${texts.size}${has ? `\t品目など ${more.size - moreMiss.length}/${more.size}` : ""}${extra.length ? `\tずれ ${extra.length}` : ""}`);
}
// 画面の文字の辞書：EN にある文が、えらんだ言語の辞書にもあるか
const dictOf = name => { const m = html.match(new RegExp("const " + name + " = (\\{[\\s\\S]*?\\n\\});")); return m ? eval("(" + m[1] + ")") : null; };
const EN = dictOf("EN"), D = dictOf(LANG.toUpperCase());
const uiMiss = D ? Object.keys(EN).filter(k => D[k] == null) : null;
// TR_FILES と、i18n/<言語>/ にあるファイルが合っているか
const TRF = eval("(" + html.match(/const TR_FILES = (\{[^\n]*\});/)[1] + ")");
const dir = path.join(ROOT, "i18n", LANG);
const real = fs.existsSync(dir) ? fs.readdirSync(dir).filter(f => /^\d+\.js$/.test(f)).map(f => f.slice(0, -3)).sort() : [];
const listed = (TRF[LANG] || []).slice().sort();
const trfOk = real.join() === listed.join();
if (!only){
  console.log(rows.join("\n"));
  console.log(`\n市町村 ${cities.length}／区分の名前の抜け ${catMiss}／出し方の訳がある市 ${withTr}／出し方の文 ${done}/${lines}／訳のある市の品目・ルールなど ${itemDone}/${itemAll}`);
  console.log(`言語 ${LANG}／画面の文字の辞書の抜け ${uiMiss ? uiMiss.length : "辞書がありません"}${uiMiss && uiMiss.length ? "（" + uiMiss.slice(0, 5).join("・") + "…）" : ""}／TR_FILES ${trfOk ? "ファイルと合っています" : "ファイルと合いません（ファイル " + real.join(",") + "、一覧 " + listed.join(",") + "）"}`);
}
