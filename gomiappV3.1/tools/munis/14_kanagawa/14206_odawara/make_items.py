"""神奈川県 小田原市（14206）：品目検索のデータ（items.js）を作る。

元：「ごみと資源の分け方・出し方ガイド」（令和8年5月の版）の「ごみと資源の分け方リスト」（14〜23ページ）
    https://www.city.odawara.kanagawa.jp/field/envi/refuse/segregate/gomi_bunbetu.html の「Ｐ14～23 ごみと資源の分け方リスト」
    → 元データ/14_神奈川県/14206_小田原市/分別の冊子/分け方リスト_P14-23.pdf（文字で読める。列：頭文字・品名・分類区分・備考）
  小田原市には品目のオープンデータがない（県のカタログ・BODIK にない。市の「ごみサク」はデータの公開なし。2026-12-09）。

読み方：1文字ずつの位置で列を分ける（品名 x<200・分類区分 200〜336・備考 336〜）。品名のある行から次の品名の行の前までを1品目にする。
  分類区分の頭の丸数字（①〜⑨・×）がアプリの区分。「②紙・布類（その他紙）」などのかっこの中は注意の頭に書く。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14206_odawara/make_items.py （--rows で読んだ行を見る）
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "14_神奈川県" / "14206_小田原市" / "分別の冊子" / "分け方リスト_P14-23.pdf"
# PDF の文字の重なり（プラマークの絵の上の文字など）で崩れたところを直す
NAMEFIX = {"カメラビデオカメラを含む）": "カメラ（ビデオカメラを含む）"}
NOTEFIX = [("表。示", "表示"), ("トレー類。表示のあるもの", "トレー類（プラマークの表示のあるもの）"), ("、。", "、"), ("は。市内", "は、市内"),
           ("燃。せない", "燃せない"), ("を。出す", "を出す"), ("。レーだけでなく", "。トレーだけでなく"), ("2026,4~", "2026年4月から"),
           ("ど、。がついているもの", "ど、ペットボトルの識別表示がついているもの")]
CAT = {"①": "もえる", "②": "紙布", "③": "ペット", "④": "プラ", "⑤": "かん", "⑥": "びん", "⑦": "もえない", "⑧": "スプレー", "⑨": "粗大", "×": "×"}
def seps(page):
    """表の横の罫線 → (行の境目の y, 品名・分類区分・備考の列の左の x)。左右のページで表の位置がちがう"""
    segs = []
    for dr in page.get_drawings():
        for it in dr["items"]:
            if it[0] == "l" and abs(it[1].y - it[2].y) < 0.5 and 80 < abs(it[1].x - it[2].x) < 250:
                segs.append((round(min(it[1].x, it[2].x)), round(max(it[1].x, it[2].x)), round(it[1].y, 1)))
    xs = sorted({(a, b) for a, b, _ in segs}, key=lambda q: q[0])
    name = xs[0]
    cat = next(b for a, b in xs if a == name[1])
    cols = (name[0], name[1], cat, next(b for a, b in xs if a == cat))
    return sorted({y for a, b, y in segs if a == name[0]}), cols


def read_rows():
    """罫線で行を、文字の位置で列（品名・分類区分・備考）を分ける。PDF の1行（line）ずつ、その中の文字を列に分ける"""
    doc = pymupdf.open(SRC)
    out = []
    for i, page in enumerate(doc):
        ys, (NAME_X, CAT_X, NOTE_X, RIGHT) = seps(page)
        cells = {}
        for b in page.get_text("rawdict")["blocks"]:
            for ln in b.get("lines", []):
                parts = ["", "", ""]
                cy = None
                for sp in ln["spans"]:
                    for ch in sp["chars"]:
                        x0, y0, x1, y1 = ch["bbox"]
                        if x0 < NAME_X - 2 or x0 > RIGHT - 2:  # 表の外（頭文字の見出し・ページの端の「あいう…」）
                            continue
                        cy = (y0 + y1) / 2
                        parts[0 if x0 < CAT_X else 1 if x0 < NOTE_X else 2] += ch["c"]
                if cy is None:
                    continue
                r = next((k for k, (t, u) in enumerate(zip(ys, ys[1:])) if t < cy < u), None)
                if r is None:
                    continue
                for c, t in enumerate(parts):
                    if t.strip():
                        cells.setdefault((r, c), []).append((round(ln["bbox"][1]), ln["bbox"][0], t))
        for r in sorted({k[0] for k in cells}):
            get = lambda c: [t for _, _, t in sorted(cells.get((r, c), []))]
            n = "".join(get(0)).strip()
            if not n or n in ("品名",) or re.fullmatch(r"品\s*名", n):
                continue
            out.append({"p": i + 14, "n": n, "c": "".join(get(1)), "d": "\n".join(get(2))})
    return out


def clean(s):
    """丸数字（区分の番号）はとってから NFKC（NFKC だと「⑨」が「9」になる）"""
    s = unicodedata.normalize("NFKC", re.sub(r"[①-⑨]", "", s).replace("ℓ", "L"))
    s = re.sub(r"\s+", " ", s).strip()
    return s.replace("(", "（").replace(")", "）")


def items():
    out = []
    for r in read_rows():
        name = clean(r["n"]).replace(" ", "")
        name = NAMEFIX.get(name, name)
        cat = re.sub(r"\s+", " ", r["c"])
        m = re.search(r"[①-⑨×]", cat)
        if not m:
            raise SystemExit(f"{r['p']}ページ「{name}」：分類区分が読めません（{cat}）")
        app = CAT[m[0]]
        rest = cat[m.end():]
        d = r["d"]
        t = re.search(r"[（「]\s*$", rest)  # 備考の頭の「（」「「」が分類区分の列にはみ出したもの
        if t:
            d = t[0].strip() + d
            rest = rest[:t.start()]
        head = ""
        paren = re.search(r"（(.+?)）", clean(rest))
        if paren and app in ("紙布", "粗大"):
            head = paren[1] + "。"
        if "表示のあるもの" in cat:
            head = "プラマークの表示のあるもの。"
        notes = [clean(x) for x in d.split("\n") if clean(x)]
        note = "".join(x if x[-1] in "。）」" else x + "。" for x in notes)
        note = re.sub(r"\d+頁(?:・\d+頁)*を参照してください。?", "", head + note)
        note = re.sub(r"[①-⑨]", "", note).replace("　", "。").replace("。。", "。")
        for a, b in NOTEFIX:
            note = note.replace(a, b)
        y = kana.yomi(re.split(r"[（(]", name)[0] or name).replace(" ", "")
        out.append([name, app, y, note] if note else [name, app, y])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--rows" in sys.argv:
        for r in read_rows():
            print(r["p"], r["n"], "|", r["c"], "|", r["d"].replace("\n", " / "))
        sys.exit()
    m = M.munis(["14206"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 小田原市（14206）の品目検索のデータ（{len(out)}件）\n"
        "// 小田原市の「ごみと資源の分け方・出し方ガイド」の「ごみと資源の分け方リスト」（14〜23ページ）から。"
        "tools/munis/14_kanagawa/14206_odawara/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14206", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
