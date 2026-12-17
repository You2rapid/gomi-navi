"""東京都 渋谷区（13113）：区のページ「ごみの品目別分別一覧（50音順）」の表から品目検索のデータ（items.js）を作る。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/13_tokyo/13113_shibuya/make_items.py （--download で区のページを取り直す）
元：元データ/13_東京都/13113_渋谷区/分別の冊子/品目別分別一覧.html（あ行〜わ行の表：品名・分類・出し方・注意点）
  https://www.city.shibuya.tokyo.jp/kurashi/gomi/kateigomi/gomi_hinmoku.html
"""
import html as H
import json
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

URL = "https://www.city.shibuya.tokyo.jp/kurashi/gomi/kateigomi/gomi_hinmoku.html"
# 分類（区の一覧の書き方）→ アプリの区分（city.js の cats）と、注意の頭に足すこと
CATS = {"可燃ごみ": ("可燃", ""), "不燃ごみ": ("不燃", ""), "資源": ("資源", ""), "粗大ごみ": ("粗大", ""),
        "区では収集しません。": ("×", ""), "区で収集できないもの": ("×", ""),
        "拠点回収": ("拠点", ""), "個別": ("他", "清掃事務所に連絡して出す"),
        "拠点回収または可燃ごみ": ("可燃", "拠点回収もある"), "拠点回収または不燃ごみ": ("不燃", "拠点回収もある"),
        "拠点回収または資源": ("資源", "拠点回収もある")}


def clean(s):
    s = re.sub(r"<br\s*/?>|</p>|</li>", "\n", s)
    s = H.unescape(re.sub(r"<[^>]+>", "", s))
    s = unicodedata.normalize("NFKC", s).replace("　", " ")
    lines = [re.sub(r"\s+", " ", x).strip() for x in s.split("\n")]
    return [x for x in lines if x]


def main():
    m = M.munis(["13113"])[0]
    p = m.src_dir / "分別の冊子" / "品目別分別一覧.html"
    if "--download" in sys.argv:
        raw = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
        p.write_bytes(raw)
    t = p.read_text(encoding="utf-8")
    items, unknown, seen = [], [], set()
    for tb in re.findall(r"<table.*?</table>", t, re.S):
        trs = re.findall(r"<tr.*?</tr>", tb, re.S)
        head = [" ".join(clean(c)) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", trs[0], re.S)] if trs else []
        if head[:2] != ["品名", "分類"]:
            continue                    # 問い合わせ先の表など
        for tr in trs[1:]:
            cs = [clean(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]
            if len(cs) == 2:
                cs.append([])
            if len(cs) != 3:
                raise SystemExit(f"品目の表の形がかわりました：{cs}")
            name = "".join(cs[0])
            kubun = "".join(cs[1])
            note = "".join(x if x[-1] in "。）)」" else x + "。" for x in cs[2] if x not in ("-", "－"))
            if kubun not in CATS:
                unknown.append(f"{name}（{kubun}）")
                continue
            c, head_note = CATS[kubun]
            if (name, c) in seen:
                continue
            seen.add((name, c))
            it = {"n": name, "c": c, "y": kana.yomi(re.sub(r"\(.*?\)", "", name).strip() or name)}
            d = "。".join(x.rstrip("。") for x in (head_note, note) if x)
            if d:
                it["d"] = d
            items.append(it)
    if unknown:
        raise SystemExit("アプリの区分に当てはまらない分類があります（CATS に足す）：" + "、".join(unknown))
    if len(items) < 180:
        raise SystemExit(f"品目が {len(items)} しか読めません（210 ほどのはず）")
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    (m.data_dir / "items.js").write_text(
        f"// 東京都 渋谷区（13113）の品目検索のデータ（{len(items)}件）\n"
        "// 渋谷区のページ「ごみの品目別分別一覧（50音順）」の表。tools/munis/13_tokyo/13113_shibuya/make_items.py で作る\n"
        "// 1行に1品目：{n:品名, c:区分, y:読み, d:注意}\n"
        'gomiData("13113", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(f"品目 {len(items)}件 → {m.data_dir / 'items.js'}")


if __name__ == "__main__":
    main()
