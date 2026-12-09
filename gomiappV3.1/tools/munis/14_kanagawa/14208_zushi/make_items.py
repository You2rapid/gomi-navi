"""神奈川県 逗子市（14208）：品目検索のデータ（items.js）を作る。

元：市のページ「ごみと資源物の分別一覧表」の頭文字ごとのページ（あ〜わ。表：品名・種別・留意点等）
    https://www.city.zushi.kanagawa.jp/kurashi/gomirecycle/1002014/1002031/index.html
    → 元データ/14_神奈川県/14208_逗子市/品目/<ページ番号>.html
  逗子市には品目のオープンデータがない（県のカタログ・BODIK にない。2026-12-10）。

種別はアプリの区分に置きかえる（TO_CAT）。
  ・「指定品目」（ゴルフクラブ・傘など長いもの）は、市の表のとおり「5本まで指定ごみ袋を巻いて不燃ごみの日」なので不燃ごみにして、注意に「指定品目」と書く。
  ・「大型粗大ごみ」（1m以上）は粗大ごみにして、注意に書く。
  ・新聞・雑誌・ミックスペーパー・布類・缶・家庭金物などは、市の収集ではなく「集団資源回収」（地域の団体が集める）なので「集団」。
  ・種別の欄が品名になっている行（「人形ケース（アクリル製）」）は、市の表のまちがいと思われるので入れない（SKIP。README の人がやることに書いた）。
使い方（gomi フォルダで）：python gomiappV3.1/tools/munis/14_kanagawa/14208_zushi/make_items.py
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

SRC = M.SOURCES / "14_神奈川県" / "14208_逗子市" / "品目"
TO_CAT = {"燃やすごみ": "もえる", "生ごみ": "生", "不燃ごみ": "不燃", "指定品目": "不燃", "ペットボトル": "ペット", "容器包装プラスチック": "プラ",
          "あきびん": "びん", "草・葉・植木": "草", "危険有害ごみ": "有害", "小型家電": "小型", "粗大ごみ": "粗大", "大型粗大ごみ": "粗大",
          "家庭金物": "集団", "ミックスペーパー": "集団", "布類": "集団", "スチール缶": "集団", "アルミ缶": "集団", "雑誌": "集団",
          "新聞": "集団", "ダンボール": "集団", "飲料用紙パック": "集団",
          "収集不可": "×", "家電4品目": "×", "拠点回収": "×"}
NOTE_HEAD = {"指定品目": "指定品目。", "大型粗大ごみ": "大型粗大ごみ（1m以上）。", "家電4品目": "家電4品目（家電リサイクル）。", "拠点回収": "拠点回収。"}
SKIP = {"人形ケース（アクリル製）"}


def cell(x):
    x = H.unescape(re.sub(r"<[^>]+>", "", x)).replace("\xa0", " ")
    x = "".join(c if c in "（）" else unicodedata.normalize("NFKC", c) for c in x)
    return re.sub(r"\s+", "", x.replace("(", "（").replace(")", "）"))


def read_rows():
    idx = (SRC / "分別一覧表.html").read_text(encoding="utf-8")
    pages = list(dict.fromkeys(re.findall(r"1002031/(\d+)\.html", idx)))
    if len(pages) < 40:
        raise SystemExit(f"分別一覧表のページが {len(pages)} しかありません")
    rows = []
    for pg in pages:
        t = (SRC / f"{pg}.html").read_text(encoding="utf-8")
        tables = re.findall(r"<table.*?</table>", t, re.S)
        if len(tables) != 1:
            raise SystemExit(f"{pg}.html：表が {len(tables)} あります")
        for tr in re.findall(r"<tr.*?</tr>", tables[0], re.S):
            c = [cell(x) for x in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            if c[:2] == ["品名", "種別"]:
                continue
            if len(c) != 3:
                raise SystemExit(f"{pg}.html：列が3つでない行 {c}")
            rows.append(c + [pg])
    return rows


def items():
    out, seen = [], set()
    for name, kind, note, pg in read_rows():
        if name in SKIP:
            continue
        if kind not in TO_CAT:
            raise SystemExit(f"{pg}.html「{name}」：種別「{kind}」が TO_CAT にありません")
        app = TO_CAT[kind]
        note = NOTE_HEAD.get(kind, "") + ("" if app != "集団" else f"集団資源回収（{kind}）。") + note
        note = note.replace("ページ下部「市では収集・処理できないもの」をご参照ください。", "市では収集・処理できない（購入店・販売店へ）。")
        if note and note[-1] not in "。）」":
            note += "。"
        if (name, app) in seen:
            continue
        seen.add((name, app))
        base = re.sub(r"^（[^）]*）", "", name)
        y = kana.yomi(re.split(r"（", base)[0] or base).replace(" ", "")
        out.append([name, app, y, note] if note else [name, app, y])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["14208"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 逗子市（14208）の品目検索のデータ（{len(out)}件）\n"
        "// 逗子市のページ「ごみと資源物の分別一覧表」から。tools/munis/14_kanagawa/14208_zushi/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14208", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
