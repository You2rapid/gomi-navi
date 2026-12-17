"""東京都 府中市（13206）：市のページ「ごみ・資源物分別表」（ア行〜ヤ・ラ・ワ行・A〜）から品目検索のデータ（items.js）を作る。

使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/13_tokyo/13206_fuchu/make_items.py （--download で市のページを取り直す）
元：元データ/13_東京都/13206_府中市/分別の冊子/分別表_<行>.html（8ページ。表：品目名・分別区分・出し方のポイント）
  https://www.city.fuchu.tokyo.jp/kurashi/gomirisaikuru/bunbetu_calendar/gomishigenbunbetuhyo.html
品目のオープンデータ（東京都オープンデータカタログ「ゴミの分別方法一覧」132063_garbage_separation.csv、2024-09）もあるが、
市のページ（2026-11-20 更新）のほうが新しい（「リチウム」（リチウムイオン電池）の区分ができ、品目が 1542 → 1581）ので、市のページを使う。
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

BASE = "https://www.city.fuchu.tokyo.jp/kurashi/gomirisaikuru/bunbetu_calendar/"
PAGES = {"ア行": "gomijitena", "カ行": "gomijitenka", "サ行": "gomijitensa", "タ行": "gomijitenta",
         "ナ行": "gomijitenna", "ハ行": "gomijitenha", "マ行": "gomijitenma", "ヤラワ行": "gomijitenyarawa"}
# 分別区分（市の分別表の凡例）→ アプリの区分（city.js の cats）
CATS = {"燃やす": "燃やす", "燃やすごみ(少量のみ)": "燃やす", "燃やさない": "燃やさない", "プラ": "プラ",
        "新聞": "新聞", "段ボール": "段ボール", "紙パック": "紙パック", "雑誌・雑がみ": "雑誌", "古布": "古布",
        "びん": "びん", "かん": "かん", "ペットボトル": "ペット", "スプレー缶・ライター": "スプレー",
        "リチウム": "リチウム", "有害": "有害", "落ち葉下草": "落ち葉", "せん定した枝": "枝", "おむつ": "おむつ",
        "廃油": "廃油", "粗大": "粗大", "その他": "×"}
NOTE_HEAD = {"燃やすごみ(少量のみ)": "少量のみ燃やすごみ"}


def clean(s):
    s = re.sub(r"<br\s*/?>|</p>|</li>", "\n", s)
    s = H.unescape(re.sub(r"<[^>]+>", "", s)).replace("　", " ")
    s = unicodedata.normalize("NFKC", s)
    lines = [re.sub(r"\s+", " ", x).strip() for x in s.split("\n")]
    lines = [x for x in lines if x]
    return "".join(x if x[-1] in "。）)」" or i == len(lines) - 1 else x + "。" for i, x in enumerate(lines))


def yomi(name):
    """品名の読み（【】・（）の中の説明はのぞく）"""
    base = re.sub(r"【.*?】|\(.*?\)", "", name).strip() or name
    return kana.yomi(base)


def main():
    m = M.munis(["13206"])[0]
    src = m.src_dir / "分別の冊子"
    if "--download" in sys.argv:
        for k, p in PAGES.items():
            raw = urllib.request.urlopen(urllib.request.Request(BASE + p + ".html", headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()
            (src / f"分別表_{k}.html").write_bytes(raw)
    items, unknown, seen = [], [], set()
    for k in PAGES:
        t = (src / f"分別表_{k}.html").read_text(encoding="utf-8")
        n0 = len(items)
        for tb in re.findall(r"<table.*?</table>", t, re.S):
            for tr in re.findall(r"<tr.*?</tr>", tb, re.S):
                cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)
                if len(cells) == 2:                 # 出し方のポイントのセルがない行がある（甚平など）
                    cells.append("")
                if len(cells) != 3:
                    raise SystemExit(f"分別表_{k}.html の表の形がかわりました：{cells}")
                name, kubun, note = (clean(x) for x in cells)
                if name == "品目名":
                    if kubun != "分別区分":
                        raise SystemExit(f"分別表_{k}.html の表の見出しがかわりました：{kubun}")
                    continue
                c = CATS.get(kubun)
                if not c:
                    unknown.append(f"{name}（{kubun}）")
                    continue
                if (name, c) in seen:
                    continue
                seen.add((name, c))
                d = [x for x in (NOTE_HEAD.get(kubun, ""), note) if x]
                it = {"n": name, "c": c, "y": yomi(name)}
                if d:
                    it["d"] = "。".join(x.rstrip("。") for x in d)
                items.append(it)
        if len(items) == n0:
            raise SystemExit(f"分別表_{k}.html から品目が読めません")
    if unknown:
        raise SystemExit("アプリの区分に当てはまらない分別区分があります（CATS に足す）：" + "、".join(unknown))
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items]
    (m.data_dir / "items.js").write_text(
        f"// 東京都 府中市（13206）の品目検索のデータ（{len(items)}件）\n"
        "// 府中市のページ「ごみ・資源物分別表」（ア行〜ヤ・ラ・ワ行・A〜）の表。tools/munis/13_tokyo/13206_fuchu/make_items.py で作る\n"
        "// 1行に1品目：{n:品名, c:区分, y:読み, d:注意}\n"
        'gomiData("13206", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(f"品目 {len(items)}件 → {m.data_dir / 'items.js'}")


if __name__ == "__main__":
    main()
