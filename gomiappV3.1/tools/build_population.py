"""全国の都道府県・市区町村の人口の表を作る（管理アプリ＝状況一覧 status.py で、人口を出すため。アプリでは使わない）。

使い方（gomi フォルダで実行）:
  python gomiappV3.1/tools/build_population.py              ← 元データにある Excel から作る
  python gomiappV3.1/tools/build_population.py --download   ← e-Stat から Excel をダウンロードしてから作る

元のデータ：総務省統計局「令和2年国勢調査 都道府県・市区町村別の主な結果」（e-Stat、Excel）
  https://www.e-stat.go.jp/stat-search/files?page=1&layout=datalist&toukei=00200521&tstat=000001049104&cycle=0&tclass1=000001049105&tclass2val=0
  保存先：元データ/全国/人口/r2_major.xlsx
  政府統計の利用規約（政府標準利用規約 第2.0版。出典を書けば加工・公開してよい）にしたがって使う。

できるもの:
  gomiappV3.1/tools/lib/population.json
    "source": 出典, "year": 調査の年
    "pop": {コード5けた: 人口}   ← 都道府県は "01000" の形、市区町村は自治体コード（政令指定都市は市と区の両方）
"""
import html
import json
import re
import sys
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "元データ" / "全国" / "人口" / "r2_major.xlsx"
OUT = Path(__file__).resolve().parent / "lib" / "population.json"
URL = "https://www.e-stat.go.jp/stat-search/file-download?statInfId=000032143614&fileKind=0"
SOURCE = "総務省統計局「令和2年国勢調査 都道府県・市区町村別の主な結果」（e-Stat）"


def read_sheet(path):
    """Excel の1枚目のシートを、行ごとの {列: 値} にする（openpyxl を使わずに読む）"""
    z = zipfile.ZipFile(path)
    ss = [html.unescape(re.sub(r"<rPh.*?</rPh>|<[^>]+>", "", s, flags=re.S))
          for s in re.findall(r"<si>(.*?)</si>", z.read("xl/sharedStrings.xml").decode("utf-8"), re.S)]
    x = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
    for row in re.findall(r"<row [^>]*>(.*?)</row>", x, re.S):
        out = {}
        for col, attrs, inner in re.findall(r'<c r="([A-Z]+)\d+"([^>]*?)(?:/>|>(.*?)</c>)', row, re.S):
            m = re.search(r"<v>(.*?)</v>", inner or "")
            v = m.group(1) if m else ""
            if 't="s"' in attrs and v:
                v = ss[int(v)]
            out[col] = v
        yield out


def main():
    if "--download" in sys.argv:
        SRC.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
            SRC.write_bytes(r.read())
        print("ダウンロードしました:", SRC)
    if not SRC.exists():
        sys.exit(f"{SRC} がありません。--download を付けて動かしてください")
    pop = {}
    for r in read_sheet(SRC):
        m = re.match(r"(\d{5})_", r.get("B", ""))
        if m and re.fullmatch(r"\d+", r.get("E", "")):
            pop[m.group(1)] = int(r["E"])
    if pop.get("00000", 0) < 100_000_000 or len(pop) < 1900:
        sys.exit(f"読み取りがおかしいようです（{len(pop)} 行、全国 {pop.get('00000')}）")
    OUT.write_text(json.dumps({"source": SOURCE, "year": 2020, "pop": pop}, ensure_ascii=False, separators=(",", ":")) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"作りました: {OUT}（{len(pop):,} 行、全国 {pop['00000']:,} 人）")


if __name__ == "__main__":
    main()
