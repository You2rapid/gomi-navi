"""神奈川県 厚木市（14212）：品目検索のデータ（items.js）を作る。

元：「資源とごみの正しい出し方 家庭用ガイドブック」（令和7年12月改訂版）の「資源とごみ 分け方・出し方ガイド（五十音順）」
    https://www.city.atsugi.kanagawa.jp/kurashi_tetsuzuki/gomi/3/11136.html の「資源とごみの正しい出し方（50音部分）」
    → 元データ/14_神奈川県/14212_厚木市/分別の冊子/guidebook3.pdf（14ページ。1ページに表が2つ。列：品目名・分別区分・出し方のポイント・関連頁）
  厚木市には品目のオープンデータがない（市のサイトにも県のカタログ・BODIK にもない。2026-12-09）。

この PDF は**文字が図形**（文字として読めない）。
  1. 区分は「分別区分」の札（34×10 の色の四角）の**色**で決める（文字は読まない）：
     赤＝もえる・青＝もえない・灰＝紙類・桃＝布類・紫＝缶類・水色＝びん・緑青＝ペットボトル・茶＝廃食用油・橙＝プラ容（プラスチック製容器包装）・
     灰青＝粗大・黄＝禁止（市で処理できないもの）・緑＝せん定枝。
     もえないの横の小さい札（金＝金物類・ガ＝ガラス類・有＝有害ごみ）、紙類の札（本＝雑誌・本・雑＝雑がみ）は、注意の頭に書く。
  2. 品目名と出し方のポイントは、ページを 300dpi の画像にして Windows の OCR（ocr.ps1）で読む → 分別の冊子/ocr/kNN.png.tsv
     （作りなおすときは --ocr。Windows のみ）
  3. 表の縦の罫線で列を、横の罫線で行を分ける。札のない行（「あ」「い」の見出しなど）は入れない。
  4. OCR の読みまちがいは FIX・NOTEFIX で直す。読めなかった品名は画像を見て NAME に書いた（ページと行の番号）。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14212_atsugi/make_items.py （--ocr で OCR からやり直す。--rows で読んだ行を見る）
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
SRC = M.SOURCES / "14_神奈川県" / "14212_厚木市" / "分別の冊子" / "guidebook3.pdf"
OCR = SRC.parent / "ocr"
K = 300 / 72
# 分別区分の札の色 → (アプリの区分, 注意の頭)
BADGE = {(0.857, 0.0, 0.061): ("もえる", ""), (0.0, 0.565, 0.837): ("もえない", ""),
         (0.625, 0.626, 0.628): ("紙布", "紙類。"), (0.922, 0.43, 0.648): ("紙布", "布類。"),
         (0.473, 0.523, 0.757): ("缶びん", "缶類。"), (0.0, 0.713, 0.933): ("缶びん", "びん類。"),
         (0.188, 0.713, 0.643): ("缶びん", "ペットボトル。"), (0.68, 0.554, 0.266): ("缶びん", "廃食用油。"),
         (0.955, 0.602, 0.0): ("プラ", ""), (0.424, 0.583, 0.66): ("粗大", ""), (1.0, 0.944, 0.0): ("×", ""),
         (0.52, 0.715, 0.106): ("せん定", "")}
SUB = {(0.896, 0.854, 0.0): "金物類。", (0.561, 0.828, 0.961): "ガラス類。", (0.988, 0.838, 0.549): "有害ごみ。",
       (0.956, 0.698, 0.81): "雑誌・本など。", (0.863, 0.83, 0.507): "雑がみ。", (0.986, 0.843, 0.633): "有害ごみ。"}

# 画像を見て読んだ品名（OCR で読めなかったもの）：(ページ, 表, 行) → 品名
NAME = {
    (7, 1, 22): "造花",
    (1, 1, 18): "ウォーターサーバー",
    (2, 0, 6): "枝刈機・チェーンソー",
    (2, 0, 14): "園芸用ビニール・ビニールハウス資材",
    (2, 0, 25): "オーバー・コート類",
    (2, 0, 26): "オーブントースター",
    (2, 1, 18): "温度計（水銀以外）",
    (2, 1, 27): "カーペット・じゅうたん",
    (3, 0, 16): "ガスコンロ・ガスレンジ",
    (3, 1, 15): "ガラス・ガラス製品",
    (3, 1, 21): "缶（アルミ・スチール）",
    (3, 1, 22): "簡易トイレ・おまる・ポータブルトイレ",
    (4, 0, 26): "金属製ホイール",
    (4, 1, 2): "クーラー",
    (4, 1, 13): "クッキングヒーター",
    (4, 1, 20): "車の部品",
    (4, 1, 29): "携帯電話・スマートフォン・PHS",
    (5, 0, 11): "高圧洗浄機（手動）",
    (5, 0, 12): "高圧洗浄機（電動）",
    (5, 0, 13): "コート類・オーバー",
    (5, 0, 23): "琴",
    (5, 1, 9): "サイクリングマシーン（健康器具）",
    (5, 1, 10): "座いす・座卓・ちゃぶ台",
    (6, 0, 2): "シート（レジャー用）",
    (6, 1, 20): "炊飯器・炊飯ジャー",
    (6, 1, 22): "スーツケース・トランク",
    (7, 1, 3): "石鹸",
    (7, 1, 30): "タープ",
    (8, 0, 2): "台車",
    (8, 0, 12): "ダイレクトメール・封筒",
    (8, 0, 18): "畳",
    (8, 1, 6): "チューブ（ケチャップ、マヨネーズなどのプラスチック製容器）",
    (8, 1, 13): "ちり紙（ティッシュペーパー）",
    (9, 0, 7): "デスク・学習机・机",
    (9, 0, 15): "電気がま・電子ジャー",
    (9, 0, 18): "電気コンロ（IH含む）",
    (9, 1, 1): "電池（充電式・リチウムイオン）",
    (9, 1, 4): "電動ハブラシ",
    (9, 1, 12): "豆腐の容器（プラスチック製）",
    (10, 0, 2): "トレー（プラスチック製）",
    (10, 0, 10): "なべ（ガラス・陶器製）",
    (10, 0, 15): "人形",
    (10, 0, 23): "猫砂（紙・おがくず・シリカゲル・粘土）",
    (10, 0, 26): "寝袋",
    (10, 1, 2): "ノート",
    (10, 1, 23): "バット（野球用など）",
    (11, 1, 2): "ファンヒーター（ガス・石油・電気）",
    (11, 1, 6): "プール（玩具・ビニール製）",
    (11, 1, 27): "風呂桶・風呂釜・風呂釜循環器",
    (12, 0, 2): "プロパンガスボンベ",
    (12, 0, 5): "ベッド",
    (12, 0, 21): "ヘルスメーター・体重計",
    (13, 0, 21): "ミシン",
    (13, 0, 23): "ミニカー（プラスチック製）",
    (13, 0, 24): "ミニコンポ",
    (13, 1, 3): "めがね",
    (13, 1, 17): "モバイルバッテリー",
    (14, 0, 9): "浴槽（ステンレス・タイル・ホーロー・木製）",
    (14, 1, 2): "ルーター",
    (14, 1, 3): "ルームランナー・ランニングマシーン（健康器具）",
    (14, 1, 4): "ルーペ",
    (1, 0, 6): "圧着ハガキ",
    (1, 1, 13): "インクカートリッジ",
    (1, 1, 8): "一升びん（茶色・緑色）",
    (6, 0, 15): "蛇口",
    (6, 0, 14): "ジャージ（学校指定の物も含む）",
    (9, 0, 27): "点字用紙",
    (7, 1, 27): "ソファーベッド",
}
NOTE = {(5, 1, 1): "セットで1点。バッグ単品でも「粗大ごみ」。クラブ単品は「もえないごみ（金物類）」"}
FIX = [("ノヾ", "バ"), ("/ヾ", "バ"), ("ハソコン", "パソコン"), ("ハ一ド", "ハード"), ("グロープ", "グローブ"), ("デイスク", "ディスク"), ("工ン", "エン"), ("バソコン", "パソコン"), ("ビテオ", "ビデオ"), ("テ、", "デ"), ("フ。", "プ"), ("ボンプ", "ポンプ"), ("ボリ容器", "ポリ容器"),
       ("ポイラー", "ボイラー"), ("プロック", "ブロック"), ("プルー", "ブルー"), ("ボータブル", "ポータブル"), ("こたっ", "こたつ"), ("おむっ", "おむつ"),
       ("シャッ", "シャツ"), ("餅っき", "餅つき"), ("かこ", "かご"), ("生こみ", "生ごみ"), ("くす（", "くず（"), ("よしす", "よしず"), ("ごさ", "ござ"),
       ("石驗", "石鹸"), ("ジーバン", "ジーパン"), ("カッバ", "カッパ"), ("アダブター", "アダプター"), ("えんびつ", "えんぴつ"), ("オーティオ", "オーディオ"),
       ("バラボラ", "パラボラ"), ("ステッバー", "ステッパー"), ("スリッバ", "スリッパ"), ("ボテイ", "ボディ"), ("ティスク", "ディスク"), ("バイプ", "パイプ"),
       ("バレット", "パレット"), ("ハンガーボール", "ハンガーポール"), ("ベッドバッド", "ベッドパッド"), ("力ーベット", "カーペット"), ("つつばり", "つっぱり"),
       ("リャカー", "リヤカー"), ("給油ボンプ", "給油ポンプ"), ("紙バック", "紙パック"), ("牛乳バック", "牛乳パック"), ("卵のバック", "卵のパック"),
       ("じようろ", "じょうろ"), ("・」", "・"), ("工ア", "エア"), ("八ン", "ハン"), ("ペーバー", "ペーパー"), ("ボンべ", "ボンベ"), ("ポンべ", "ボンベ"),
       ("べッド", "ベッド"), ("カーベット", "カーペット"), ("フライバン", "フライパン"), ("バケッ", "バケツ")]
NOTEFIX = [("ノヾーツ", "パーツ"), ("ノヾ", "バ"), ("バソコン", "パソコン"), ("テ、", "デ"), ("工ン", "エン"), ("チュープ", "チューブ"), ("粗大こみ", "粗大ごみ"), ("30><15", "30x15"),
           ("局さ", "高さ"), ("できなため", "できないため"), ("も同自転車用", "も同様）、自転車用"), ("も同自転車用", "も同様）、自転車用"),
           ("粗大ごみただし", "粗大ごみ」。ただし"), ("中綿が入っている毛布は粗大ごみ", "中綿が入っている毛布は「粗大ごみ"), ("ー式", "一式"),
           ("谷0", "0"), ("ボンべ", "ボンベ"), ("べッド", "ベッド"), ("・般", "一般"), ("ー斗缶", "一斗缶")]


def nfkc(s):
    return unicodedata.normalize("NFKC", s)


def page_png(i):
    return OCR / f"k{i:02d}.png"


def words(i):
    out = []
    for ln in open(str(page_png(i)) + ".tsv", encoding="utf-8-sig"):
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


def groups(idx, gap=3):
    out = []
    for v in idx:
        if out and v - out[-1][-1] <= gap:
            out[-1].append(v)
        else:
            out.append([v])
    return out


def grid(i):
    """ページの画像 → 表2つの [(列の境目5つ, [(行の上, 行の下)])]（画像の点）"""
    pm = pymupdf.Pixmap(pymupdf.csGRAY, pymupdf.Pixmap(str(page_png(i))))
    a = np.frombuffer(pm.samples, dtype=np.uint8).reshape(pm.height, pm.width) < 200
    xs = [int(np.mean(g)) for g in groups(np.where(a[350:3300].mean(axis=0) > 0.6)[0])]
    if len(xs) != 10:
        raise SystemExit(f"{i + 1}ページの表の縦の罫線が {len(xs)}（10 のはず）")
    out = []
    for cols in (xs[:5], xs[5:]):
        L, R = cols[0], cols[-1]
        gs = groups(np.where(a[:, L + 5:R - 5].mean(axis=1) > 0.9)[0])
        ys = [(g[0], g[-1]) for g in gs]
        out.append((cols, [(y0[1], y1[0]) for y0, y1 in zip(ys, ys[1:]) if y1[0] - y0[1] > 20]))
    return out


def pick(page, cell):
    """ページの OCR を使う（マスだけの OCR は読みまちがいが多い）。
    ページの OCR が空か、マスの OCR の頭と同じで短い（行の終わりを落とした）ときだけマスの OCR"""
    a, b = re.sub(r"\s", "", page), re.sub(r"\s", "", cell)
    if not a or (len(b) > len(a) and b.startswith(a[:max(2, len(a) - 1)])):
        return cell
    return page


def badges(page):
    main, sub = [], []
    for dr in page.get_drawings():
        r, f = dr["rect"], dr.get("fill")
        if not f:
            continue
        k = tuple(round(v, 3) for v in f)
        if 30 < r.width < 40 and 8 < r.height < 14 and k in BADGE:
            main.append((r, k))
        elif 9 < r.width < 11.5 and 9 < r.height < 11.5 and k in SUB:
            sub.append((r, k))
    return main, sub


def read_rows():
    doc = pymupdf.open(SRC)
    out = []
    for i, page in enumerate(doc):
        ws = words(i)
        main, sub = badges(page)
        for t, (cols, rows) in enumerate(grid(i)):
            for ri, (y0, y1) in enumerate(rows):
                inrow = lambda r: cols[1] / K < (r.x0 + r.x1) / 2 < cols[2] / K and y0 / K < (r.y0 + r.y1) / 2 < y1 / K
                bs = sorted([(r.y0, r.x0, k) for r, k in main if inrow(r)])
                ss = sorted([(r.y0, r.x0, k) for r, k in sub if inrow(r)])
                cell = [join([w for w in ws if y0 < w[0] < y1 and cols[c] < w[4] < cols[c + 1]]) for c in range(3)]
                if not bs:
                    continue
                out.append({"p": i + 1, "t": t, "i": ri, "n": pick(cell[0], cell_text(i, t, ri, "n", "")), "d": pick(cell[2], cell_text(i, t, ri, "d", "")),
                            "b": [k for _, _, k in bs], "s": [k for _, _, k in ss]})
    return out


def run_ocr(paths):
    """ocr.ps1 をまとめて動かす（1回の PowerShell でいくつも読む）"""
    arr = ",".join("'" + str(Path(p).resolve()) + "'" for p in paths)
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                    f"& '{HERE / 'ocr.ps1'}' -Paths @({arr})"], check=True)


def cell_png(i, t, r, c):
    return OCR / "cells" / f"{i:02d}_{t}_{r:02d}_{c}.png"


def ocr_all():
    """ページを画像にして読む。品目名・出し方のポイントのマスは、1つずつ切り出して2倍にして読みなおす（ページのままだと2行目を落とすことがある）"""
    OCR.mkdir(parents=True, exist_ok=True)
    (OCR / "cells").mkdir(exist_ok=True)
    doc = pymupdf.open(SRC)
    for i, page in enumerate(doc):
        page.get_pixmap(dpi=300).save(page_png(i))
        run_ocr([page_png(i)])
        main, _ = badges(page)
        todo = []
        for t, (cols, rows) in enumerate(grid(i)):
            for ri, (y0, y1) in enumerate(rows):
                if not any(cols[1] / K < (r.x0 + r.x1) / 2 < cols[2] / K and y0 / K < (r.y0 + r.y1) / 2 < y1 / K for r, _ in main):
                    continue
                for c, (x0, x1) in (("n", (cols[0], cols[1])), ("d", (cols[2], cols[3]))):
                    clip = pymupdf.Rect(x0 + 3, y0 + 2, x1 - 3, y1 - 1) / K
                    page.get_pixmap(dpi=600, clip=clip).save(cell_png(i, t, ri, c))
                    todo.append(cell_png(i, t, ri, c))
        for k in range(0, len(todo), 60):
            run_ocr(todo[k:k + 60])


def cell_text(i, t, r, c, fallback):
    """切り出したマスの OCR（600dpi）→ 300dpi の大きさにそろえて join。なければページの OCR"""
    p = Path(str(cell_png(i, t, r, c)) + ".tsv")
    if not p.exists():
        return fallback
    ws = []
    for ln in open(p, encoding="utf-8-sig"):
        f = ln.rstrip("\n").split("\t")
        if len(f) >= 6:
            x, y, w, h = (int(v) / 2 for v in f[1:5])
            ws.append((y + h / 2, x, f[5], h, x + w / 2, y + h))
    return join(ws)


def fix_name(s):
    s = nfkc(s).replace(" ", "")
    for _ in range(2):  # 1回目で直した字から、また直すものがある（「グローフ。」→「グロープ」→「グローブ」など）
        s = re.sub(r"八(?=[ァ-ヶー一])", "ハ", s)
        for a, b in FIX:
            s = s.replace(a, b)
    s = re.sub(r"^ー(?=[輪斗升])", "一", s)
    return s.replace("(", "（").replace(")", "）")


def fix_note(s):
    s = re.sub(r"\s+", "", nfkc(s))
    for a, b in NOTEFIX:
        s = s.replace(a, b)
    s = re.sub(r"(?<=\d)ー(?=\d)", "-", s)
    s = re.sub(r"(?<=\d)占", "点", s)
    s = re.sub(r"\](?=[枚本点辺個.])|(?<=[で1])\](?=[点。]|$)", "1", s)
    s = re.sub(r"(?<=[\d.])O|O(?=\.\d)", "0", s)
    s = re.sub(r"へ?→(?:P(?:[12]\d|[3-9])|円O)", "", s)  # ガイドブックのページ（アプリでは使えない）
    s = re.sub(r"(?<=で1)(?=[。、]|$)", "点", s)  # 「1点」の「点」を落としたもの
    s = re.sub(r"「もえ(ない|る)ご(?=。|\d|$)", r"「もえ\1ごみ」", s)
    s = re.sub(r"」(?=[^、。（」）とをはのにでや])", "」。", s)
    s = re.sub(r"(ボックス|\d点|依頼|取り外す|外す|抜く|取り除く|対象|限る|要解体|乾かす|使い切る|出す|軽い物|しばる|もの|相談)(?=\d|[^\d、。（）」・はがをのにでやもとなし表])", r"\1。", s)
    s = re.sub(r"(ボックス|依頼|対象|取り外す|外す|抜く|取り除く|使い切る|しばる)(?=\d)", r"\1。", s)
    s = s.replace("ボックス。参照", "ボックス。").replace("参照", "")
    s = s.replace("(", "（").replace(")", "）")
    if s and s[-1] not in "。）」":
        s += "。"
    return s


def items():
    out = []
    for r in read_rows():
        key = (r["p"], r["t"], r["i"])
        name = NAME.get(key) or fix_name(r["n"])
        if not name:
            raise SystemExit(f"{r['p']}ページ 表{r['t'] + 1} {r['i']}行：品名が読めません（NAME に書く）")
        note = NOTE.get(key) or fix_note(r["d"])
        y = kana.yomi(re.split(r"[（(]", name)[0] or name).replace(" ", "")
        subs = "".join(SUB[k] for k in r["s"])
        for k in dict.fromkeys(r["b"]):
            app, head = BADGE[k]
            n = head + (subs if app in ("もえない", "紙布") else "") + note
            out.append([name, app, y, n] if n else [name, app, y])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--ocr" in sys.argv:
        ocr_all()
    if "--rows" in sys.argv:
        for r in read_rows():
            key = (r["p"], r["t"], r["i"])
            print(r["p"], r["t"], r["i"], NAME.get(key) or fix_name(r["n"]), "|",
                  "・".join(BADGE[k][0] + BADGE[k][1] for k in r["b"]) + "".join(SUB[k] for k in r["s"]), "|",
                  NOTE.get(key) or fix_note(r["d"]))
        sys.exit()
    m = M.munis(["14212"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 厚木市（14212）の品目検索のデータ（{len(out)}件）\n"
        "// 厚木市の「資源とごみの正しい出し方 家庭用ガイドブック」（令和7年12月改訂版）の「資源とごみ 分け方・出し方ガイド（五十音順）」"
        "（区分は札の色、品名と注意は OCR で読んだ）。tools/munis/14_kanagawa/14212_atsugi/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14212", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
