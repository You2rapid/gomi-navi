"""千葉県 柏市（沼南地域）（12217s）：e-Stat の町丁 → アプリの地区。柏地域（12217）の geo.py と同じ決まりで作る（そちらの説明を見る）。
地図（KML）は 元データ/12_千葉県/12217s_柏市（沼南地域）/地図/r2ka12217s.kml（柏市全体の地図を 12217_kashiwa/split_kml.py で分けたもの）。
"""
import importlib.util
from pathlib import Path

_f = Path(__file__).resolve().parents[1] / "12217_kashiwa" / "geo.py"
_spec = importlib.util.spec_from_file_location("kashiwa_geo_for_shonan", _f)
_g = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_g)
_g.NAME = "柏市（沼南地域）"

TOWN_SEARCH = _g.TOWN_SEARCH
town_info = _g.town_info
extra = _g.extra
search_words = _g.search_words
