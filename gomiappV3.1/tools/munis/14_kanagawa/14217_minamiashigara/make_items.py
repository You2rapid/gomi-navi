"""神奈川県 南足柄市（14217）：品目検索のデータ（items.js）を作る。

元：「2026年版 資源とごみの出し方ガイド」（PDF）の「品目別リスト」（11〜18ページ。PDF の7〜11枚目）
    https://www.city.minamiashigara.kanagawa.jp/global-image/units/204135/1-20260227091839.pdf
    → 元データ/14_神奈川県/14217_南足柄市/品目/出し方ガイド.pdf
  南足柄市には品目のオープンデータがない（県のカタログ・BODIK にない。市が案内するアプリ「さんあ～る」は民間のアプリ。2026-12-14）。

読み方：この PDF は文字が図形になっていて（文字として読めない）、ページは見開き（左右に表が1つずつ）。
  ・行は表の行のぬり（白とピンクの交互、高さ15）、列は縦の線（品名・分別区分・備考）。
  ・区分は「分別区分」の列のマーク（丸）の色で決める（COLOR。凡例「分別区分マーク表」の色）。
  ・品名・備考・分別区分の文字は Windows の文字読み取り（OCR。ocr.ps1）で読む。読みまちがいは FIX で直す。
使い方（gomi フォルダで。Windows のみ）：python gomiappV3.1/tools/munis/14_kanagawa/14217_minamiashigara/make_items.py （--rows で読んだ行を見る）
"""
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import pymupdf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "14_神奈川県" / "14217_南足柄市" / "品目" / "出し方ガイド.pdf"
OCR = M.SOURCES / "14_神奈川県" / "14217_南足柄市" / "品目" / "ocr"
PAGES = [6, 7, 8, 9, 10]
TABLES = [(71, 184, 312, 567), (638, 751, 879, 1134)]   # 品名・分別区分・備考の列の左はしと、表の右はし
COLOR = {"#e85298": "もえる", "#f39800": "プラ", "#066eb8": "紙", "#8fc31c": "カン", "#009944": "不燃",
         "#527586": "粗大", "#e83828": "家電", "#764800": "剪定", "#3e3a3a": "×"}
DPI = 300
# OCR が読めなかった品名（PDF の枚目, 表の左はし, 行の上の y）：画像を見て書いた
NAME = {(8, 71, 401): "額", (8, 71, 652): "草", (8, 638, 313): "ござ", (8, 638, 711): "シーツ", (9, 638, 107): "畳",
        (9, 638, 357): "壺", (10, 71, 195): "トレー", (10, 71, 387): "ノート", (10, 71, 755): "ビン", (10, 638, 372): "ベッド",
        (11, 71, 106): "ミシン", (11, 71, 401): "ルーター",
        (7, 638, 696): "温度計", (8, 638, 490): "雑誌", (9, 71, 726): "体温計", (11, 71, 357): "ラップの芯"}
