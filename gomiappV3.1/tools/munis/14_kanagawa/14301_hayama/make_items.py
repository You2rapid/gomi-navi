"""神奈川県 葉山町（14301）：品目検索のデータ（items.js）を作る。

元：「ごみと資源物の分け方・出し方 早見表」（令和7年3月からの版。町のページ「ごみ・資源の分け方と出し方」の PDF。41ページ、文字で読める）
    https://www.town.hayama.lg.jp/material/files/group/11/R7bunnbetu-hayami.pdf
    → 元データ/14_神奈川県/14301_葉山町/品目/早見表.pdf
  葉山町には品目のオープンデータがない（県のカタログ・BODIK にない。2026-12-14）。

読み方：1ページに表が1つ（品名・分別区分・排出方法・備考）。行の高さは 24〜29。
  行ごとのたての罫線（高さ 24〜29）の上下で行を決め、字の x で列に分ける（見出し「品　　名」「分別区分」「排出」「備　　考」の位置から）。
  ・品名の列の左はしの大きい字（あ・い…）は50音の見出しなので取る。
  ・ティーバッグは早見表では燃やすごみだが、令和8年度の収集カレンダーで「生ごみ（そのまま出せる）」なので、カレンダーにあわせる（NEWER）。
  ・分別区分は町の区分（燃やすごみ・びん・アルミ缶など）。アプリの区分は収集日のまとまり（TO_CAT）。町の区分の名前は注意の頭に入れる。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14301_hayama/make_items.py （--rows で読んだ行を見る）
"""
import collections
import json
import re
import sys
import unicodedata
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "14_神奈川県" / "14301_葉山町" / "品目" / "早見表.pdf"
# 町の分別区分 → アプリの区分（収集日のまとまり。カレンダーの1つのマスに入るもの）
TO_CAT = {
    "生ごみ": "生ごみ", "燃やすごみ": "もやす", "容器包装プラスチック": "容器プラ", "プラスチックごみ": "プラごみ",
    "アルミ缶": "缶紙布", "スチール缶": "缶紙布", "金属製調理器具": "缶紙布", "その他金属類": "缶紙布", "紙パック": "缶紙布",
    "ミックスペーパー": "缶紙布", "新聞": "缶紙布", "新聞紙": "缶紙布", "雑誌": "缶紙布", "ダンボール": "缶紙布", "布類": "缶紙布",
    "びん": "びん", "白色トレイ": "びん", "ペットボトル": "びん", "廃食油": "びん",
    "埋立ごみ": "埋立", "小型電気製品": "埋立", "蛍光管": "埋立", "電球": "埋立", "スプレー缶": "埋立", "カセットボンベ": "埋立",
    "乾電池": "埋立", "ライター": "埋立", "電子タバコ": "埋立", "有害ごみ": "埋立",
    "草木類": "草木", "粗大ごみ（有料）": "粗大",
    "蛍光管・電球": "埋立", "生ごみ・燃やすごみ": "生ごみ",
    "処理困難物": "×", "家電リサイクル法対象機器": "×", "資源有効利用促進法対象機器": "×", "リサイクルボックス": "×",
}
# アプリの区分の名前と同じなので、注意の頭に入れなくてよい町の区分
# 令和8年度の収集カレンダー（令和8年3月）の「分け方・出し方」に、早見表とちがう区分で書いてあるもの → カレンダーにあわせる
NEWER = {"ティーバッグ": ("生ごみ", "令和8年度の収集カレンダーでは「生ごみ」（ティーバッグ・ドリップバッグはそのまま出せる）。")}
SAME = {"生ごみ", "燃やすごみ", "容器包装プラスチック", "プラスチックごみ", "草木類", "粗大ごみ（有料）"}


