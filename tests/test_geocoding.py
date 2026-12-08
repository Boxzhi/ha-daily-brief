import sys
import types
from pathlib import Path
package=types.ModuleType("daily_brief")
package.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components"/"daily_brief")]
sys.modules.setdefault("daily_brief",package)
from daily_brief.geocoding import normalize_results, RESULT_COUNT

def test_admin_order_and_duplicate_names():
    raw={"id":1,"name":"临川区","country":"中国","admin1":"江西省","admin2":"抚州市","admin3":"临川区","admin4":"临川区","latitude":28,"longitude":116,"feature_code":"ADM3"}
    rows=normalize_results({"results":[raw,raw,{**raw,"id":2,"admin1":"其他省","latitude":29}]})
    assert len(rows)==2
    assert rows[0]["administration"]=="中国 · 江西省 · 抚州市"
    assert rows[0]["label"]=="中国 · 江西省 · 抚州市 · 临川区"
    assert rows[0]["feature_code"]=="ADM3"
    assert rows[1]["id"]==2

def test_no_feature_type_filter_and_invalid_coordinates():
    raw={"name":"示例地点","latitude":28,"longitude":116}
    rows=normalize_results({"results":[{**raw,"id":1,"feature_code":"S.MALL"},{**raw,"id":2,"latitude":91},{**raw,"id":3,"longitude":None},{**raw,"id":4,"name":""}]})
    assert len(rows)==1 and rows[0]["label"]=="示例地点"
    assert normalize_results({})==[]
    assert len(normalize_results({"results":[{**raw,"id":i} for i in range(100)]}))==RESULT_COUNT
