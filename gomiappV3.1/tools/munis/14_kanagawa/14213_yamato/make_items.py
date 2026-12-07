"""神奈川県 大和市（14213）：品目検索のデータ（items.js）を作る。

元：冊子「家庭の資源とごみの分け方・出し方」2025・2026年度版の「ごみの分別品目一覧表」（23〜36ページ。列：品目・分類・出し方のポイント）
    https://www.city.yamato.lg.jp/gyosei/kurashi/gomi_recycle/shigen_recycle/11501.html の
    「22～32ページ」（2025pamph03.pdf）と「33ページ～裏表紙」（2025pamph04.pdf）
    → 元データ/14_神奈川県/14213_大和市/分別の冊子/
  大和市には品目のオープンデータがない（市のサイトにも県のカタログにもない。市の「ごみカレンダーアプリ」の分別検索はデータの公開なし。2026-12-07）。

この PDF は**ページ全体が1枚の画像**（文字がない）なので、Windows の文字読み取り（OCR）で読む（杉並区・豊島区と同じ形）。
  1. ページの画像（300dpi・2551×3579）を取り出して ocr.ps1 で読む → 分別の冊子/ocr/pNN.png.tsv（NN はページ）
     品目のマスが空になった行は、マスだけを2倍にして読みなおす → ocr/cells/n_NN_II.png.tsv
     （作りなおすときは --ocr。Windows のみ）
  2. 表の罫線（濃い横線）で行を、決まった位置（x 313・877・1116・2339）で列を分ける。
  3. 区分は「分類」の文字（可燃・不燃・粗大・資源(A)・資源(B)・資源(容器包装プラ)・資源(小型家電)…）で決める。
     OCR が「不燃」「×」を読めないことがあるので、文字がないときは行の色で決める（冊子の行の色：水色＝不燃、うす紫＝×）。
  4. OCR の読みまちがいは FIX・NOTEFIX で直す。それでも読めなかった品名は、画像を見て NAME に書いた（ページと行の番号）。
  「資源」だけで「○○の項目を参照」とある行（菓子の包装など）は、指す先の品目（包装・容器・食用油・スプレー缶）の区分にする。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14213_yamato/make_items.py （--ocr で OCR からやり直す）
"""
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

HERE = Path(__file__).resolve().parent
SRCDIR = M.SOURCES / "14_神奈川県" / "14213_大和市" / "分別の冊子"
OCR = SRCDIR / "ocr"
PAGES = [("2025pamph03.pdf", i, 22 + i) for i in range(1, 11)] + [("2025pamph04.pdf", i, 33 + i) for i in range(0, 4)]
COLS = [313, 877, 1116, 2339]
# 行の色（分類のマスの、文字でないところの色。8 ずつに丸めたもの）→ 文字が読めないときの区分
ROWCOLOR = {(232, 240, 248): "不燃", (208, 208, 232): "×", (248, 240, 240): "可燃", (224, 208, 184): "粗大"}
# 冊子の分類 → (アプリの区分, 注意の頭)
CAT = {"可燃": ("可燃", ""), "不燃": ("不燃", ""), "粗大": ("粗大", ""),
       "資源(A)": ("A資源", ""), "資源(B)": ("B資源", ""), "資源(容器包装プラ)": ("プラ", ""),
       "資源(小型家電)": ("小型", ""), "×": ("×", ""), "粗大(資源(B))": ("粗大", "")}