# OCR の読みまちがいの品名（画像を見て直した）
NAMEFIX = {"カセットコンロ体体)": "カセットコンロ(本体)", "カーベット・電気力ーベット": "カーペット・電気カーペット",
           "ガスポンべ": "ガスボンベ", "カセットボンべ": "カセットボンベ", "ガーテンソーラーライト": "ガーデンソーラーライト",
           "ェ気冫月浄機": "空気清浄機", "草刈り機(ェンジン付き)": "草刈り機(エンジン付き)", "グロープ": "グローブ", "こたっ": "こたつ",
           "サーフボード・ボデイボード": "サーフボード・ボディボード", "材木(長さ50(m以上2m以下)": "材木(長さ50cm以上2m以下)",
           "スキ-靴": "スキー靴", "ストープ": "ストーブ", "チェーン(タイヤ用)樹脂製": "チェーン(タイヤ用)(樹脂製)",
           "チェーンソー(工ンジン付き)": "チェーンソー(エンジン付き)", "机(テープルを含む)": "机(テーブルを含む)",
           "電気シェーノヾー": "電気シェーバー", "ノヾソコン(モニターを含む)": "パソコン(モニターを含む)",
           "ビニールシート・プルーシート": "ビニールシート・ブルーシート", "フライバン": "フライパン",
           "方スチック製のスプーン、フォーク(カトラリー": "プラスチック製のスプーン、フォーク(カトラリー)",
           "べッドマットレス(スプリング入)": "ベッドマットレス(スプリング入)", "ホットカーベット": "ホットカーペット",
           "ボリ容器・ボリタンク": "ポリ容器・ポリタンク", "ボリ容器・ポリタンク": "ポリ容器・ポリタンク",
           "物干し台にンクリート部分除く)": "物干し台(コンクリート部分除く)", "LANケープル": "LANケーブル", "ー輪車": "一輪車",
           "工アコン": "エアコン", "工コトレー": "エコトレー", "電気力ーペット": "電気カーペット",
           "充電式電池にカド電池、ニッケル水素電池、リチウムイオン電池)": "充電式電池(ニカド電池、ニッケル水素電池、リチウムイオン電池)"}
SUBS = ["可燃", "不燃", "金物類", "プラスチック類", "セトモノ類", "小型家電類", "蛍光管類", "スプレー缶類", "乾電池", "廃食用油",
        "紙製容器包装", "飲料用紙パック", "布類", "雑誌類", "新聞類", "ダンボール類", "カン類", "ビン・ガラス類", "プラスチック製容器包装",
        "ペットボトル", "燃えるごみ"]
# OCR の読みまちがい（よく出るもの）
FIX = [("ー一", "ー"), ("一ー", "ー")]


def hexc(f):
    return "#%02x%02x%02x" % tuple(round(x * 255) for x in f[:3])


def ocr_pages(doc):
    OCR.mkdir(parents=True, exist_ok=True)
    paths = []
    for i in PAGES:
        f = OCR / f"p{i:02d}.png"
        if not (OCR / f"p{i:02d}.png.tsv").exists():
            doc[i].get_pixmap(dpi=DPI).save(f)
            paths.append(str(f))
    if paths:
        for f in paths:   # 1枚ずつ（-File では -Paths に2つ以上わたせないことがある）
            subprocess.run(["powershell", "-ExecutionPolicy", "Bypass", "-File", str(HERE / "ocr.ps1"), "-Paths", f], check=True)
        for f in paths:
            Path(f).unlink()


def words(i):
    s = DPI / 72
    out = []
    for ln in open(OCR / f"p{i:02d}.png.tsv", encoding="utf-8-sig"):
        f = ln.rstrip("\n").split("\t")
        if len(f) >= 6:
            x, y, w, h = (int(v) / s for v in f[1:5])
            out.append((y + h / 2, x, f[5], x + w / 2))
    return out


def join(ws):
    s, prev = "", ""
    for w in sorted(ws, key=lambda q: q[1]):
        t = w[2]
        if prev[-1:].isascii() and prev[-1:].isalnum() and t[:1].isascii() and t[:1].isalnum():
            s += " "
        s += t
        prev = t
    for a, b in FIX:
        s = s.replace(a, b)
    return s


