"""神奈川県 茅ヶ崎市（14207）：品目検索のデータ（items.js）を作る。

元：冊子「ごみと資源物の分け方・出し方」令和8(2026)年度版の「ごみと資源物の出し方ガイド（50音順）」（26〜31ページ。列：品目名・分別区分・注意点。1ページに2列）
    https://www.city.chigasaki.kanagawa.jp/kankyo/gomi/1021180/index.html の「P.26～最終ページまで」の PDF
    → 元データ/14_神奈川県/14207_茅ヶ崎市/分別の冊子/r8_wakedasi26-saigomade.pdf
  茅ヶ崎市には品目のオープンデータがない（県のカタログにない。市のごみ分別辞典「ごみサク」は外部の検索サービスで、データの公開はない。2026-12-07）。

  ・見出し「品目名」「分別区分」「注意点」の位置で列を分け、行は表の横の罫線で分ける。
    分別区分の列の罫線のあいだを1行（1品目・1区分）にする。品目名のマスが2行以上にまたがる品目（「枝・幹・切り株・竹」など）は、
    そのマスの品目名を、またがる行ぜんぶに使う。
  ・分別区分の文字（燃やせるごみ・燃やせないごみ・大型ごみ…）でアプリの区分を決める。
使い方：python gomiappV3.1/tools/munis/14_kanagawa/14207_chigasaki/make_items.py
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

SRC = M.SOURCES / "14_神奈川県" / "14207_茅ヶ崎市" / "分別の冊子" / "r8_wakedasi26-saigomade.pdf"
PAGES = range(0, 6)      # 26〜31ページ（0から数える）
# 冊子の分別区分 → (アプリの区分, 注意の頭)
CAT = {"燃やせるごみ": ("燃やせる", ""), "燃やせないごみ": ("燃やせない", ""),
       "プラスチック製容器包装類": ("プラ", ""), "プラスチック製容器包装": ("プラ", ""),
       "びん・かん・ペットボトル": ("びん", ""), "びん": ("びん", "びん。"), "かん": ("びん", "かん。"), "ペットボトル": ("びん", "ペットボトル。"),
       "スプレーかん": ("スプレー", ""), "古紙類": ("古紙", ""), "衣類・布類": ("衣類", ""),
       "廃食用油": ("びん", "廃食用油。"), "金属類": ("びん", "金属類。"),
       "大型ごみ": ("大型", ""), "特定大型ごみ": ("大型", "特定大型ごみ。"), "特定粗大ごみ": ("大型", "特定粗大ごみ。"),
       "剪定枝": ("剪定", ""), "使用済小型家電": ("小型", ""), "家電リサイクル": ("家電", ""),
       "電池リサイクル": ("他", "電池リサイクル。"), "消火器リサイクル": ("他", "消火器リサイクル。"), "PCリサイクル": ("他", "PCリサイクル（メーカーなどの回収）。"), "処理困難物": ("×", ""), "危険物": ("×", "危険物。"),
       "産業廃棄物": ("×", "産業廃棄物。")}
HEAD = ("品目名", "分別区分", "注意点")


def norm(s):
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）").replace("•", "・")
    return re.sub(r"\s+", "", s).strip()


def chars_of(page):
    out = []
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            for s in ln["spans"]:
                for ch in s["chars"]:
                    x0, y0, x1, y1 = ch["bbox"]
                    out.append({"x": (x0 + x1) / 2, "y": (y0 + y1) / 2, "c": ch["c"], "sz": s["size"]})
    return out


def hlines(page):
    out = []
    for d in page.get_drawings():
        for it in d["items"]:
            if it[0] == "l" and abs(it[1].y - it[2].y) < 0.5:
                out.append((it[1].y, min(it[1].x, it[2].x), max(it[1].x, it[2].x)))
            elif it[0] == "re":
                r = it[1]
                out += [(r.y0, r.x0, r.x1), (r.y1, r.x0, r.x1)]
    return out


def text_in(chs, x0, x1, y0, y1):
    sel = sorted((c for c in chs if x0 <= c["x"] < x1 and y0 < c["y"] < y1), key=lambda c: (round(c["y"] / 3), c["x"]))
    # 行ごとにまとめる（y が近い文字は同じ行）
    rows = {}
    for c in sel:
        key = next((k for k in rows if abs(k - c["y"]) < 3), c["y"])
        rows.setdefault(key, []).append(c)
    return "".join("".join(c["c"] for c in sorted(rows[k], key=lambda c: c["x"])) for k in sorted(rows))


def items():
    doc = pymupdf.open(SRC)
    out, refs = [], []
    for pi in PAGES:
        page = doc[pi]
        chs = chars_of(page)
        sp = [(s["bbox"][0], s["bbox"][1], s["text"].strip()) for b in page.get_text("dict")["blocks"]
              for ln in b.get("lines", []) for s in ln["spans"] if s["text"].strip() in HEAD]
        if len(sp) != 6:
            raise SystemExit(f"{pi + 26}ページの表の見出しが見つかりません（{sp}）")
        top = min(y for x, y, t in sp) + 10
        hx = sorted(x for x, y, t in sp if t == "品目名")
        cx = sorted(x for x, y, t in sp if t == "分別区分")
        nx = sorted(x for x, y, t in sp if t == "注意点")
        # 表の下（広告など）は読まない：分別区分の列の左の縦の罫線の下の端まで
        vs = [d["rect"].y1 for d in page.get_drawings() if d["type"] == "s" and d["rect"].width < 1
              and d["rect"].height > 5 and abs(d["rect"].x0 - (min(cx) - 16)) < 3]
        bottom = max(vs) + 1 if vs else page.rect.height
        lines = hlines(page)
        for col in range(2):
            a, b, c = hx[col] - 15, cx[col] - 16, nx[col] - 49
            e = hx[1] - 35 if col == 0 else page.rect.width - 20

            def bounds(x):
                ys = sorted({round(y, 1) for y, x0, x1 in lines if top < y < bottom and x0 <= x <= x1})
                return [y for i, y in enumerate(ys) if i == 0 or y - ys[i - 1] > 1.5]
            cb, nb = bounds((b + c) / 2), bounds((a + b) / 2)
            for y0, y1 in zip(cb, cb[1:]):
                cat = norm(text_in(chs, b, c, y0, y1))
                if not cat:
                    continue
                ym = (y0 + y1) / 2
                n0 = max(y for y in nb if y <= ym + 0.5)
                n1 = min(y for y in nb if y > ym)
                name = norm(text_in(chs, a, b, n0, n1))
                note = norm(text_in(chs, c, e, y0, y1))
                if not name:
                    raise SystemExit(f"{pi + 26}ページ y={y0:.0f} の品目名がありません（区分 {cat}）")
                ref = re.fullmatch(r"「([^「」]+)」欄を参照", cat)
                if ref:       # 「木材」欄を参照 → あとで「木材」の区分にする
                    refs.append((name, ref[1], note))
                    continue
                if re.fullmatch(r"(「[^「」]+」[、・]?)+欄を参照", cat):     # いくつもの欄を指すもの（「木」）は、指す先の品目があるので入れない
                    print(f"  入れない：{name}（{cat}）")
                    continue
                if cat not in CAT:
                    raise SystemExit(f"{pi + 26}ページ：分別区分が分かりません：{name} → {cat}")
                app, head = CAT[cat]
                note = head + note
                y = kana.yomi(re.split(r"[（(]", name)[0] or name).replace(" ", "")
                out.append([name, app, y, note] if note else [name, app, y])
    for name, to, note in refs:
        hits = [r for r in out if re.split(r"[（(]", r[0])[0] == to]
        if not hits:
            raise SystemExit(f"{name}：参照先「{to}」がありません")
        y = kana.yomi(re.split(r"[（(]", name)[0] or name).replace(" ", "")
        for r in hits:
            n = f"「{to}」の欄のとおり。" + (r[3] if len(r) > 3 else "")
            out.append([name, r[1], y, n])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["14207"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 茅ヶ崎市（14207）の品目検索のデータ（{len(out)}件）\n"
        "// 茅ヶ崎市の冊子「ごみと資源物の分け方・出し方」令和8(2026)年度版の「ごみと資源物の出し方ガイド（50音順）」。tools/munis/14_kanagawa/14207_chigasaki/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14207", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
