"""神奈川県 横須賀市（14201）：品目検索のデータ（items.js）を作る。

元：冊子「ごみと資源物の分け方・出し方」（令和8年度一部更新）の「お問い合わせの多い品目」（22〜29ページ。列：品名・区分・出し方・注意。1ページに2列）
    https://www.city.yokosuka.kanagawa.jp/4150/kurashi/bunbetsupanfu.html の「日本語版」PDF
    → 元データ/14_神奈川県/14201_横須賀市/分別の冊子/pamphlet2026_1.pdf
  横須賀市には品目のオープンデータがない（市のオープンデータカタログ（BODIK）にごみの分別のデータはない。
  市のサイトの「ごみ分別検索」は1品目ずつ調べる仕組みで、データの公開はない。2026-12-05）。

  ・PDF の文字の位置で列を分ける（見出し「品名」「区分」「出し方・注意」の位置から。左右のページで位置がちがう）。
    行は「区分」の列の区分の文字（燃せる・不燃・プラ資源…）の高さ。品名・出し方・注意の文字は、同じ列のいちばん近い行に入れる。
  ・出し方・注意の【燃】【不】【プ】【缶】【粗】【破】【小】【資】は、冊子のとおり区分の略（燃せるごみ…）。そのまま書く。
使い方：python gomiappV3.1/tools/munis/14_kanagawa/14201_yokosuka/make_items.py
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

SRC = M.SOURCES / "14_神奈川県" / "14201_横須賀市" / "分別の冊子" / "pamphlet2026_1.pdf"
PAGES = range(21, 29)      # 22〜29ページ（0から数える）
# 冊子の区分 → (アプリの区分, 注意の頭)
CAT = {"燃せる": ("燃せる", ""), "不燃": ("不燃", ""), "プラ資源": ("プラ", ""), "缶びん": ("缶", ""),
       "粗大": ("粗大", ""), "破砕": ("粗大", "破砕できないごみ（有料）。"), "資源回収": ("集団", ""),
       "小型家電": ("小型", ""), "その他": ("他", ""), "×": ("×", "")}
HEAD = ("品名", "区分", "出し方・注意")


def spans_of(page):
    out = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            for s in ln["spans"]:
                t = s["text"].strip()
                if t and s["color"] != 0xffffff:          # 白い字は「あ」「い」…の見出し
                    x0, y0, x1, y1 = s["bbox"]
                    out.append({"x": x0, "y": (y0 + y1) / 2, "t": t})
    return out


def hlines(page):
    """横の罫線 [(y, x0, x1)]"""
    out = []
    for dr in page.get_drawings():
        for it in dr["items"]:
            if it[0] == "l" and abs(it[1].y - it[2].y) < 0.5 and abs(it[1].x - it[2].x) > 40:
                out.append((round(it[1].y, 1), min(it[1].x, it[2].x), max(it[1].x, it[2].x)))
            elif it[0] == "re" and it[1].height < 1.5 and it[1].width > 40:
                out.append((round(it[1].y0, 1), it[1].x0, it[1].x1))
    return out


def two(xs):
    """見出しの x（少しずれたものもある）→ 左の列・右の列の2つ"""
    xs = sorted(xs)
    left = [x for x in xs if x < xs[0] + 30]
    right = [x for x in xs if x >= xs[0] + 30]
    return min(left), min(right)


def norm(s):
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）")
    return re.sub(r"\s+", " ", s).strip()


def items():
    doc = pymupdf.open(SRC)
    out = []
    for pi in PAGES:
        sp = spans_of(doc[pi])
        hd = [s for s in sp if s["t"] in HEAD]
        if {s["t"] for s in hd} != set(HEAD):
            raise SystemExit(f"{pi + 1}ページの表の見出しが見つかりません")
        top = min(s["y"] for s in hd) - 20
        nx, cx, ox = (two([s["x"] for s in hd if s["t"] == h]) for h in HEAD)
        for col in range(2):
            a, b, c = nx[col] - 45, cx[col] - 12, ox[col] - 24
            e = nx[1] - 45 if col == 0 else 545      # 右の端の縦の見出し（「集団資源回収」…）は入れない
            body = [s for s in sp if s["y"] > top and a <= s["x"] < e and s["t"] not in HEAD]
            anchors = sorted({round(s["y"], 1) for s in body if b <= s["x"] < c and s["t"] in CAT})
            # 行の境目：品名の列の横の罫線。区分の文字がある帯を1行にする
            ys = sorted({y for y, x0, x1 in hlines(doc[pi]) if x0 <= a + 50 <= x1})
            rows = []
            for y in anchors:
                lo = max([v for v in ys if v < y], default=None)
                hi = min([v for v in ys if v > y], default=None)
                if lo is None or hi is None:
                    raise SystemExit(f"{pi + 1}ページ y={y} の行の罫線が見つかりません")
                rows.append({"y": y, "lo": lo, "hi": hi, "n": [], "c": [], "p": []})
            for s in sorted(body, key=lambda s: (s["y"], s["x"])):
                r = next((r for r in rows if r["lo"] < s["y"] < r["hi"]), None)
                if r is None:
                    continue
                if s["x"] < b:
                    r["n"].append(s["t"])
                elif s["x"] < c and s["t"] in CAT and not r["c"]:
                    r["c"].append(s["t"])
                else:
                    r["p"].append(s["t"])
            for r in rows:
                name = norm("".join(r["n"]))
                if not name:
                    raise SystemExit(f"{pi + 1}ページ y={r['y']} の品名がありません：{r}")
                app, head = CAT[r["c"][0]]
                note = head + norm("".join(r["p"]))
                y = kana.yomi(re.split(r"[（(]", name)[0] or name).replace(" ", "")
                out.append([name, app, y, note] if note else [name, app, y])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["14201"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 横須賀市（14201）の品目検索のデータ（{len(out)}件）\n"
        "// 横須賀市の冊子「ごみと資源物の分け方・出し方」（令和8年度一部更新）の「お問い合わせの多い品目」。tools/munis/14_kanagawa/14201_yokosuka/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14201", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
