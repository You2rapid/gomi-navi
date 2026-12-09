"""神奈川県 海老名市（14215）：e-Stat の町丁 → アプリの地区（収集曜日の6つの地区の町名 27）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14215_海老名市/地図/r2ka14215.kml

  ・地区の町名は丁目のない町名（「大谷」「杉久保」など）。e-Stat の町丁の丁目をとって、いちばん長く頭が合う町名にする
    （「大谷北一丁目」→ 大谷、「杉久保南三丁目」→ 杉久保、「国分寺台一丁目」→ 国分寺台）。
"""
import re
import unicodedata

TOWN_SEARCH = True


def loose(s):
    return unicodedata.normalize("NFKC", s).replace("ヶ", "ケ")


def town_info(towns, cal):
    names = [loose(a["n"]) for a in cal["areas"]]
    out, miss = [], []
    for t in towns:
        n = re.sub(r"[一二三四五六七八九十]+丁目$", "", loose(t["name"]))
        hit = [i for i, a in enumerate(names) if n.startswith(a)]
        if hit:
            best = max(len(names[i]) for i in hit)
            hit = [i for i in hit if len(names[i]) == best]
        else:
            miss.append(t["name"])
        out.append({"c": hit})
    print(f"  海老名市：地区が決まらない町丁 {len(miss)}／{len(towns)}（{'・'.join(miss)}）")
    return out


def extra(cal):
    return {}


def search_words(cal):
    return {}
