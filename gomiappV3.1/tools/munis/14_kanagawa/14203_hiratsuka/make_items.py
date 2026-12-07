"""神奈川県 平塚市（14203）：品目検索のデータ（items.js）を作る。

元：市のページ「これは何のごみ？迷ったらまず見よう！！」（品物の50音順の表。列：行・品名・種別）
    https://www.city.hiratsuka.kanagawa.jp/kankyo/page-c_01344.html
    → 元データ/14_神奈川県/14203_平塚市/分別の冊子/これは何のごみ.html
  平塚市には品目のオープンデータがない（市のサイトにオープンデータのページがなく、県のカタログにもない。
  ごみ分別アプリ「さんあ～る」のデータも公開なし。2026-12-07）。

  ・「種別」の頭の言葉（可燃ごみ・不燃ごみ・古紙類（資源再生物）…）でアプリの区分を決め、うしろの（ ）の文を注意にする。
  ・資源再生物（古紙類・空き缶類・金属・ビン・布類・廃食用油）は1つの区分「資源」にして、注意の頭に種類を書く。
使い方：python gomiappV3.1/tools/munis/14_kanagawa/14203_hiratsuka/make_items.py
"""
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import kana  # noqa: E402
import munis as M  # noqa: E402

SRC = M.SOURCES / "14_神奈川県" / "14203_平塚市" / "分別の冊子" / "これは何のごみ.html"
# 種別の頭 → (アプリの区分, 注意の頭)
CAT = [("不燃ごみ又は処理困難物", "不燃", "不燃ごみか処理困難物。"),
       ("可燃ごみ", "可燃", ""), ("不燃ごみ", "不燃", ""),
       ("古紙類", "資源", "古紙類"), ("空き缶類", "資源", "空き缶類"), ("金属", "資源", "金属"),
       ("ビン", "資源", "ビン"), ("布類", "資源", "布類"), ("廃食用油", "資源", "廃食用油"),
       ("ペットボトル", "ペット", ""), ("容器包装プラスチック", "プラ", ""),
       ("有害ごみ", "有害", ""), ("乾電池およびコイン型電池", "有害", "乾電池・コイン型電池。"),
       ("粗大ごみ", "粗大", ""), ("剪定枝", "剪定", ""), ("小型家電", "小型", ""),
       ("家電リサイクル", "家電", ""), ("リサイクル", "他", ""),
       ("処理困難物", "×", ""), ("産業廃棄物", "×", "産業廃棄物。")]

# 市の表の（ ）の数が合わない行（読みやすく直した）
FIX = {"パソコン": "認定事業者（リネットジャパンリサイクル株式会社）へ回収依頼か、各メーカーへお問い合わせください"}


def cell(s):
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    s = unicodedata.normalize("NFKC", s).replace("(", "（").replace(")", "）")
    return re.sub(r"\s+", " ", s).strip()


def note_of(head, rest):
    """種別の頭のうしろの文 → 注意"""
    # リンクの注（「（外部リンク、JBRCのホームページ）（新しいウィンドウで開く）」など）はのぞく
    rest = re.sub(r"（新しいウィンドウで開く）|（外部リンク[^（）]*）", "", rest).replace("（注意）", "。")
    # いちばん外の（ ）をはずして、文を「。」でつなぐ（「（乾電池ボックスに入れてください）（注意）不燃ごみと同じ収集日です」など）
    # 文のとちゅうの（ ）（「充電式電池（ニカド電池…）は」など）はそのまま
    parts, buf, stack = [], "", []
    for ch in rest:
        if ch == "（":
            group = not stack and not buf.strip()
            stack.append(group)
            if not group:
                buf += ch
        elif ch == "）" and stack:
            if stack.pop():
                parts.append(buf)
                buf = ""
            else:
                buf += ch
        else:
            buf += ch
    parts.append(buf)
    parts = [p.strip() for p in parts if p.strip() and not p.strip().endswith("のページ")]   # リンクの文字（「…に参加しますのページ」）はのぞく
    if parts and re.fullmatch(r"資源再生物[。、]?", parts[0]):
        parts = parts[1:]
    elif parts:
        parts[0] = re.sub(r"^資源再生物[。、]", "", parts[0])
    rest = "".join(p if p.endswith(("。", "、")) or i == len(parts) - 1 else p + "。" for i, p in enumerate(parts))
    rest = re.sub(r"\s*([（）。、])\s*", r"\1", rest)
    rest = re.sub(r"。+", "。", rest)
    if head and head[-1] not in "。" and rest:
        return f"{head}。{rest}"
    return head + rest


def items():
    t = SRC.read_text(encoding="utf-8")
    out, seen = [], set()
    for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        cells = [cell(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
        if len(cells) == 3:
            cells = cells[1:]
        if len(cells) != 2 or cells[1] == "種別":
            continue
        name, kind = cells
        hit = next(((k, app, head) for k, app, head in CAT if kind.startswith(k)), None)
        if not hit:
            raise SystemExit(f"種別が分かりません：{name} → {kind}")
        k, app, head = hit
        note = FIX.get(name) or note_of(head, kind[len(k):])
        if (name, app) in seen:
            continue
        seen.add((name, app))
        y = kana.yomi(re.split(r"[（(]", name)[0] or name).replace(" ", "")
        out.append([name, app, y, note] if note else [name, app, y])
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["14203"])[0]
    out = items()
    rows = [json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out]
    path = m.data_dir / "items.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"// 神奈川県 平塚市（14203）の品目検索のデータ（{len(out)}件）\n"
        "// 平塚市のページ「これは何のごみ？迷ったらまず見よう！！」（50音順の表）。tools/munis/14_kanagawa/14203_hiratsuka/make_items.py で作る\n"
        "// 1行に1品目：[品名, 区分, 読み, 注意]\n"
        'gomiData("14203", "items", /*ITEMS-START*/[\n' + ",\n".join(rows) + "\n]/*ITEMS-END*/);\n",
        encoding="utf-8", newline="\n")
    print(len(out), "件 →", path, path.stat().st_size, "bytes")