# 画像を見て読んだ品名（OCR で読めなかったもの）：(ページ, 行) → 品名
NAME = {(23, 9): "厚紙", (27, 22): "ござ", (29, 25): "スーツ", (30, 38): "畳", (31, 9): "杖", (31, 10): "机", (32, 25): "人形",
        (32, 38): "ノート", (33, 39): "封筒", (34, 42): "ホース", (35, 25): "ミシン", (25, 3): "菓子箱（金属製）", (26, 17): "空気清浄機",
        (28, 4): "雑誌", (31, 33): "電気製品", (32, 31): "寝袋", (34, 46): "ボール（ゴム・プラスチック製）", (36, 21): "ラティス",
        (33, 24): "ビーチパラソル", (34, 22): "ベビーバス", (36, 10): "洋裁用のボディ", (32, 43): "バインダー", (27, 37): "ゴルフバッグ",
        (31, 19): "ティッシュペーパーの箱", (32, 16): "苗ポット", (35, 46): "物干し台（コンクリート台を除く）", (29, 39): "ステンドグラス",
        (29, 48): "スピーカー", (30, 14): "剪定枝", (32, 40): "ハードディスクドライブ", (36, 35): "レンジパネル", (36, 4): "床掃除用ワイパー",
        (33, 2): "パソコン・パソコンモニター", (33, 4): "パチンコ台", (32, 50): "はしご", (30, 41): "タッパー",
        (24, 15): "MD・MOディスク（ケース含む）", (24, 16): "MD・MOディスクの包装フィルム", (23, 6): "アコーディオンカーテン",
        (23, 1): "ICレコーダー"}
# 画像を見て書いた注意（OCR では読めないマーク・記号があるもの）
NOTE = {(28, 2): "紙マークがあるものは、紙製容器包装へ。紙パックマークがあるものは、紙パックへ。",
        (31, 2): "食品・化粧品等のチューブで、プラマークがあれば容器包装プラへ。プラマークがないものや、プラマークがあっても汚れているものは、燃やせるごみへ。",
        (36, 21): "90×180cmは1枚500円、90×90cmは2枚500円。小さくして有料袋に入れば燃やせるごみへ。",
        (35, 43): "分解しておく。大型（床面積3.3㎡まで）は、1,000円。1帖1.65㎡までは500円。",
        (28, 30): "電動アシスト自転車は「電動アシスト自転車」の欄を参照。",
        (35, 47): "「電池類」の欄のとおり（出し方は冊子 P.6）。",
        (31, 33): "使用済小型家電の対象品以外のもの（使用済小型家電は冊子 P.15）。"}
# OCR の読みまちがい（品名。順に置きかえる）
FIX = [("ノヾ", "バ"), ("/ヾ", "バ"), ("セロ八ン", "セロハン"), ("八ン", "ハン"), ("工アコン", "エアコン"), ("アダブター", "アダプター"),
       ("ボンべ", "ボンベ"), ("ポンべ", "ボンベ"), ("プロバン", "プロパン"), ("びよう", "びょう"), ("プロック", "ブロック"),
       ("フライバン", "フライパン"), ("バケッ", "バケツ"), ("ワイシャッ", "ワイシャツ"), ("メー丿レ", "メール"), ("ペーバー", "ペーパー"),
       ("天ぶら", "天ぷら"), ("べッド", "ベッド"), ("マジックベン", "マジックペン"), ("ビルケース", "ビールケース"), ("ビルびん", "ビールびん"),
       ("菓子粨", "菓子箱"), ("にンビニ", "（コンビニ"), ("ベビカー", "ベビーカー"), ("つつばり", "つっぱり"), ("ティスク", "ディスク"),
       ("カーベット", "カーペット"), ("サーフホード", "サーフボード"), ("ワコン", "ワゴン"), ("かつば", "かっぱ"), ("こたっ", "こたつ"),
       ("びっ", "びつ"), ("おむっ", "おむつ"), ("クレョン", "クレヨン"), ("紙バック", "紙パック"), ("2ロ", "2口"), ("3ロ", "3口"),
       ("注ぎロ", "注ぎ口"), ("蛇ロ", "蛇口"), ("]", "1")]
