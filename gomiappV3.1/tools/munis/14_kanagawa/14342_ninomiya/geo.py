"""神奈川県 二宮町（14342）：e-Stat の町丁・字 → アプリの地区（ごみ収集カレンダーの5地区）。

このファイルのきまり（tools/build_geo.py から使う）:
  town_info(towns, cal) … e-Stat の町丁ごとに、アプリの地区との対応を返す（c：地区の候補の番号の一覧）
  extra(cal)            … 自治体ぜんたいの追加データ（なければ {}）
  search_words(cal)     … 検索用の町名に足す呼び名 {呼び名: [地区の番号, …]}
地図（KML）：元データ/14_神奈川県/14342_二宮町/地図/r2ka14342.kml

町のページ「ごみ収集カレンダー」の地区の名前（ごみ置場の住所）のとおり：
  一色・緑が丘 → 一色・緑が丘、中里 → 中里、百合が丘・松根 → 百合が丘・松根・二宮（JR北側）、
  富士見が丘 → 富士見が丘・二宮（JR南側）、山西・川匂 → 山西・川匂。
  ・二宮は JR東海道線の北側と南側で地区が分かれる。e-Stat の二宮は1つの区域なので候補2つ。
"""
import re

TOWN_SEARCH = True
MAP = {
    "一色": ["一色・緑が丘"], "緑が丘": ["一色・緑が丘"],
    "中里": ["中里"],
    "百合が丘": ["百合が丘・松根・二宮（JR北側）"], "松根": ["百合が丘・松根・二宮（JR北側）"],
    "富士見が丘": ["富士見が丘・二宮（JR南側）"],
    "二宮": ["百合が丘・松根・二宮（JR北側）", "富士見が丘・二宮（JR南側）"],
    "山西": ["山西・川匂"], "川匂": ["山西・川匂"],
}


def town_info(towns, cal):
    idx = {a["n"]: i for i, a in enumerate(cal["areas"])}
    out, miss = [], []
    for t in towns:
        base = re.sub(r"[一二三四五六七八九]丁目$", "", t["name"])
        if base not in MAP:
            miss.append(t["name"])
        out.append({"c": [idx[n] for n in MAP.get(base, [])]})
    if miss:
        raise ValueError(f"二宮町：地区が決まらない町丁 {miss}")
    return out


def extra(cal):
    return {}


def search_words(cal):
    return {}
