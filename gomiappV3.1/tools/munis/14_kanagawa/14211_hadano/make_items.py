"""神奈川県 秦野市（14211）：品目検索のデータ（items.js）を作る。

元：市のページ「資源とごみの分け方・出し方 品目リスト」（1ページに あ〜わ行。表：品目例・区分・取扱例）
    https://www.city.hadano.kanagawa.jp/soshiki/7/1046/1/2/1/4977.html
    → 元データ/14_神奈川県/14211_秦野市/品目/品目リスト.html
  秦野市には品目のオープンデータがない（県のカタログ・BODIK にない。2026-12-09）。

区分はアプリの区分に置きかえる（TO_CAT）。「油（食用）」は資源物の日の廃食用油（月1回）なので「油」にする。
家電リサイクル法対象品・パソコン・排出禁止物・店頭回収は「市では扱えないごみ」（×）にして、区分のかっこの中などは注意の頭に書く。
取扱例の「なし」は注意なしにする。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14211_hadano/make_items.py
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

SRC = M.SOURCES / "14_神奈川県" / "14211_秦野市" / "品目" / "品目リスト.html"
URL = "https://www.city.hadano.kanagawa.jp/soshiki/7/1046/1/2/1/4977.html"
TO_CAT = {"可燃ごみ": "もえる", "不燃ごみ": "もえない", "プラスチック": "プラ", "ペットボトル": "ペット", "資源物": "資源",
          "草木類": "草木", "蛍光灯など": "蛍光灯", "粗大ごみ": "粗大", "小型家電": "小型家電", "排出禁止物": "×"}
NAME_OIL = "油（食用）"


def clean(s):
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）")
    return re.sub(r"\s+", " ", s).strip()


def download(web, plan):
    plan.add(URL, SRC)


def items():
    t = SRC.read_bytes().decode("utf-8")
    out, seen = [], set()
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        td = [clean(H.unescape(re.sub(r"<[^>]+>", "", x))) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
        if len(td) != 3 or td[1] == "区分":
            continue
        name, cat, note = td
        note = "" if note == "なし" else note
        if cat in TO_CAT:
            app = TO_CAT[cat]
        elif cat.startswith("家電リサイクル法対象品"):
            app = "×"
            m = re.search(r"（(.+)）$", cat)
            note = "家電リサイクル法の対象。" + (m[1] if m else "") + note
        elif cat.startswith("パソコンリサイクル"):
            app, note = "×", "パソコンリサイクルの対象（メーカーなどの回収）。" + note
        elif cat == "店頭回収":
            app, note = "×", "店頭回収。" + note
        else:
            raise SystemExit(f"品目「{name}」：区分「{cat}」が TO_CAT にありません")
        if name == NAME_OIL:
            app = "油"
        if note and note[-1] not in "。）」":
            note += "。"
        if (name, app, note) in seen:
            continue
        seen.add((name, app, note))
        y = kana.yomi(re.split(r"（", name)[0] or name).replace(" ", "")
        out.append([name, app, y, note] if note else [name, app, y])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["14211"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 秦野市（14211）の品目検索のデータ（{len(out)}件）\n"
        "// 秦野市のページ「資源とごみの分け方・出し方 品目リスト」から。"
        "tools/munis/14_kanagawa/14211_hadano/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14211", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
