"""東京都 港区（13103）：区のページ「資源とごみ五十音別検索」のデータ（gomi_product.xml）から品目検索のデータ（items.js）を作る。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/13_tokyo/13103_minato/make_items.py （--download で区のサイトから取り直す）
元：元データ/13_東京都/13103_港区/分別の冊子/gomi_product.xml
  https://www.city.minato.tokyo.jp/gomi_product.xml
  （区の「家庭から出る資源・ごみ」のページの「garbage file xml」。五十音別検索のページ（/jigyoukeikaku/kurashi/gomi/kate/a/index.html など）は
   このファイルを読んで表示している。品目ごとのページには、品名と分別区分しか書かれていない）
1品目＝<page>：page_title（品名）・ruby_title（読み）・disposal_link_title（分別区分）・disposal_link_url（区分の説明のページ）。
"""
import html as H
import json
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import munis as M  # noqa: E402

URL = "https://www.city.minato.tokyo.jp/gomi_product.xml"
SITE = "https://www.city.minato.tokyo.jp"
# 分別区分（区の五十音別検索の区分）→ アプリの区分（city.js の cats）
CATS = {"可燃ごみ": "可燃", "不燃ごみ": "不燃", "資源・プラスチック": "プラ", "資源(古紙)": "古紙",
        "資源(ペットボトル)": "ペット", "資源(びん・かん)": "びんかん", "粗大ごみ": "粗大",
        "区で収集できないもの": "×", "在宅医療廃棄物": "他"}


def nfkc(s):
    return unicodedata.normalize("NFKC", H.unescape(s)).strip()


def main():
    m = M.munis(["13103"])[0]
    p = m.src_dir / "分別の冊子" / "gomi_product.xml"
    if "--download" in sys.argv:
        raw = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
        p.write_bytes(raw)
    t = p.read_text(encoding="utf-8")
    items, unknown, seen = [], [], set()
    for pg in re.findall(r"<page>(.*?)</page>", t, re.S):
        d = {k: nfkc(v) for k, v in re.findall(r"<(\w+)>(.*?)</\1>", pg, re.S)}
        name, kubun, url = d.get("page_title", ""), d.get("disposal_link_title", ""), d.get("disposal_link_url", "")
        if not name or not kubun:
            raise SystemExit(f"gomi_product.xml の形がかわりました：{d}")
        c = CATS.get(kubun)
        if not c and kubun.startswith("その他"):
            c = "他"              # 「その他(乾電池)」「その他(危険物・その他の処理困難物)」など：出し方は区の説明のページ
        if not c:
            unknown.append(f"{name}（{kubun}）")
            continue
        note = f"区の分別区分は「{kubun}」" if c == "他" else ""
        if (name, c) in seen:
            continue
        seen.add((name, c))
        y = re.sub(r"\(.*?\)|（.*?）", "", d.get("ruby_title") or "").strip()
        it = {"n": name, "c": c, "y": y or name}
        if note:
            it["d"] = f"{note}。出し方は区のページ（{SITE}{url}）を見る" if url else note
        items.append(it)
    if unknown:
        raise SystemExit("アプリの区分に当てはまらない分別区分があります（CATS に足す）：" + "、".join(unknown))
    if len(items) < 150:
        raise SystemExit(f"品目が {len(items)} しか読めません（178 ほどのはず）")
    items.sort(key=lambda x: x["y"])
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    (m.data_dir / "items.js").write_text(
        f"// 東京都 港区（13103）の品目検索のデータ（{len(items)}件）\n"
        "// 港区のページ「資源とごみ五十音別検索」のデータ（gomi_product.xml）。tools/munis/13_tokyo/13103_minato/make_items.py で作る\n"
        "// 1行に1品目：{n:品名, c:区分, y:読み, d:注意}\n"
        'gomiData("13103", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(f"品目 {len(items)}件 → {m.data_dir / 'items.js'}")


if __name__ == "__main__":
    main()
