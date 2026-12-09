"""神奈川県 伊勢原市（14214）：品目検索のデータ（items.js）を作る。

元：市のページ「いせはら分別ガイド」の「【令和8年4月から】品目別リスト（統合版）」（12ページ。文字で読める PDF）
    https://www.city.isehara.kanagawa.jp/docs/2014081400046/
    → 元データ/14_神奈川県/14214_伊勢原市/品目/品目別リスト.pdf
  伊勢原市には品目のオープンデータがない（県のカタログ・BODIK にない。市の「ごみ分別ガイド」（検索）のデータは公開なし。2026-12-09）。

読み方：1ページに表が1つ（品目例・区分・留意点）。表の横の罫線で行を、罫線の左右のはしで列を分ける。
  1文字ずつの位置で列に分け、並べる順は文字のかたまり（span）の順（座間市と同じ）。品名の左の50音の見出し（「あ」など）は列の外なので入らない。
  品名の「▲」は「一番長い辺が50cm以上は粗大ごみ」のしるし（分別ガイドの品目別リストの注意事項）。とって、注意に「粗大ごみ」がなければ書き足す。区分はアプリの区分に置きかえる（TO_CAT）。「古紙類（雑紙）」などは区分の名前を注意の頭に書く。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14214_isehara/make_items.py （--rows で読んだ行を見る）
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

SRC = M.SOURCES / "14_神奈川県" / "14214_伊勢原市" / "品目" / "品目別リスト.pdf"
TO_CAT = {"燃やすごみ": "もえる", "草木類": "草木", "資源プラスチック": "プラ", "不燃物": "不燃", "ガラスびん": "不燃", "有害物": "不燃",
          "缶類": "資源", "廃食用油": "資源", "衣類・古布": "資源", "ペットボトル": "資源", "粗大ごみ": "粗大", "排出禁止物": "×",
          "家電リサイクル法対象品": "×", "拠点回収": "×", "小型家電": "×", "回収協力店へ": "×", "メーカー回収": "×", "燃やすごみでも可": "もえる"}
# 区分の名前を注意の頭に書くもの
HEAD = {"ガラスびん": "ガラスびん", "有害物": "有害物（別の袋に）", "缶類": "缶類", "廃食用油": "廃食用油", "衣類・古布": "衣類・古布",
        "ペットボトル": "ペットボトル", "家電リサイクル法対象品": "家電リサイクル法の対象（販売店などへ）", "拠点回収": "拠点回収（公共施設などの回収箱へ）",
        "小型家電": "小型家電（公共施設などの小型家電回収ボックスへ）", "回収協力店へ": "回収協力店へ", "メーカー回収": "メーカー回収",
        "燃やすごみでも可": "燃やすごみでも可"}


def read_rows():
    doc = pymupdf.open(SRC)
    rows = []
    for pi, page in enumerate(doc):
        segs = collections.Counter()
        for g in page.get_drawings():
            for it in g["items"]:
                if it[0] == "l" and abs(it[1].y - it[2].y) < 0.5 and abs(it[1].x - it[2].x) > 10:
                    segs[(round(min(it[1].x, it[2].x)), round(max(it[1].x, it[2].x)), round(it[1].y, 1))] += 1
                elif it[0] == "re" and it[1].height < 1.5 and it[1].width > 10:   # 細い四角で描いた罫線（線だけでは行が足りない）
                    segs[(round(it[1].x0), round(it[1].x1), round(it[1].y0, 1))] += 1
        span = collections.Counter((a, b) for a, b, y in segs)
        name = next(((a, b) for (a, b), n in span.most_common() if n > 5 and 130 < b - a < 150), None)
        cat = next(((a, b) for (a, b), n in span.most_common() if n > 5 and 85 < b - a < 100 and name and abs(a - name[1]) <= 1), None)
        note = next(((a, b) for (a, b), n in span.most_common() if n > 5 and b - a > 200 and cat and abs(a - cat[1]) <= 1), None)
        if not (name and cat and note):
            raise SystemExit(f"{pi + 1}ページ：表の列が見つかりません（{span.most_common(8)}）")
        words = page.get_text("words")
        head_y = min(w[3] for w in words if w[4] == "留意点")
        ys = []
        for y in sorted({head_y + 3} | {y for a, b, y in segs if a <= (cat[0] + cat[1]) / 2 <= b and y > head_y + 4}):
            if not ys or y - ys[-1] > 1:   # 線と四角で同じ罫線が2回あるので、1pt 以内はひとつに
                ys.append(y)
        chars = []
        for b in page.get_text("rawdict")["blocks"]:
            for ln in b.get("lines", []):
                for sp in ln["spans"]:
                    for i, ch in enumerate(sp["chars"]):
                        x0, y0, x1, y1 = ch["bbox"]
                        # 並べる順は（span の左はし, span の中の順）。全角の「、」のあとの「「」は位置が重なるため
                        chars.append(((x0 + x1) / 2, (y0 + y1) / 2, ch["c"], (sp["bbox"][0], i)))
        for y0, y1 in zip(ys, ys[1:]):
            cell = {}
            for key, (a, b) in (("n", name), ("c", cat), ("d", note)):
                cs = [c for c in chars if a <= c[0] < b and y0 < c[1] < y1]
                lines_ = collections.defaultdict(list)
                for c in cs:
                    k = next((k for k in lines_ if abs(k - c[1]) < 4.5), c[1])
                    lines_[k].append(c)
                cell[key] = "".join("".join(c[2] for c in sorted(v, key=lambda c: c[3])) for _, v in sorted(lines_.items()))
            if cell["n"] or cell["c"]:
                cell["p"] = pi + 1
                rows.append(cell)
    return rows


def clean(s):
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）").replace("▲", "")
    return re.sub(r"\s+", "", s)


def items():
    out, seen = [], set()
    for r in read_rows():
        name, cat, note = clean(r["n"]), clean(r["c"]), clean(r["d"])
        if "▲" in r["n"] and "粗大" not in note:
            note = "一番長い辺が50cm以上は粗大ごみ。" + note
        if not name:
            raise SystemExit(f"{r['p']}ページ：品名のない行（区分 {cat}・{note}）")
        if cat.startswith("古紙類"):
            note = f"{cat}。" + note
            app = "資源"
        elif cat not in TO_CAT:
            raise SystemExit(f"{r['p']}ページ「{name}」：区分「{cat}」が TO_CAT にありません")
        else:
            app = TO_CAT[cat]
        if cat in HEAD:
            note = f"{HEAD[cat]}。" + note
        if note and note[-1] not in "。）」":
            note += "。"
        if (name, app) in seen:
            continue
        seen.add((name, app))
        y = kana.yomi(re.split(r"（", name)[0] or name).replace(" ", "")
        out.append([name, app, y, note] if note else [name, app, y])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--rows" in sys.argv:
        for r in read_rows():
            print(r["p"], r["n"], "|", r["c"], "|", r["d"])
        sys.exit()
    m = M.munis(["14214"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 伊勢原市（14214）の品目検索のデータ（{len(out)}件）\n"
        "// 伊勢原市の「品目別リスト（統合版）」（令和8年4月1日時点）から。"
        "tools/munis/14_kanagawa/14214_isehara/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14214", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
