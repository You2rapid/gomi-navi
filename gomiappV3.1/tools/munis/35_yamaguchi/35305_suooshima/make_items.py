"""山口県 周防大島町（35305）：「五十音順ごみ分別区分一覧表」（PDF）から品目検索のデータ（data/35_yamaguchi/35305_suooshima/items.js）を作る。

使い方（gomi フォルダで）： python gomiappV3.1/tools/munis/35_yamaguchi/35305_suooshima/make_items.py
元：町のサイト「ごみの収集」 https://www.town.suo-oshima.lg.jp/soshiki/16/1282.html の「五十音順ごみ分別区分一覧表」（PDF、20ページ）
    → 元データ/35_山口県/35305_周防大島町/分別の冊子/五十音順ごみ分別区分一覧表.pdf
    （「ごみ分別の手引き」の 23〜42ページを抜き出したもの）

PDF の形（文字が取り出せる。表は線で引いてある）:
  列：品目（左の大きいマス）・品目の種類（右の小さいマス。ないこともある）・分別区分・ページ・分別のポイント・注意点。
  奇数ページと偶数ページで表の位置が左右に 42.6 ずれている（見出しの帯が外側にある）。
  分別区分のマスの横線で行を分け、品目・注意点のマスは、その行をふくむ横線のあいだ（2行以上にまたがるマス）から読む。
  分別区分が空の行は「「○○」参照」（ほかの品目を見る）→ 見る先の行（種類ごとに）を、その品目の名前で入れる。

品名：品目（種類があれば「品目（種類）」）。知らない分別区分が出たら止める。
注意：分別のポイント・注意点（行の右はしまで届いていない行は文の終わりとみて「。」でつなぐ）。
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

PDF = "分別の冊子/五十音順ごみ分別区分一覧表.pdf"
CATS = {"燃やせるごみ": "可燃", "容器包装プラスチック": "容プラ", "その他プラスチック": "他プラ", "空ビン": "ビン", "空カン": "カン",
        "ペットボトル": "ペット", "金属類": "金属", "埋立ごみ": "埋立", "有害ごみ": "有害", "粗大ごみ": "粗大",
        "特定家庭用機器": "家電", "家庭用パソコン": "PC", "収集できない": "持込", "収集も処理もできない": "×"}
# 列の左の線（奇数ページ）。偶数ページは SHIFT だけ左
X = {"main": 91.1, "sub": 176.1, "cat": 258.3, "page": 346.2, "note": 377.4, "end": 567.3}
SHIFT = -42.6
# 品目・種類のマスで、2行が1つの名前ではなく2つ並べてあるもの（「・」でつなぐ）
TWO = {"オーブントースター", "ゴム製", "革製"}
# 「○○」参照の○○が、表の品目の書き方とちがうもの（参照の書き方 → 表の品目）
ALIAS = {"椅子": "いす", "剪定枝": "剪定枝・剪定木"}


def nf(t):
    """全角英数を半角に（かっこ・～などは全角のまま）"""
    t = unicodedata.normalize("NFKC", t)
    return t.replace("(", "（").replace(")", "）").replace("~", "～")


def hlines(page, o):
    segs = []
    for d in page.get_drawings():
        for it in d["items"]:
            if it[0] == "l" and abs(it[1].y - it[2].y) < 0.3:
                segs.append((min(it[1].x, it[2].x) - o, max(it[1].x, it[2].x) - o, round(it[1].y, 1)))
    return segs


def ys(segs, a, b):
    return sorted({y for x0, x1, y in segs if x0 <= a + 1 and x1 >= b - 1})


def lines_in(words, x0, x1, y0, y1):
    """マスの中の文字を行ごとに（文字, 行の右はし）"""
    ls = collections.defaultdict(list)
    for w in words:
        cy = (w[1] + w[3]) / 2
        if x0 - 1 <= w[0] < x1 and y0 < cy < y1:
            ls[round(cy)].append(w)
    return [("".join(w[4] for w in sorted(v)), max(w[2] for w in v)) for _, v in sorted(ls.items())]


def name_of(ls):
    out = ""
    for t, _ in ls:
        out += ("・" if out in TWO else "") + t
    return out


def note_of(ls, right):
    out = ""
    for t, x1 in ls:
        out += t
        if x1 < right - 12 and not re.search(r"[でのをにはがと、・]$", t):
            out += "。"
    return re.sub(r"。+$", "", out)


def read_rows(path):
    doc = pymupdf.open(path)
    rows = []
    for pno, page in enumerate(doc):
        o = 0 if pno % 2 == 0 else SHIFT
        segs = hlines(page, o)
        mainY = ys(segs, X["main"], X["sub"])
        noteY = ys(segs, X["note"], X["end"])
        if len(mainY) < 5:
            raise SystemExit(f"{path.name} {pno + 1}ページ：表の線が読めません")
        catY = [y for y in ys(segs, X["cat"], X["page"]) if mainY[0] <= y <= mainY[-1]]
        words = page.get_text("words")
        for y0, y1 in zip(catY, catY[1:]):
            mi = max(y for y in mainY if y <= y0 + 0.5)
            mj = min(y for y in mainY if y >= y1 - 0.5)
            ni = max(y for y in noteY if y <= y0 + 0.5)
            nj = min(y for y in noteY if y >= y1 - 0.5)
            main = nf(name_of(lines_in(words, X["main"] + o, X["sub"] + o, mi, mj)))
            sub = nf(name_of(lines_in(words, X["sub"] + o + 0.5, X["cat"] + o, y0, y1)))
            cat = nf(name_of(lines_in(words, X["cat"] + o + 0.5, X["page"] + o, y0, y1)))
            note = nf(note_of(lines_in(words, X["note"] + o + 0.5, X["end"] + o, ni, nj), X["end"] + o))
            if main.replace(" ", "") == "品目":
                continue                      # 見出しの行
            if not main:
                raise SystemExit(f"{path.name} {pno + 1}ページ：品目のない行（{sub} {cat}）")
            rows.append({"main": main, "sub": sub, "cat": cat, "note": note, "page": pno + 1})
    return rows


# 読みがまちがいやすいもの（品目 → 読み）
YOMI = {"塩ビパイプ": "えんびぱいぷ", "油類": "あぶらるい", "油類の容器": "あぶらるいのようき", "一輪車": "いちりんしゃ",
        "グロー球": "ぐろーきゅう", "くん煙殺虫剤の容器": "くんえんさっちゅうざいのようき", "珪藻土マット": "けいそうどまっと",
        "土のう袋": "どのうぶくろ", "発炎筒・発煙筒": "はつえんとう・はつえんとう", "ビール瓶": "びーるびん", "ひげそり器": "ひげそりき",
        "湯呑み": "ゆのみ", "剪定枝・剪定木": "せんていし・せんていぼく"}


def yomi_of(main):
    """品目の読み。かっこの中がひらがなならそれ（「樋（とい）」）"""
    m = re.search(r"（([ぁ-ゖー]+)）", main)
    if m:
        return m.group(1)
    base = re.sub(r"（.*?）", "", main)
    return YOMI.get(base) or kana.yomi(base)


def label(main, sub):
    if not sub:
        return main
    return f"{main}（{sub.replace('（', '・').replace('）', '')}）"


def main():
    m = M.munis(["35305"])[0]
    rows = read_rows(m.src_dir / PDF)
    by_main = collections.defaultdict(list)
    for r in rows:
        by_main[re.sub(r"（.*?）", "", r["main"])].append(r)
        by_main[r["main"]].append(r)
    items, seen, unknown = [], set(), []

    def add(name, cat, main, note):
        c = CATS.get(cat)
        if not c:
            unknown.append(f"{name}（{cat}）")
            return
        if (name, c) in seen:
            return
        seen.add((name, c))
        items.append([name, c, yomi_of(main), note])

    for r in rows:
        if r["cat"]:
            add(label(r["main"], r["sub"]), r["cat"], r["main"], r["note"])
            continue
        ref = re.fullmatch(r"「(.+?)」参照", r["note"])
        if not ref:
            raise SystemExit(f"{r['page']}ページ「{r['main']}」：分別区分がなく、「○○」参照でもありません（{r['note']}）")
        target = [t for t in by_main.get(ALIAS.get(ref.group(1), ref.group(1)), []) if t["cat"]]
        if r["sub"]:
            target = [t for t in target if t["sub"] == r["sub"]] or target
        if not target:
            unknown.append(f"{r['page']}ページ「{r['main']}」の見る先「{ref.group(1)}」が表にない（ALIAS に足す）")
            continue
        for t in target:
            note = "「" + ref.group(1) + "」と同じ" + ("。" + t["note"] if t["note"] else "")
            add(label(r["main"], t["sub"] if not r["sub"] else r["sub"]), t["cat"], r["main"], note)
    if unknown:
        raise SystemExit("アプリの区分に当てはまらない行があります（CATS に足す）：" + "、".join(unknown))
    if len(items) < 550:
        raise SystemExit(f"品目が {len(items)} 件しかありません（PDF の形が変わった？）")
    rows_js = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    (m.data_dir / "items.js").write_text(
        f"// 山口県 周防大島町（35305）の品目検索のデータ（{len(items)}件）\n"
        "// 町の「五十音順ごみ分別区分一覧表」（ごみ分別の手引き 23〜42ページ、PDF）から自動で作ったファイルです。\n"
        "// 手で直さず、python gomiappV3.1/tools/munis/35_yamaguchi/35305_suooshima/make_items.py で作り直してください。\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("35305", "items", /*ITEMS-START*/[\n' + ",\n".join(rows_js) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    cnt = collections.Counter(x[1] for x in items)
    print(f"品目 {len(items)}件（表の行 {len(rows)}）→ {m.data_dir / 'items.js'}")
    print("　" + "、".join(f"{k} {v}" for k, v in cnt.most_common()))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