# OCR の読みまちがい（注意。順に置きかえる）
NOTEFIX = [("谷0", "0"), ("谷", ""), ("0046-", "046-"), ("0046ー", "046ー"), ("雑誌・本。その他", "雑誌・本・その他"), ("を夫", "を参照"), ("I,OOO", "1,000"), ("],", "1,"), ("]", "1"),
           ("402の袋", "40ℓの袋"), ("40の袋", "40ℓの袋"), ("404分", "40ℓ分"), ("402分", "40ℓ分"), ("ツ分", "ℓ分"), ("宅分", "ℓ分"),
           ("は2分", "は20ℓ分"), ("は20分", "は20ℓ分"), ("は40分", "は40ℓ分"), ("40分の", "40ℓ分の"), ("^4分の", "40ℓ分の"),
           ("IO", "10"), ("1O", "10"), ("10師", "10cm"), ("ニ輪車", "二輪車"), ("ポンべ", "ボンベ"), ("ボンべ", "ボンベ"),
           ("・般", "一般"), ("ー斗缶", "一斗缶"), ("コルフ", "ゴルフ"), ("ホックス", "ボックス"), ("ノ\\ンガー", "ハンガー"), ("べッド", "ベッド"),
           ("へルメット", "ヘルメット"), ("工アコン", "エアコン"), ("紙バック", "紙パック"), ("@", "紙マーク"), ("にのページ)", "(このページ)")]


def nfkc(s):
    return unicodedata.normalize("NFKC", s)


def words(tsv):
    """OCR の TSV → [(y中心, x, 文字, 高さ, x中心, y下)]"""
    out = []
    for ln in open(tsv, encoding="utf-8-sig"):
        f = ln.rstrip("\n").split("\t")
        if len(f) >= 6:
            x, y, w, h = map(int, f[1:5])
            out.append((y + h / 2, x, f[5], h, x + w / 2, y + h))
    return out


def join(ws):
    """1つのマスの文字を、行ごと・左から順につなぐ。「、」「。」など小さい字は、下の端が近い行に入れる"""
    big = sorted(w for w in ws if w[3] >= 20)
    lines = []
    for w in big:
        if lines and abs(w[0] - np.mean([q[0] for q in lines[-1]])) < 16:
            lines[-1].append(w)
        else:
            lines.append([w])
    for w in ws:
        if w[3] < 20:
            if lines:
                min(lines, key=lambda L: abs(max(q[5] for q in L) - w[5])).append(w)
            else:
                lines.append([w])
    s, prev = "", ""
    for L in lines:
        for w in sorted(L, key=lambda q: q[1]):
            t = w[2]
            if prev[-1:].isascii() and prev[-1:].isalnum() and t[:1].isascii() and t[:1].isalnum():
                s += " "
            s += t
            prev = t
    return s


def image(n):
    return OCR / f"p{n}.png"


def grid(n):
    """ページの画像 → 表の行 [(i, y0, y1)] と色の画像"""
    pm = pymupdf.Pixmap(str(image(n)))
    rgb = np.frombuffer(pm.samples, dtype=np.uint8).reshape(pm.height, pm.width, pm.n)[:, :, :3]
    dark = rgb.astype(int).sum(axis=2) < 330
    ys, gs = np.where(dark[:, 320:2330].mean(axis=1) > 0.9)[0], []
    for y in ys:
        if gs and y - gs[-1][-1] <= 3:
            gs[-1].append(y)
        else:
            gs.append([y])
    ys = [int(sum(g) / len(g)) for g in gs]
    rows = [(i, y0, y1) for i, (y0, y1) in enumerate(zip(ys, ys[1:]))
            if y1 - y0 > 20 and dark[y0 + 4:y1 - 4, COLS[1]].mean() > 0.9]
    return rows, rgb


def ocr_all():
    """ページの画像を取り出して ocr.ps1 で読む（Windows のみ）。品目のマスが空の行は、マスを2倍にして読みなおす"""
    OCR.mkdir(parents=True, exist_ok=True)
    for f, i, n in PAGES:
        doc = pymupdf.open(SRCDIR / f)
        pymupdf.Pixmap(doc, doc[i].get_images()[0][0]).save(image(n))
    ps = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HERE / "ocr.ps1"), "-Paths"]
    for _, _, n in PAGES:
        subprocess.run(ps + [str(image(n).resolve())], check=True)
    cells = OCR / "cells"
    cells.mkdir(exist_ok=True)
    todo = []
    for _, _, n in PAGES:
        rows, _ = grid(n)
        ws = words(str(image(n)) + ".tsv")
        src = pymupdf.open(image(n))
        for i, y0, y1 in rows:
            head = nfkc(join([w for w in ws if y0 < w[0] < y1 and COLS[2] < w[4] < COLS[3]])).replace(" ", "")
            if not head.startswith("出し方のポイント") and not [w for w in ws if y0 < w[0] < y1 and COLS[0] < w[4] < COLS[1]]:
                p = cells / f"n_{n}_{i:02d}.png"
                k = src[0].rect.width / pymupdf.Pixmap(str(image(n))).width      # 画像の点 → ページの座標
                src[0].get_pixmap(matrix=pymupdf.Matrix(2 / k, 2 / k), clip=pymupdf.Rect(COLS[0] + 3, y0 + 3, COLS[1] - 3, y1 - 3) * k).save(p)
                todo.append(str(p.resolve()))
    for p in todo:
        subprocess.run(ps + [p], check=True)


