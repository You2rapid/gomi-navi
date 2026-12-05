"""神奈川県 相模原市（14150）：品目検索のデータ（items.js）を作る。

元：冊子「資源とごみの日程・出し方」（令和8年10月版）の「分別早わかり表」（17〜36ページ。列：品目・出し方・出し方のポイント）
    https://www.city.sagamihara.kanagawa.jp/kurashi/1026489/recycle/1026493/katei/1008347.html の「日本語版」PDF
    → 元データ/14_神奈川県/14150_相模原市/分別の冊子/nittei_202610.pdf
  相模原市には品目のオープンデータがない（市のごみ分別アプリ「シゲンジャーSearch」のデータは公開されていない。2026-12-05）。

  ・PDF の文字の位置で列を分ける（ページの見出し「品目」「出し方」「出し方のポイント」の位置から。左右のページで少しずれる）。
    行は「出し方」の列の先頭の区分の文字の高さ。品目・出し方のポイントの文字は、いちばん近い行に入れる。
  ・「出し方」に区分が2つあるもの（「小型家電」と「燃やすしかないごみ（一般ごみ）」など）は、先の区分をアプリの区分にして、
    注意の頭に「区分：小型家電または燃やすしかないごみ（一般ごみ）。」と書く。
  ・資源の中の種類（金物類・紙類（ミックスペーパー）・布類・びん類・かん類…）は、注意の頭に「資源の金物類。」のように書く。
使い方：python gomiappV3.1/tools/munis/14_kanagawa/14150_sagamihara/make_items.py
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

SRC = M.SOURCES / "14_神奈川県" / "14150_相模原市" / "分別の冊子" / "nittei_202610.pdf"
PAGES = range(16, 36)      # 17〜36ページ（0から数える）

# 「出し方」の区分 → (アプリの区分, 資源の種類)
CAT = {
    "燃やすしかないごみ（一般ごみ）": ("燃やす", ""), "粗大ごみ": ("粗大", ""), "プラスチック": ("プラ", ""),
    "ペットボトル": ("ペット", ""), "有害ごみ": ("ペット", "有害ごみ"),
    "金物類": ("資源", "金物類"), "びん類": ("資源", "びん類"), "かん類": ("資源", "かん類"), "布類": ("資源", "布類"),
    "紙類（ミックスペーパー）": ("資源", "紙類（ミックスペーパー）"), "紙類（新聞）": ("資源", "紙類（新聞）"),
    "紙類（段ボール）": ("資源", "紙類（段ボール）"), "紙類（紙パック）": ("資源", "紙類（紙パック）"),
    "蛍光管": ("資源", "蛍光管・水銀体温計"), "使用済食用油": ("資源", "使用済食用油"),
    "小型家電": ("小型", ""), "パソコン": ("パソコン", ""), "家電リサイクル法対象品": ("家電", ""),
    "市で処理できないもの": ("×", ""),
}
WORDS = sorted(CAT, key=len, reverse=True)


def spans_of(page):
    out = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            for s in ln["spans"]:
                if s["text"].strip():
                    x0, y0, x1, y1 = s["bbox"]
                    out.append({"x": x0, "y": (y0 + y1) / 2, "t": s["text"]})
    return out


def cats_of(text):
    t = re.sub(r"[\s　]", "", text)
    out = []
    while t:
        w = next((w for w in WORDS if t.startswith(w)), None)
        if not w:
            raise SystemExit(f"「出し方」が読めません：「{text}」（のこり「{t}」）")
        out.append(w)
        t = t[len(w):]
    return out


def items():
    doc = pymupdf.open(SRC)
    out = []
    for pi in PAGES:
        sp = spans_of(doc[pi])
        hd = {s["t"].replace("　", ""): s for s in sp if s["t"].replace("　", "") in ("品目", "出し方", "出し方のポイント")}
        if len(hd) != 3:
            raise SystemExit(f"{pi + 1}ページの表の見出しが見つかりません")
        top = hd["品目"]["y"] + 6
        a = hd["品目"]["x"] - 60          # 品目の列の左（左の「あ」「い」の見出しの文字は入れない）
        b = hd["出し方"]["x"] - 15         # 出し方の列の左
        c = hd["出し方のポイント"]["x"] - 80   # 出し方のポイントの列の左
        body = [s for s in sp if s["y"] > top and s["x"] >= a and s["x"] < 560]
        anchors = sorted({round(s["y"], 1) for s in body if b <= s["x"] < b + 8 and any(re.sub(r"\s", "", s["t"]).startswith(w) for w in WORDS)})
        if not anchors:
            raise SystemExit(f"{pi + 1}ページに品目がありません")
        rows = [{"y": y, "n": [], "c": [], "p": []} for y in anchors]
        for s in sorted(body, key=lambda s: (s["y"], s["x"])):
            r = min(rows, key=lambda r: abs(r["y"] - s["y"]))
            if abs(r["y"] - s["y"]) > 14:
                continue           # 表の下の説明など
            col = "n" if s["x"] < b else ("c" if s["x"] < c else "p")
            r[col].append(s["t"])
        for r in rows:
            name = unicodedata.normalize("NFKC", "".join(r["n"])).replace("(", "（").replace(")", "）").strip()
            name = re.sub(r"\s+", " ", name)
            if not name:
                raise SystemExit(f"{pi + 1}ページ y={r['y']} の品目名がありません：{r}")
            cs = [re.sub(r"[\s　]", "", x) for x in r["c"]]
            if "燃やすしかない" in cs and "ごみ（一般ごみ）" in cs:     # 2つめの区分は小さな文字の2行（「燃やすしかない」「ごみ（一般ごみ）」）
                cs = [x for x in cs if x not in ("燃やすしかない", "ごみ（一般ごみ）")] + ["燃やすしかないごみ（一般ごみ）"]
            ws = cats_of("".join(cs))
            app, kind = CAT[ws[0]]
            point = re.sub(r"[ 　]+", " ", "".join(r["p"])).strip()
            point = point.replace("「燃やすしかないごみ（一般ごみ）」", "「燃やすしかないごみ（一般ごみ）」")
            head = []
            if len(ws) > 1:
                head.append(f"区分：{'または'.join(ws)}。")
            elif kind:
                head.append(f"資源の{kind}。" if app == "資源" else f"{kind}。")
            note = "".join(head) + point
            y = kana.yomi(re.split(r"[（(]", name)[0] or name).replace(" ", "")
            out.append([name, app, y, note] if note else [name, app, y])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["14150"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 相模原市（14150）の品目検索のデータ（{len(out)}件）\n"
        "// 相模原市の冊子「資源とごみの日程・出し方」（令和8年10月版）の「分別早わかり表」。tools/munis/14_kanagawa/14150_sagamihara/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14150", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
