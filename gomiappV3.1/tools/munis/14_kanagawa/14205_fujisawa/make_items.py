"""神奈川県 藤沢市（14205）：品目検索のデータ（items.js）を作る。

元：市の「ごみ検索システム」（https://fujisawa-city.sakura.ne.jp/ 。市の「藤沢市ごみ分別アプリ」と同じ品目）の品目データ
    https://fujisawa-city.sakura.ne.jp/data/item.json → 元データ/14_神奈川県/14205_藤沢市/検索システム/item.json
  列：item（品目）・kana（よみ）・kubun（区分）・bunrui（資源の種類）・bikou（備考）・dasikata（出し方）・houhou（収集方法）・memo
  オープンデータではない（市のサイトの「著作権」の決まり。license.json）。

  ・区分 → アプリの区分（カレンダーの札）：可燃・ビン → 可燃、不燃・商品プラ・本・雑がみ → 不燃、プラ・廃食用油・特定（危険ごみ・テープ類）→ プラ、
    カン・なべ類 → カン、ペットボトル → ペット、その他資源 → その他、大型・特別（特別大型ごみ）→ 大型、大型商品プラ → 大型プラ、剪定 → 剪定、× → ×。
    同じ札の中の種類は、注意の頭に「ビン。」「商品プラスチック。」のように書く。
  ・ブロックで出す日がちがうもの（items.js の5つめ：地域 → 札）
    全品目戸別収集の試行区域：本・雑がみ → その他の日、段ボール → 不燃の日、飲料用紙パック → ペットの日（ブロック収集日程カレンダー16・21〜26ページ）
    1ブロック：新聞・折込広告 → 不燃の日（札「不本新」）
  ・注意：備考と、品目ごとの出し方・メモ。どの品目にも同じように書いてある文（袋の種類・大型ごみ納付券の案内など）は、区分の説明（city.js）にあるのではぶく。
使い方：python gomiappV3.1/tools/munis/14_kanagawa/14205_fujisawa/make_items.py
"""
import collections
import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "14_神奈川県" / "14205_藤沢市" / "検索システム" / "item.json"
TRIAL_REGIONS = ["2ブロック（試行区域）", "4ブロック（試行区域）", "8ブロック（試行区域）", "9ブロック（試行区域）", "10ブロック（試行区域）"]
# (kubun, bunrui) → (アプリの区分, 注意の頭)
CAT = {
    ("可燃", ""): ("可燃", ""), ("資源", "ビン"): ("可燃", "ビン（可燃ごみと同じ日。バケツなどに入れる）。"),
    ("不燃", ""): ("不燃", ""), ("商品プラ", ""): ("不燃", "商品プラスチック（不燃ごみと同じ日。透明・半透明袋）。"),
    ("本・雑がみ", ""): ("不燃", "本・雑がみ。"),
    ("プラ", ""): ("プラ", "プラスチック製容器包装。"), ("資源", "廃食用油"): ("プラ", "廃食用油。"),
    ("特定", ""): ("プラ", "危険ごみ・テープ類。"),
    ("資源", "カン・なべ類"): ("カン", ""), ("資源", "ペットボトル"): ("ペット", ""), ("ペットボトル", "ペットボトル"): ("ペット", ""),
    ("その他資源", ""): ("その他", None), ("その他資源", "飲料用紙パック"): ("その他", "飲料用紙パック。"),
    ("その他資源", "新聞紙"): ("その他", "新聞・折込広告。"),
    ("大型", ""): ("大型", ""), ("特別", ""): ("大型", "特別大型ごみ。"), ("大型商品プラ", ""): ("大型プラ", ""),
    ("剪定", ""): ("剪定", ""), ("×", ""): ("×", ""),
}
SHORT_MEMO = {
    "●使用済小型家電": "小型家電の回収ボックス（市役所本庁舎・市民センターなど20か所。30cm×15cmの口に入るもの）にも出せる（無料）。",
}


def nk(s):
    s = unicodedata.normalize("NFKC", s or "").replace("\n", " ").strip()
    return re.sub(r"\s+", " ", s)


def zen_paren(s):
    return s.replace("(", "（").replace(")", "）")


def yomi_of(x):
    toks = [t.strip() for t in (x.get("kana") or "").split(",")]
    hira = [t for t in toks if t and re.fullmatch(r"[ぁ-ゖー・ 　]+", t)]
    guess = kana.yomi(re.split(r"[（(]", x["item"])[0] or x["item"]).replace(" ", "")
    if hira:   # よみの欄には別の呼び名（商品名など）も入っているので、品名から作ったよみにいちばん近いものを使う
        return max(hira, key=lambda t: (difflib.SequenceMatcher(None, t, guess).ratio(), "ー" in t)).replace(" ", "")
    return guess


def other_kind(x):
    """その他資源の種類：段ボール・飲料用紙パック・新聞・古布類"""
    if x["bunrui"] == "飲料用紙パック":
        return "紙パック"
    if x["bunrui"] == "新聞紙":
        return "新聞"
    if x["bikou"].startswith("段ボール") or x["item"] == "段ボール":
        return "段ボール"
    return "古布"


def items():
    d = json.loads(SRC.read_text(encoding="utf-8-sig"))
    common = collections.Counter()
    for x in d:
        for f in ("dasikata", "memo"):
            common[nk(x[f])] += 1
    out = []
    for x in d:
        key = (x["kubun"], x["bunrui"])
        if key not in CAT:
            raise SystemExit(f"知らない区分：{key}（{x['item']}）")
        app, head = CAT[key]
        region = None
        if x["kubun"] == "その他資源":
            kind = other_kind(x)
            if kind == "段ボール":
                head, region = "段ボール。", {r: "不燃" for r in TRIAL_REGIONS}
            elif kind == "紙パック":
                region = {r: "ペット" for r in TRIAL_REGIONS}
            elif kind == "新聞":
                region = {"1ブロック": "不燃"}
            elif head is None:
                head = "古布類（雨の日は出さない）。"
        elif x["kubun"] == "本・雑がみ":
            region = {r: "その他" for r in TRIAL_REGIONS}
        parts = [head or ""]
        b = nk(x["bikou"])
        if b and b not in ("段ボール", "古布類", "新聞･折込広告", "新聞・折込広告"):
            b = re.sub(r"^古布類[、,､。]?", "", b)
            parts.append(b if b.endswith(("。", "）", ")")) else b + "。")
        for f in ("dasikata", "memo"):
            v = nk(x[f])
            if not v or v == "*" or v == b:
                continue
            short = next((s for k, s in SHORT_MEMO.items() if v.startswith(k)), None)
            if short:
                parts.append(short)
            elif common[v] < 10:
                parts.append(v if v.endswith(("。", "）", ")")) else v + "。")
        if x["houhou"].startswith("市では"):
            parts.append(nk(x["houhou"]))
        note = zen_paren("".join(parts)).replace("｡", "。").replace("､", "、").replace("･", "・")
        name = zen_paren(nk(x["item"]))
        row = [name, app, yomi_of(x)]
        if note or region:
            row.append(note)
        if region:
            row.append(region)
        out.append(row)
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["14205"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 藤沢市（14205）の品目検索のデータ（{len(out)}件）\n"
        "// 藤沢市「ごみ検索システム」の品目データ。tools/munis/14_kanagawa/14205_fujisawa/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意, {地域: 札}（ブロックで出す日がちがうもの）]\n"
        'gomiData("14205", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
    print(collections.Counter(r[1] for r in out))