def read_rows():
    doc = pymupdf.open(SRC)
    rows = []
    for pi, page in enumerate(doc):
        hd = {}
        for w in page.get_text("dict")["blocks"]:
            for ln in w.get("lines", []):
                for sp in ln["spans"]:
                    t = re.sub(r"\s", "", sp["text"])
                    if t in ("品名", "分別区分", "排出", "備考"):
                        hd[t] = sp["bbox"]
        if len(hd) < 4:
            raise SystemExit(f"{pi + 1}ページ：表の見出しが見つかりません {hd}")
        # 列の左はし：分別区分の字は中央寄せなので、品名と分別区分の見出しのあいだ
        c_cat = (hd["品名"][2] + hd["分別区分"][0]) / 2 + 40
        c_how, c_note = hd["排出"][0] - 3, hd["排出"][2] + 3
        bands = sorted({(round(g["rect"].y0), round(g["rect"].y1)) for g in page.get_drawings()
                        if 20 < g["rect"].height < 60 and g["rect"].width < 1 and g["rect"].y0 > hd["品名"][3]})   # 行ごとのたての罫線
        bands = [b for i, b in enumerate(bands) if i == 0 or b[0] - bands[i - 1][0] > 5]
        cells = collections.defaultdict(lambda: [[], [], [], []])
        for w in page.get_text("dict")["blocks"]:
            for ln in w.get("lines", []):
                for sp in ln["spans"]:
                    t = sp["text"].strip()
                    x0, y0, x1, y1 = sp["bbox"]
                    if not t or y0 < hd["品名"][3] or sp["size"] > 12 or x0 > 560:
                        continue
                    yc = (y0 + y1) / 2
                    bi = [i for i, b in enumerate(bands) if b[0] - 1 <= yc < b[1] + 1]
                    if not bi:
                        if yc > 800 or yc < bands[0][0]:
                            continue   # ページ番号・1ページ目の表の上の説明
                        raise SystemExit(f"{pi + 1}ページ「{t}」（y={yc:.0f}）：行の帯がありません")
                    ci = 3 if x0 >= c_note else 2 if x0 >= c_how else 1 if x1 > c_cat else 0
                    cells[bi[0]][ci].append((x0, y0, t))
        for bi in sorted(cells):
            parts = [[t for x, y, t in sorted(c, key=lambda q: (round(q[1] / 4), q[0]))] for c in cells[bi]]
            # 備考の行のおわりが「ください」「です」などなら、そこで文が切れている
            note = "".join(t + ("。" if re.search(r"(ください|です|ません)$", t) else "") for t in parts[3])
            name, cat, how = ["".join(p) for p in parts[:3]]
            if not name and not cat:
                continue
            rows.append([name, cat, how, note, pi + 1])
    return rows


def clean(s):
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）")
    return re.sub(r"\s+", "", s)


def items():
    out, seen = [], set()
    for n, c, h, d, p in read_rows():
        name, c = clean(n), clean(c)
        if c not in TO_CAT:
            # 長い品名のとき、品名の終わりと分別区分が1つの字のかたまりになっている
            k = max((k for k in TO_CAT if c.endswith(k)), key=len, default=None)
            if k:
                name, c = name + c[:-len(k)], k
        if c not in TO_CAT:
            raise SystemExit(f"{p}ページ「{name}」：分別区分「{c}」が TO_CAT にありません")
        cat = TO_CAT[c]
        note = re.sub(r"P\d+(・P?\d+)?参照", "", d.strip())   # 冊子のページ（アプリにはない）
        note = clean(re.sub(r"[\s　]+", "。", note.strip()))
        if c not in SAME:
            note = f"{c}。{note}" if note else c
        if note and note[-1] not in "。）」":
            note += "。"
        if name in NEWER:
            cat, note = NEWER[name][0], NEWER[name][1] + note
        if (name, cat) in seen:
            continue
        seen.add((name, cat))
        y = kana.yomi(re.split(r"（", name)[0] or name).replace(" ", "")
        out.append([name, cat, y, note] if note else [name, cat, y])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--rows" in sys.argv:
        for r in read_rows():
            print(r[4], " | ".join(r[:4]))
        sys.exit()
    m = M.munis(["14301"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 葉山町（14301）の品目検索のデータ（{len(out)}件）\n"
        "// 葉山町の「ごみと資源物の分け方・出し方 早見表」から。tools/munis/14_kanagawa/14301_hayama/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14301", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