def read_rows():
    doc = pymupdf.open(SRC)
    ocr_pages(doc)
    rows = []
    for i in PAGES:
        page = doc[i]
        ws = words(i)
        bands, icons = [], []
        for g in page.get_drawings():
            r, f = g["rect"], g.get("fill")
            if f and 13 < r.height < 17 and r.width > 400 and hexc(f) in ("#ffffff", "#f9e6ef"):   # 行のぬり（白とピンク）
                bands.append(r)
            elif f and 7 < r.width < 13 and 7 < r.height < 13 and hexc(f) in COLOR:
                icons.append(((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2, COLOR[hexc(f)]))
        for x0, x1, x2, x3 in TABLES:
            mine = sorted({(round(b.y0, 1), round(b.y1, 1)) for b in bands if abs(b.x0 - x0) < 2 and abs(b.x1 - x3) < 2})
            for y0, y1 in mine:
                cell = [[w for w in ws if a <= w[3] < b and y0 < w[0] < y1] for a, b in ((x0, x1), (x1, x2), (x2, x3))]
                cats = [c for ix, iy, c in sorted(icons) if x1 <= ix < x1 + 25 and y0 < iy < y1]
                name, ctext, note = (join(c) for c in cell)
                name = NAME.get((i + 1, x0, round(y0)), name)
                if not name and not cats and not note:
                    continue
                if not cats and rows and rows[-1]["p"] == i + 1 and abs(rows[-1]["y1"] - y0) < 2:
                    # 2行の品目（同じ色のぬりが2つ）：上の行につなぐ
                    rows[-1]["n"] += name; rows[-1]["ct"] += ctext; rows[-1]["d"] += note; rows[-1]["y1"] = y1
                    continue
                if len(cats) != 1:
                    raise SystemExit(f"PDF {i + 1}枚目 y={y0}「{name}」：区分のマークが {cats}")
                rows.append({"p": i + 1, "x": x0, "y": y0, "y1": y1, "n": name, "c": cats[0], "ct": ctext, "d": note})
    return rows


def sub_of(ct):
    """分別区分の列の（　）の中（もえないごみ（金物類）など）"""
    import difflib
    m = re.search(r"[（(]([^)）]{2,})[)）]?$", unicodedata.normalize("NFKC", ct))
    if not m:
        return ""
    hit = difflib.get_close_matches(m[1], SUBS, n=1, cutoff=0.5)
    return hit[0] if hit else ""


def fix_note(d):
    d = unicodedata.normalize("NFKC", d)
    d = re.sub(r"(\d)\s*\(m", r"\1cm", d).replace("1 m", "1m").replace("」BRC", "JBRC").replace("取リ", "取り")
    # 文の中の区分のマーク（丸）は OCR で 0・6・・ などになる。マークのあとの（区分）は「区分」にする
    d = re.sub(r"[06６・の朝]?\(([^()\d]{1,15})\)(?=へ|にも|で出)", r"「\1」", d)
    d = d.replace("(乾電池へ)", "「乾電池」へ")
    d = re.sub(r"[06６]\(([^()\d]{1,15})\)$", r"「\1」へ", d)
    d = re.sub(r"(」へ|ください|できます|ません|扱い)(?=[^\s。、）」])", r"\1。", d)
    return d


def clean(s):
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）")
    return re.sub(r"\s+", "", s)


def items():
    out, seen = [], set()
    for r in read_rows():
        name = clean(NAMEFIX.get(r["n"], r["n"]))
        sub = sub_of(r["ct"]) if r["c"] != "もえる" else ""
        note = clean(fix_note(r["d"]))
        if sub:
            note = f"{sub}。{note}" if note else sub
        if note and note[-1] not in "。）」":
            note += "。"
        if not name:
            raise SystemExit(f"PDF {r['p']}枚目 y={r['y']}：品名が読めません")
        if (name, r["c"]) in seen:
            continue
        seen.add((name, r["c"]))
        y = kana.yomi(re.split(r"（", name)[0] or name).replace(" ", "")
        out.append([name, r["c"], y, note] if note else [name, r["c"], y])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--rows" in sys.argv:
        for r in read_rows():
            print(r["p"], r["c"], "|", r["n"], "|", r["ct"], "|", r["d"])
        sys.exit()
    m = M.munis(["14217"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 南足柄市（14217）の品目検索のデータ（{len(out)}件）\n"
        "// 南足柄市の「資源とごみの出し方ガイド」の品目別リストから（文字読み取り）。tools/munis/14_kanagawa/14217_minamiashigara/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14217", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
