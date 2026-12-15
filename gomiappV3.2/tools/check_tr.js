// 訳のたしかめ：区分の名前の訳の抜けと、出し方の訳（i18n/<言語>/<自治体コード>.js）の抜け・ずれを数える
// 使い方（gomiappV3.2 のフォルダで）：
//   node tools/check_tr.js            … 全部の市町村のまとめ
//   node tools/check_tr.js 35215      … その市の、訳のない文を全部出す（訳を足すときに使う）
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
global.gomiTr = (lang, code, map) => { (TR[lang] = TR[lang] || {})[code] = map; };

const cities = [];
(function walk(d){
  for (const f of fs.readdirSync(d)){
    const p = path.join(d, f);
    if (fs.statSync(p).isDirectory()) walk(p);
    else if (f === "city.js"){
      global.gomiData = (code, kind, x) => cities.push({code, x});
      eval(fs.readFileSync(p, "utf8"));
    }
  }
})(DATA);

const only = process.argv[2];
let catMiss = 0, lines = 0, done = 0, withTr = 0;
const rows = [];
for (const {code, x} of cities.sort((a, b) => a.code.localeCompare(b.code))){
  const names = new Set(Object.values(x.long || {}).concat(Object.values(x.cats).map(c => c.name)));
  const nm = [...names].filter(n => !catTr(n, LANG));
  catMiss += nm.length;
  const texts = new Set();
  for (const c of Object.values(x.cats)){ if (c.bag) texts.add(c.bag); (c.how || []).forEach(h => texts.add(h)); }
  for (const v of Object.values(x.bag || {})) texts.add(v);
  const f = path.join(ROOT, "i18n", LANG, code + ".js");
  if (fs.existsSync(f)){ eval(fs.readFileSync(f, "utf8")); withTr++; }
  const m = (TR[LANG] || {})[code] || {};
  const miss = [...texts].filter(t => !m[t]), extra = Object.keys(m).filter(k => !texts.has(k));
  lines += texts.size; done += texts.size - miss.length;
  if (only === code){
    console.log(`${code}：区分の名前で訳のないもの ${nm.length}`); nm.forEach(n => console.log("  " + n));
    console.log(`出し方・袋の文で訳のないもの ${miss.length}`); miss.forEach(t => console.log("  " + t));
    console.log(`訳のファイルにあるが、市の資料にない文（ずれ） ${extra.length}`); extra.forEach(t => console.log("  " + t));
  }
  rows.push(`${code}\t区分の名前の抜け ${nm.length}\t出し方 ${texts.size - miss.length}/${texts.size}${extra.length ? `\tずれ ${extra.length}` : ""}`);
}
if (!only){
  console.log(rows.join("\n"));
  console.log(`\n市町村 ${cities.length}／区分の名前の抜け ${catMiss}／出し方の訳がある市 ${withTr}／出し方の文 ${done}/${lines}`);
}