def read_rows():
    out = []
    for _, _, n in PAGES:
        rows, rgb = grid(n)
        ws = words(str(image(n)) + ".tsv")
        for i, y0, y1 in rows:
            cell = [join([w for w in ws if y0 < w[0] < y1 and COLS[c] < w[4] < COLS[c + 1]]) for c in range(3)]
            if nfkc(cell[2]).replace(" ", "").startswith("出し方のポイント"):       # 見出しの行
                continue
            px = rgb[y0 + 5:y1 - 4, COLS[1] + 5:COLS[2] - 6].reshape(-1, 3).astype(int)
            px = px[px.sum(axis=1) > 600]
            bg = tuple(int(v) // 8 * 8 for v in np.median(px, axis=0)) if len(px) else None
            name = cell[0]
            if not name and (OCR / "cells" / f"n_{n}_{i:02d}.png.tsv").exists():
                name = join([(y / 2, x / 2, t, h / 2, xc / 2, yb / 2) for y, x, t, h, xc, yb in words(OCR / "cells" / f"n_{n}_{i:02d}.png.tsv")])
            out.append({"p": n, "i": i, "n": NAME.get((n, i)) or name, "c": nfkc(cell[1]).replace(" ", ""), "d": cell[2], "bg": bg})
    return out


def fix_name(s):
    s = nfkc(s).replace(" ", "")
    for a, b in FIX:
        s = s.replace(a, b)
    s = re.sub(r"^ー(?=[輪斗])", "一", s)
    s = re.sub(r"(?<=\d)\s+(?=\d)", "", s)
    return s.replace("(", "（").replace(")", "）")


def fix_note(s):
    s = nfkc(s)
    s = re.sub(r"(?<=\d) (?=\d)", "", s)
    s = re.sub(r"\s+", "", s)
    for a, b in NOTEFIX:
        s = re.sub(a, b, s) if a.startswith("^") else s.replace(a, b)
    while re.search(r"(?<=[\d,])O|O(?=[\d,]|cm|V)", s):
        s = re.sub(r"(?<=[\d,])O|O(?=[\d,]|cm|V)", "0", s)
    s = re.sub(r"(?<=\d)ー(?=\d)", "-", s)
    # 「を参照」の「照」が読めず、うしろにごみの字が付いたもの（「を参ー′ノ昭。」「を参照:ラ。」など）
    s = re.sub(r"を[参:イ][^。「」()]{0,10}$", "を参照。", s)
    # 冊子のページの参照（「（P.21）」など。OCR で読みちがえやすく、アプリでは使わない）はのぞく
    # （OCR では「(P」が「()」になることが多い）
    s = re.sub(r"\((?:\)|このページ|[PR巳])[.,ー]?\(?\d{0,2}[)D]?\)?", "", s)
    s = re.sub(r"(?<=[^\d])[い、0′ノハ:;ラ]{2,}。?$", "。", s)
    s = re.sub(r"([。、])を参照。?", r"\1", s)
    s = s.replace("。。", "。")
    s = s.replace("()", "").replace("項目を", "欄を").replace("」の項目", "」の欄").replace("」参照", "」の欄を参照")
    s = re.sub(r"P\.(\d+)", r"冊子 P.\1", s)
    # プラマーク（OCR では「2」「色」「・」などになるか、消える）
    s = re.sub(r"容器包装プラへ。[・2色由巳]*(が|の)ない", r"容器包装プラへ。プラマーク\1ない", s)
    s = re.sub(r"^[。・]?[2色]?があれば、?容器包装プラへ", "プラマークがあれば、容器包装プラへ", s)
    s = re.sub(r"プラスチックで2があれば", "プラスチックでプラマークがあれば", s)
    s = re.sub(r"[、。]2がないもの", "。プラマークがないもの", s)
    s = s.replace("色がないものやがあっても", "プラマークがないものや、プラマークがあっても")
    s = s.replace("プラマークがないものやがあっても", "プラマークがないものや、プラマークがあっても")
    s = re.sub(r"」(の欄)?(を)?参[^。「」()]{0,8}。?$", "」の欄を参照。", s)
    s = re.sub(r"の欄を。?$", "の欄を参照。", s)
    s = s.replace("つつばる", "つっぱる").replace("回収ボックス参照)へ", "回収ボックスへ")
    s = re.sub(r"^。", "", s)
    s = re.sub(r"紙製容器包装へ。がない", "紙製容器包装へ。紙マークがない", s)
    s = s.replace("(", "（").replace(")", "）")
    if s and s[-1] not in "。）」":
        s += "。"
    return s


def items():
    rows = read_rows()
    out, refs = [], []
    for r in rows:
        name, cat, note = fix_name(r["n"]), r["c"], NOTE.get((r["p"], r["i"])) or fix_note(r["d"])
        if not name:
            raise SystemExit(f"{r['p']}ページ {r['i']}行：品名が読めません（NAME に書く）")
        if not cat:
            cat = ROWCOLOR.get(r["bg"])
            if not cat:
                raise SystemExit(f"{r['p']}ページ {r['i']}行 {name}：分類が読めず、行の色 {r['bg']} も分かりません")
        y = kana.yomi(re.split(r"[（(]", name)[0] or name).replace(" ", "")
        if cat == "資源":
            m = re.search(r"「(.+?)」の欄", note)
            if m:
                refs.append((name, m[1], y))
                continue
            if name == "食用油":
                out.append([name, "他", y, note])
                continue
            raise SystemExit(f"{r['p']}ページ {r['i']}行 {name}：「資源」の行の行き先が分かりません：{note}")
        parts = {"可燃不燃": ["可燃", "不燃"], "資源可燃": None, "資源(容器包装プラ)": ["資源(容器包装プラ)"]}.get(cat, [cat])
        if parts is None:       # 包装・容器（プラスチック・紙製）：プラマーク → 容器包装プラ、紙マーク → 紙製容器包装（B資源）、どちらもない → 可燃
            for app, head in (("プラ", "プラマークのあるもの。"), ("B資源", "紙マークのあるもの（紙製容器包装）。"), ("可燃", "マークのないもの・汚れているもの。")):
                out.append([name, app, y, head + note])
            continue
        for c in parts:
            if c not in CAT:
                raise SystemExit(f"{r['p']}ページ {r['i']}行 {name}：分類が分かりません：{c}")
            app, head = CAT[c]
            n = head + note
            out.append([name, app, y, n] if n else [name, app, y])
    for name, to, y in refs:
        hits = [x for x in out if re.split(r"[（(]", x[0])[0] == to]
        if not hits:
            raise SystemExit(f"{name}：参照先「{to}」がありません")
        for x in hits:
            first = x[3].split("。")[0] + "。" if len(x) > 3 else ""      # 指す先の注意の、はじめの文だけ
            out.append([name, x[1], y, f"「{x[0]}」の欄のとおり。" + first])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--ocr" in sys.argv:
        ocr_all()
    if "--rows" in sys.argv:
        for r in read_rows():
            print(r["p"], r["i"], NAME.get((r["p"], r["i"])) or fix_name(r["n"]), "|", r["c"], "|", NOTE.get((r["p"], r["i"])) or fix_note(r["d"]))
        sys.exit()
    m = M.munis(["14213"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 大和市（14213）の品目検索のデータ（{len(out)}件）\n"
        "// 大和市の冊子「家庭の資源とごみの分け方・出し方」2025・2026年度版の「ごみの分別品目一覧表」（画像の PDF を OCR で読んだ）。tools/munis/14_kanagawa/14213_yamato/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14213", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
