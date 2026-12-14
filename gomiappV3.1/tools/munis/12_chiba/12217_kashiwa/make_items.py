"""千葉県 柏市（柏地域）（12217）：品目検索のデータ（items.js）を作る。

元：市の「ごみ分別便利ガイド（柏地域）」の品目（区分ごとのページの CSV。/documents/9049/import.csv）
    → 元データ/12_千葉県/12217_柏市（柏地域）/分別の冊子/柏地域_import.csv
    列 page_title（品名）・sorting_type（「ページ|区分」）・important_point（注意）・status（公開中だけ使う）。
  ・区分：可燃ごみ・不燃ごみ・資源品（金属類・古着古布類・空カン類 など）・容器包装プラスチック類・有害ごみ・粗大ごみ・小型家電、
    収集できないごみ・収集できないもの・在宅医療系廃棄物はアプリの「×」。
  ・「資源品（金属類）」などは区分を資源品にして、注意の頭に市の区分の名前を書く。「不燃ごみ、小型家電」は不燃ごみにして注意の頭に書く。
  ・読みは品名から作った（kana.yomi）。
使い方：python gomiappV3.1/tools/munis/12_chiba/12217_kashiwa/make_items.py
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import munis as M  # noqa: E402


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


def catmap(kind):
    k = kind.replace("，", "、").replace(",", "、")
    if k in ("収集できないごみ", "収集できないもの", "在宅医療系廃棄物"):
        return "×", ("在宅医療系廃棄物" if k == "在宅医療系廃棄物" else "")
    for c in ("可燃ごみ", "不燃ごみ", "容器包装プラスチック類", "有害ごみ", "粗大ごみ", "小型家電", "資源品"):
        if k.startswith(c):
            return c, ("" if k == c else k)
    return None


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    m = M.munis(["12217"])[0]
    out = K.read_items(m.src_dir / "分別の冊子" / "柏地域_import.csv", "1", catmap)
    if len(out) < 1000:
        raise SystemExit(f"品目が少なすぎます（{len(out)}）")
    K.write_items(m, out, "柏地域", "柏市「ごみ分別便利ガイド（柏地域）」の品目（市のサイトの CSV）。tools/munis/12_chiba/12217_kashiwa/make_items.py で作る")
