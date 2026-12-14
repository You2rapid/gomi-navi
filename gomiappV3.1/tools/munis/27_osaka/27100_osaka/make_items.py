"""大阪府 大阪市（27100）：品目検索のデータ（items.js）を作る。

元：市のページ「品目別収集区分一覧表（50音順）」https://www.city.osaka.lg.jp/kankyo/page/0000201907.html
    → 元データ/27_大阪府/27100_大阪市/分別の冊子/hinmoku_50on.html（列：品目（素材など）・収集区分・ポイント）

  ・1つの品目に収集区分が2つ以上あるとき（rowspan。例：IHクッキングヒーター → 小型家電リサイクル回収（宅配便）と粗大ごみ）は、
    表のいちばん上の区分を品目の区分にして、ほかの区分とそのポイントを注意のうしろに「ほかに：粗大ごみ（…）」と書く。
  ・「収集区分」をアプリの区分にする（CAT）。「収集しません」のうち、ポイントに「家電リサイクル法」とあるものは「家電」にする。
  ・ポイントの中のリンクは文字だけ残す。「別ウィンドウで開く」の画像の文字は消す。
使い方：python gomiappV3.1/tools/munis/27_osaka/27100_osaka/make_items.py
"""
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "27_大阪府" / "27100_大阪市" / "分別の冊子" / "hinmoku_50on.html"

# 収集区分 → アプリの区分（city.js の cats）
CAT = {
    "普通ごみ": "普",
    "資源ごみ": "資",
    "プラスチック資源": "プ",
    "古紙・衣類": "古",
    "粗大ごみ": "粗大",
    "小型家電リサイクル回収": "小型",
    "小型家電リサイクル回収（宅配便）": "小型",
    "パソコンリサイクル回収": "小型",
    "リチウムイオン電池等の回収": "電池",
    "拠点回収": "拠点",
    "資源集団回収": "古",
    "家電リサイクル": "家電",
    "収集しません": "×",
}
# 区分の名前を注意の頭に足すもの（アプリの区分の名前だけではわからないもの）
HEAD = {
    "小型家電リサイクル回収（宅配便）": "小型家電リサイクル回収（宅配便）。",
    "パソコンリサイクル回収": "パソコンリサイクル回収（メーカー等）。",
    "資源集団回収": "資源集団回収（地域の回収）。",
}


def clean(s):
    s = re.sub(r'<span class="window">.*?</span>', "", s, flags=re.S)
    s = re.sub(r"<br\s*/?>", " ", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    return re.sub(r"\s+", " ", s.replace("　", " ")).strip()


def grid():
    """表 → [[品目, 区分, ポイント], …]（rowspan をほどく）"""
    t = SRC.read_text(encoding="utf-8")
    out, carry = [], {}
    for tb in re.findall(r"<table.*?</table>", t, re.S):
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tb, re.S):
            cells = re.findall(r"<t([hd])([^>]*)>(.*?)</t[hd]>", tr, re.S)
            row, col, k = [], 0, 0
            while col < 3:
                if col in carry and carry[col][0] > 0:
                    n, v = carry[col]
                    row.append(v)
                    carry[col] = (n - 1, v)
                    col += 1
                    continue
                if k >= len(cells):
                    break
                _, attr, body = cells[k]
                k += 1
                m = re.search(r'rowspan="(\d+)"', attr)
                rs = int(m[1]) if m else 1
                cs = re.search(r'colspan="(\d+)"', attr)
                v = clean(body)
                for _ in range(int(cs[1]) if cs else 1):
                    row.append(v)
                    if rs > 1:
                        carry[col] = (rs - 1, v)
                    col += 1
            out.append(row)
    return out


def yomi(name):
    return kana.yomi(re.split(r"[（(]", name)[0] or name)


def items():
    rows = [r for r in grid() if len(r) == 3 and r[0] != "品目（素材など）" and r[1] != "収集区分"]
    by = {}
    for name, how, note in rows:
        if not name or name == "*****":
            continue
        if how not in CAT:
            raise SystemExit(f"収集区分「{how}」の区分がありません（{name}）")
        by.setdefault(name, []).append((how, note))
    out = []
    for name, ways in by.items():
        how, note = ways[0]
        d = HEAD.get(how, "") + note
        others = [f"{h}（{n}）" if n else h for h, n in ways[1:] if (h, n) != (how, note)]
        if others:
            d += ("" if not d or d.endswith("。") else "。") + "ほかに：" + "／".join(others)
        c = CAT[how]
        if how == "収集しません" and "家電リサイクル法" in note:
            c = "家電"      # 家電リサイクル法の対象品目（エアコン・テレビ・冷蔵庫・冷凍庫・洗濯機・衣類乾燥機）
        out.append([name, c, yomi(name)] + ([d] if d else []))
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["27100"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 大阪府 大阪市（27100）の品目検索のデータ（{len(out)}件）\n"
        "// 大阪市のページ「品目別収集区分一覧表（50音順）」。tools/munis/27_osaka/27100_osaka/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("27100", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    import collections
    print(collections.Counter(x[1] for x in out))
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
