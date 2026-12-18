"""愛知県 名古屋市（23100）の品目検索のデータ（items.js）を作る。

元にしたもの：市のページ「ごみ・資源分別検索」https://www.city.nagoya.jp/kurashi/gomi/1012183/1035233.html の中の表
（列は「ごみ・資源の名称・分別区分・備考」。50音の見出しごとに44の表）。
  元データ/23_愛知県/23100_名古屋市/分別の冊子/分別検索.html に保存したものを読む（python make_items.py --download で取り直す）。
  分別区分は市の書き方のまま、city.js の区分につなぐ（下の CAT）。備考は市の文のまま注意に入れる（備考の中のリンクの名前だけ消す）。

市のオープンデータ「家庭ごみ・資源の５０音順分別早見表」（BODIK、CC BY 4.0）は令和7年5月のもので、
今の「ごみ・資源分別検索」より品目が少なく（1,227件）、約30品目の区分が古い（炊飯器・プリンター・ランドセルなどが「粗大ごみ」のまま）ので、
今の市のページから作った（README の「品目」）。

使い方（gomi フォルダで）: python gomiappV3.1/tools/munis/23_aichi/23100_nagoya/make_items.py [--download]
"""
import collections
import html as H
import json
import re
import sys
import unicodedata
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

URL = "https://www.city.nagoya.jp/kurashi/gomi/1012183/1035233.html"
SRC = HERE.parents[5] / "元データ" / "23_愛知県" / "23100_名古屋市" / "分別の冊子" / "分別検索.html"
HEAD = ["ごみ・資源の名称", "分別区分", "備考"]
# 市の分別区分 → city.js の区分
CAT = {
    "可燃ごみ": "可燃", "発火性危険物": "発火", "不燃ごみ": "不燃", "粗大ごみ【事前申込制】": "粗大",
    "プラスチック資源": "プラ", "電池類": "電池", "紙製容器包装・雑がみ": "紙製", "ペットボトル": "ペット",
    "空きびん": "空きびん", "空き缶": "空き缶", "紙パック": "紙パック", "小型家電": "小型家電", "充電式家電": "充電式",
    "蛍光管・水銀体温計・水銀温度計・水銀血圧計": "蛍光管", "食用油": "食用油", "その他": "その他",
}


def cell(s):
    s = re.sub(r"<a[^>]*>.*?</a>", "", s, flags=re.S)        # 備考の最後の「小型家電・充電式家電のリサイクル」などのリンクの名前
    s = H.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br[^>]*>", "", s)))
    return re.sub(r"\s+", " ", s).strip()


def items():
    t = SRC.read_text(encoding="utf-8")
    out = []
    for tb in re.findall(r"<table[^>]*>(.*?)</table>", t, re.S):
        head = [cell(c) for c in re.findall(r"<th[^>]*>(.*?)</th>", tb, re.S)]
        if head != HEAD:
            continue
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
            tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            if not tds:
                continue
            if len(tds) != 3:
                raise SystemExit(f"行が読めません：{cell(tr)}")
            name, how, note = (cell(x) for x in tds)
            if how not in CAT:
                raise SystemExit(f"分別区分「{how}」の区分がありません（{name}）")
            yomi = kana.yomi(re.sub(r"[（(].*?[）)]", "", name)) or kana.yomi(name)
            out.append([name, CAT[how], yomi] + ([note] if note else []))
    if len(out) < 1000:
        raise SystemExit(f"品目が少なすぎます（{len(out)}）")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--download" in sys.argv:
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        SRC.parent.mkdir(parents=True, exist_ok=True)
        SRC.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    m = M.munis(["23100"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 愛知県 名古屋市（23100）の品目検索のデータ（{len(out)}件）\n"
        "// 名古屋市のページ「ごみ・資源分別検索」の表。tools/munis/23_aichi/23100_nagoya/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("23100", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(collections.Counter(x[1] for x in out))
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
