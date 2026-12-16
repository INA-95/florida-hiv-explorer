"""Step 3: compare HIV viral suppression rates between two groups of counties."""
import json
import math

import pandas as pd


def load_data():
    # FIPS codes are identifiers, so read them as text.
    return pd.read_csv("data/florida_hiv_continuum.csv", dtype={"fips": str})


def compare_suppression(data, year, group_a, group_b=None):
    # 해당 연도만 남기기
    rows = data[data["year"] == year]

    # 두 그룹 나누기
    in_a = rows["county"].isin(group_a)

    if group_b is None:
        in_b = ~in_a
    else:
        in_b = rows["county"].isin(group_b)

    # 그룹별 건수 더하기
    # n: 감염인 수 합계(pwh 열)
    # x: 억제된 인원 합계(suppressed 열)

    n_a = rows[in_a]["pwh"].sum()
    x_a = rows[in_a]["suppressed"].sum()
    n_b = rows[in_b]["pwh"].sum()
    x_b = rows[in_b]["suppressed"].sum()

    # 비율과 차이 계산
    # 억제율, 두 억제율 차이
    p_a = x_a / n_a
    p_b = x_b / n_b
    diff = p_a - p_b

    # 95% 신뢰구간
    se = (p_a*(1-(p_a))/n_a + p_b*(1-(p_b))/n_b ) ** 0.5
    ci_low = diff - 1.96 * se
    ci_high = diff + 1.96 * se 

    # z 검정
    p_pool = (x_a + x_b) / (n_a + n_b)
    se_pool = (p_pool*(1-p_pool) * (1/n_a + 1/n_b)) ** 0.5
    z = diff / se_pool
    p_value = math.erfc(abs(z) / math.sqrt(2))

    # 결과를 dict로 돌려주기 (4단계에서 JSON으로 LLM에 넘김)
    return {
        "year": year,
        "group_a": {
            "counties": group_a,
            "pwh": int(n_a),
            "suppressed": int(x_a),
            "rate": float(p_a),
        },
        "group_b": {
            "counties": "rest of Florida" if group_b is None else group_b,
            "pwh": int(n_b),
            "suppressed": int(x_b),
            "rate": float(p_b),
        },
        "difference": float(diff),
        "ci_95": [float(ci_low), float(ci_high)],
        "z": float(z),
        "p_value": p_value,
    }


if __name__ == "__main__":
    data = load_data()
    print(json.dumps(compare_suppression(data, 2024, ["Miami-Dade"]), indent=2))
    # Expected: -6.3 pp, 95% CI -6.9 to -5.7, z = -20.9
    print(json.dumps(compare_suppression(data, 2020, ["Miami-Dade"]), indent=2))
    # Expected: -8.6 pp
