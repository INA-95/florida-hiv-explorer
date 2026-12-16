# Florida HIV Viral Suppression Explorer

Ask a question about HIV viral suppression in Florida counties in plain language. An LLM picks the right analysis, a two-proportion test computes the answer from the data, and the app shows the result with a county map.

> "Is viral suppression in Miami-Dade lower than in the rest of Florida?"
>
> In 2024, the viral suppression rate in Miami-Dade was 64.9%, which is 6.3 percentage points lower than the rest of Florida at 71.2%. The difference is statistically significant (95% CI: -6.9 to -5.7, p < 0.05).
>
> *(followed by a map of Florida with Miami-Dade outlined)*

This is a small prototype I built in a few days to learn the tools behind GenAI data explorers for public health: data cleaning, choropleth maps, tests of proportions, and LLM tool calling.

## How it works

```
question ──> LLM (gpt-4.1-mini) ──picks a tool and its arguments──> Python
                                                                    │
answer + map <── LLM writes the answer from the tool result <── result (JSON)
```

The LLM never computes or recalls numbers. It only chooses which tool to call and with which arguments; every number in an answer comes from a tool result. Each answer shows the tool calls behind it, so a reader can check where the numbers came from.

| Tool | What it does |
|---|---|
| `compare_suppression(year, group_a, group_b=None)` | Two-proportion z-test between two groups of counties. Without `group_b`, compares with the rest of Florida. Returns counts, rates, difference, 95% CI, z and p-value. |
| `show_map(year, highlight)` | County choropleth of the suppression rate, with chosen counties outlined. |

The system prompt adds a few rules: use 2024 if no year is given, report the 95% CI, flag groups with fewer than 100 people with HIV as unstable, and mention the COVID-19 caution for 2020 and 2021. If the model passes a county name that does not exist, it gets an error back and retries instead of the app crashing.

## Statistics

`stats.py` sums counts within each group before dividing. Averaging county percentages would give Liberty County (12 people with HIV) the same weight as Miami-Dade (30,074).

- **95% confidence interval** of the difference uses the unpooled standard error, since it estimates a difference that may not be zero.
- **z-test** uses the pooled proportion, since it assumes under the null hypothesis that both groups share one rate.

Checked against hand calculations for 2024 (difference -6.3 pp, CI -6.9 to -5.7, z = -20.9) and 2020 (difference -8.6 pp).

## Data

- Source: Florida Department of Health, Integrated Epidemiological Profile, data as of 6/30/2025 ([workbook](https://palmbeach.floridahealth.gov/wp-content/uploads/sites/52/2026/07/20260723-DOH-PBC-Epi-Profile-Tables-Florida-2025.xlsx)).
- `clean_data.py` turns the five "County Continuum" sheets into one tidy CSV: 67 counties x 5 years (2020-2024) = 335 rows, with people with HIV, in care, retained, and virally suppressed.
- Checks: county totals match the state total in every year, no missing values, and suppression rates match the source.
- FIPS codes are kept as text so they join to the GeoJSON county IDs. Miami-Dade is 12086 (it was Dade, 12025, before 1997).

Caveats: 9 counties had fewer than 100 people with HIV in 2024, so their rates are unstable. The source advises caution with 2020-2021 data because of COVID-19.

## Run it

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
echo "OPENAI_API_KEY=sk-..." > .env     # needed for the question tab only
.venv/bin/streamlit run app.py
```

`python stats.py` prints the 2024 and 2020 Miami-Dade comparisons. `python clean_data.py <workbook.xlsx>` rebuilds the CSV from the source workbook.

## Files

| File | Purpose |
|---|---|
| `clean_data.py` | Source workbook to `data/florida_hiv_continuum.csv` |
| `stats.py` | Two-proportion test between county groups |
| `assistant.py` | Tool definitions, system prompt, and the tool-calling loop (OpenAI) |
| `app.py` | Streamlit app: question tab and map tab |

## Not done yet

- **Evaluation:** a fixed set of questions with known answers, scored automatically (numbers checked against `stats.py`, wording judged by an LLM).
- Retrieval over the source's technical notes, so the assistant can explain definitions and caveats.
- Neighborhood or ZIP-code level maps.

## How this was built

I built this prototype with help from an AI coding assistant (Claude). I wrote the calculations in `stats.py` myself, with hints, and checked them against hand calculations. The assistant wrote most of the data cleaning, app, and LLM integration code, which I reviewed and tested.
