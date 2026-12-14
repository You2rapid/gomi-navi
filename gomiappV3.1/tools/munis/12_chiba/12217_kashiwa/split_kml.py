"""千葉県 柏市：e-Stat の町丁・字の境界（柏市全体の r2ka12217.kml）を、柏地域と沼南地域の2つに分ける。

柏市は、アプリでは柏地域（12217）と沼南地域（12217s）の2つの市町村にしたので、「今いる場所から探す」の地図も2つに分ける。
  ・どちらの地域かは、市の「ごみ収集日チェック」の住所の表（gomi.csv）の対象地域（1＝柏地域、2＝沼南地域）の町名で決める
    （丁目をとった町名でくらべる。「泉」は沼南地域、「泉町」は柏地域）。
  ・沼南地域の町名は表に全部ある（旧沼南町の大字・町名 26）。表にない e-Stat の小さな字（上利根・新十余二・戸張新田・飛地など）は、
    沼南地域ではないので柏地域の地図に入れる（地区の候補はなし。geo.py）。両方の地域にある町名があれば止める。
  ・町丁ごとの人口（国勢調査 令和2年。KML の JINKO）を地域ごとに足して出す（状況一覧の人口の参考）。

入力：元データ/12_千葉県/12217_柏市（柏地域）/地図/r2ka12217_柏市全体.kml（e-Stat からダウンロードしたもの）
出力：元データ/12_千葉県/12217_柏市（柏地域）/地図/r2ka12217.kml、元データ/12_千葉県/12217s_柏市（沼南地域）/地図/r2ka12217s.kml
使い方：python gomiappV3.1/tools/munis/12_chiba/12217_kashiwa/split_kml.py
"""
import re
import sys
from pathlib import Path


def _load_common():
    """柏地域・沼南地域の共通の部品（12217_kashiwa/kashiwa_common.py）を読む。
    このフォルダを sys.path に入れると、calendar.py・geo.py が Python の同じ名前のモジュールのかわりに読まれてしまうので、ファイルの場所で読む"""
    import importlib.util
    if "kashiwa_common" not in sys.modules:
        f = Path(__file__).resolve().parents[1] / "12217_kashiwa" / "kashiwa_common.py"
        spec = importlib.util.spec_from_file_location("kashiwa_common", f)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["kashiwa_common"] = mod
        spec.loader.exec_module(mod)
    return sys.modules["kashiwa_common"]


K = _load_common()


SRC = Path(__file__).resolve().parents[5] / "元データ" / "12_千葉県"
KASHIWA = SRC / "12217_柏市（柏地域）"
SHONAN = SRC / "12217s_柏市（沼南地域）"
KN = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def base(name):
    s = re.sub(r"^大字", "", K.loose(name))
    return re.sub(r"(?:[一二三四五六七八九十]+|\d+(?:[～~〜]\d+)?)丁目$", "", s)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    full = KASHIWA / "地図" / "r2ka12217_柏市全体.kml"
    text = full.read_text(encoding="utf-8")
    region = {}
    for r in K.read_gomi_csv(KASHIWA / "2026年度"):
        b = base(r["town"])
        if r["area"] not in ("柏地域", "沼南地域"):
            continue                       # 対象地域の空の行（豊四季台1丁目 1番）は、同じ町名のほかの行で決める
        if region.get(b, r["area"]) != r["area"]:
            raise SystemExit(f"gomi.csv：{b} が柏地域と沼南地域の両方にあります")
        region[b] = r["area"]
    head, rest = text.split("<Placemark", 1)
    marks = ["<Placemark" + p for p in rest.split("<Placemark")]
    tail = ""
    m = re.search(r"</Placemark>(\s*</Folder>.*|\s*</Document>.*)$", marks[-1], re.S)
    if m:
        tail = m[1]
        marks[-1] = marks[-1][:m.start(1)]
    out = {"柏地域": [], "沼南地域": []}
    pop = {"柏地域": 0, "沼南地域": 0}
    miss = []
    for pm in marks:
        name = re.search(r'<SimpleData name="S_NAME">([^<]*)<', pm)
        name = name[1] if name else ""
        jinko = re.search(r'<SimpleData name="JINKO">([^<]*)<', pm)
        if not name:
            out["柏地域"].append(pm)                       # 名前のない区画（水面など）。柏地域の地図に入れる（build_geo で使われない）
            continue
        a = region.get(base(name))
        if not a:
            miss.append(name)
            a = "柏地域"
        out[a].append(pm)
        pop[a] += int(float(jinko[1])) if jinko and jinko[1].strip() else 0
    if miss:
        print(f"gomi.csv にない町名（沼南地域の町名ではないので柏地域へ。地区の候補なし）：{'・'.join(sorted(set(miss)))}")
    (KASHIWA / "地図" / "r2ka12217.kml").write_text(head + "".join(out["柏地域"]) + tail, encoding="utf-8")
    (SHONAN / "地図").mkdir(parents=True, exist_ok=True)
    (SHONAN / "地図" / "r2ka12217s.kml").write_text(head + "".join(out["沼南地域"]) + tail, encoding="utf-8")
    for a in out:
        print(f"{a}：町丁 {len(out[a])}・人口（令和2年国勢調査）{pop[a]:,}")


if __name__ == "__main__":
    main()
