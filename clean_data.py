"""Turn the Florida DOH county continuum sheets into one tidy CSV.

Usage: python clean_data.py <workbook.xlsx>
Output: data/florida_hiv_continuum.csv (one row per county per year)
"""
import sys
from pathlib import Path

import pandas as pd

YEARS = range(2020, 2025)

# Column positions in the sheet. The left block covers all persons with HIV (PWH).
# Names repeat in the right block (new diagnoses), so we select by position.
COLUMNS = {0: "county", 1: "pwh", 2: "in_care", 6: "retained", 8: "suppressed"}
COUNTS = ["pwh", "in_care", "retained", "suppressed"]

# County codes in FIPS order. They are the odd numbers 1-133, except that
# Dade (025) became Miami-Dade (086) in 1997.
FIPS_ORDER = """ALACHUA BAKER BAY BRADFORD BREVARD BROWARD CALHOUN CHARLOTTE CITRUS CLAY
COLLIER COLUMBIA MIAMI-DADE DESOTO DIXIE DUVAL ESCAMBIA FLAGLER FRANKLIN GADSDEN
GILCHRIST GLADES GULF HAMILTON HARDEE HENDRY HERNANDO HIGHLANDS HILLSBOROUGH HOLMES
INDIAN_RIVER JACKSON JEFFERSON LAFAYETTE LAKE LEE LEON LEVY LIBERTY MADISON MANATEE
MARION MARTIN MONROE NASSAU OKALOOSA OKEECHOBEE ORANGE OSCEOLA PALM_BEACH PASCO
PINELLAS POLK PUTNAM ST_JOHNS ST_LUCIE SANTA_ROSA SARASOTA SEMINOLE SUMTER SUWANNEE
TAYLOR UNION VOLUSIA WAKULLA WALTON WASHINGTON""".split()


def build_fips():
    names = [n.replace("_", " ") for n in FIPS_ORDER]
    fips = {n: f"12{code:03d}" for n, code in zip(names, range(1, 134, 2))}
    fips["MIAMI-DADE"] = "12086"
    return fips


def read_year(path, year):
    raw = pd.read_excel(path, sheet_name=f"County Continuum {year}", header=None, skiprows=5)
    df = raw[list(COLUMNS)].rename(columns=COLUMNS)
    state = df[df["county"] == "Florida"].iloc[0]
    df = df[df["county"].astype(str).str.endswith(" CO.")].copy()
    df["county"] = df["county"].str.removesuffix(" CO.").str.strip()
    df[COUNTS] = df[COUNTS].apply(pd.to_numeric, errors="coerce")  # "-" becomes missing
    df["year"] = year
    return df, state


def main(path):
    fips, frames = build_fips(), []
    for year in YEARS:
        df, state = read_year(path, year)
        df["fips"] = df["county"].str.replace("DE SOTO", "DESOTO").map(fips)
        assert len(df) == 67 and df["fips"].nunique() == 67, f"{year}: county mismatch"
        assert (df["suppressed"].dropna() <= df["pwh"].dropna()).all()
        gap = {c: int(state[c] - df[c].sum()) for c in COUNTS}
        print(year, "missing cells:", int(df[COUNTS].isna().sum().sum()), "| state minus counties:", gap)
        frames.append(df)
    out = pd.concat(frames)
    out["county"] = (out["county"].str.title()
                     .replace({"Desoto": "DeSoto", "De Soto": "DeSoto", "St Johns": "St. Johns", "St Lucie": "St. Lucie"}))
    out["pct_suppressed"] = (100 * out["suppressed"] / out["pwh"]).round(1)
    Path("data").mkdir(exist_ok=True)
    out[["year", "fips", "county", *COUNTS, "pct_suppressed"]].to_csv(
        "data/florida_hiv_continuum.csv", index=False)
    print("rows:", len(out))


if __name__ == "__main__":
    main(sys.argv[1])
