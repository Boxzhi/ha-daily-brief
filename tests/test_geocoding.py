import sys
import types
from pathlib import Path
package=types.ModuleType("daily_brief")
package.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components"/"daily_brief")]
sys.modules.setdefault("daily_brief",package)
from daily_brief.geocoding import normalize_results, RESULT_COUNT


def test_qweather_admin_order_and_duplicate_names():
    raw={"id":"101240412","name":"临川","country":"中国","province":"江西省",
         "city":"抚州","latitude":27.9351,"longitude":116.31193}
    rows=normalize_results([raw,raw,{**raw,"id":"2","province":"其他省","latitude":29}])
    assert len(rows)==2
    assert rows[0]["administration"]=="江西省 · 抚州"
    assert rows[0]["label"]=="江西省 · 抚州 · 临川"
    assert rows[1]["id"]=="2"


def test_invalid_coordinates_and_limit():
    raw={"name":"示例地点","latitude":28,"longitude":116}
    rows=normalize_results([{**raw,"id":"1"},{**raw,"id":"2","latitude":91},
                            {**raw,"id":"3","longitude":None},{**raw,"id":"4","name":""}])
    assert len(rows)==1 and rows[0]["label"]=="示例地点"
    assert normalize_results({})==[]
    assert len(normalize_results([{**raw,"id":str(i)} for i in range(100)]))==RESULT_COUNT
