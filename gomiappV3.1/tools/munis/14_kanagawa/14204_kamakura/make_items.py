"""神奈川県 鎌倉市（14204）：品目検索のデータ（items.js）を作る。

元：市のページ「資源物とごみの品目と分別区分（50音順）」（あ行〜わ行の10ページ。表：行・品名・区分・出し方のポイント）
    https://www.city.kamakura.kanagawa.jp/gomi/hinmoku50on.html
    → 元データ/14_神奈川県/14204_鎌倉市/品目/hinmoku50on_<行>.html
  鎌倉市には品目のオープンデータがない（県のカタログ・BODIK にない。2026-12-09）。

区分はアプリの区分に置きかえる（TO_CAT）。粗大ごみの4つ（粗大・大型粗大・棒状・板状等粗大・棒状・板状等特定粗大）は
アプリでは「粗大」ひとつにして、粗大ごみ以外の3つは注意の頭に名前を書く（出し方・手数料がちがうため）。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14204_kamakura/make_items.py
"""
import html as H
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "14_神奈川県" / "14204_鎌倉市" / "品目"
PAGES = ["a", "ka", "sa", "ta", "na", "ha", "ma", "ya", "ra", "wa"]
URL = "https://www.city.kamakura.kanagawa.jp/gomi/hinmoku50on_{}.html"
TO_CAT = {"燃やすごみ": "もえる", "燃やす": "もえる", "紙類": "紙", "布類": "布", "ペットボトル": "ペット", "植木剪定材": "植木",
          "飲食用カン・ビン": "かんびん", "容器包装プラスチック": "容器プラ", "燃えないごみ": "もえない", "燃えない": "もえない",
          "危険・有害ごみ": "有害", "使用済み食用油": "油", "製品プラスチック": "製品プラ",
          "粗大ごみ": "粗大", "大型粗大ごみ": "粗大", "棒状・板状等粗大ごみ": "粗大", "棒状・板状等特定粗大ごみ": "粗大",
          "市で取り扱えないもの": "×"}


def clean(s):
    s = unicodedata.normalize("NFKC", s.replace("ℓ", "L")).replace("(", "（").replace(")", "）")
    return re.sub(r"\s+", " ", s).strip()


def download(web, plan):
    for k in PAGES:
        plan.add(URL.format(k), SRC / f"hinmoku50on_{k}.html")


def items():
    out, seen = [], set()
    for k in PAGES:
        t = (SRC / f"hinmoku50on_{k}.html").read_bytes().decode("utf-8")
        for tr in re.findall(r"<tr>(.*?)</tr>", t, re.S):
            td = [clean(H.unescape(re.sub(r"<[^>]+>", "", x))) for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
            if len(td) != 4 or not td[1]:
                continue
            _, name, cat, note = td
            if cat not in TO_CAT:
                raise SystemExit(f"hinmoku50on_{k}.html「{name}」：区分「{cat}」が TO_CAT にありません")
            app = TO_CAT[cat]
            if app == "粗大" and cat != "粗大ごみ":
                note = cat + "。" + note
            note = note.strip()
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
    m = M.munis(["14204"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 鎌倉市（14204）の品目検索のデータ（{len(out)}件）\n"
        "// 鎌倉市のページ「資源物とごみの品目と分別区分（50音順）」から。"
        "tools/munis/14_kanagawa/14204_kamakura/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14204", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
