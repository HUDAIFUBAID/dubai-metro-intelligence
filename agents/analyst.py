"""AI analyst for the Dubai Metro project.

Flow for each question:
  1. SQL writer (Gemini) turns the question into one DuckDB SELECT over the gold tables.
  2. Guard checks the SQL is read-only; DuckDB runs it. On an error, Gemini sees the error and fixes the SQL (up to 2 retries).
  3. Answer writer (Gemini) explains the result in plain English.
  4. Number check: every number in the answer must come from the query result (or the question). If not,
     the answer is rewritten once; if it still fails, it is returned with a warning.
"""
import hashlib, json, os, re, time
from pathlib import Path

import duckdb
import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "data" / "gold"           # override with the GOLD_DIR environment variable
CACHE = ROOT / ".cache" / "llm_cache.json"

TABLES = {
    "dim_station": "One row per station: station (key), current_name (today's name, use for display), lines ('Red', 'Green' or 'Green+Red'), is_interchange, lat, lon, opened, zone_id.",
    "fct_official_monthly": "OFFICIAL RTA riders per station per month, 2009-09 to 2026-09: month (DATE, first of month), station, current_name, line, riders. Use this for any 'how many riders' or totals question.",
    "fct_station_daily": "SAMPLE of card taps per station per day, 2017-2026: date, station, entries, exits, taps. Only for patterns and shares, never for totals.",
    "fct_station_hourly": "SAMPLE of taps per station per hour, only taps with a real time: date, hour (0-23), weekday ('Monday'...), station, entries, exits. Only for patterns and shares.",
    "fct_network_daily": "SAMPLE network total per day: date, entries, exits, taps, active_stations. Only for patterns.",
    "forecast_station_monthly": "12-month forecast per station from Oct 2026: month, station, p10/p50/p90 for two scenarios: columns p10_continue, p50_continue, p90_continue (2026 drop continues) and p10_recover, p50_recover, p90_recover (recovery).",
}

RULES = """Rules:
- Write ONE DuckDB SQL query. Only SELECT (or WITH ... SELECT). Never modify data.
- Use only the tables and columns listed. For totals ('how many riders') use fct_official_monthly. The fct_station_* tables are a sample: use them only for shares and patterns.
- Show station names with current_name (join dim_station on station if needed).
- Use year(month) and month(month) for dates. Round percentages to 1 decimal and riders in millions to 2 decimals when it helps.
- Interchange stations (Union, BurJuman) have one row per line in fct_official_monthly: for any per-station figure, SUM riders and GROUP BY station or current_name, never pick a single row.
- fct_official_monthly ends in September 2026, so 2026 is a partial year: leave 2026 out of year-by-year comparisons unless the question asks about 2026.
- A station's "share of morning exits" means exits / (entries + exits) for that station's own 6-9am taps.
- Return at most 20 rows, ordered sensibly.
Reply with JSON only: {"sql": "..."}"""


class Analyst:
    def __init__(self, model=None, use_cache=True):
        load_dotenv(ROOT / ".env")
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.use_cache = use_cache
        self._client = None
        self.con = duckdb.connect()
        gold = Path(os.getenv("GOLD_DIR", GOLD))
        for t in TABLES:
            p = gold / f"{t}.parquet"
            if p.exists():
                self.con.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{p.as_posix()}')")
        self.schema = self._schema_text()
        self.cache = json.loads(CACHE.read_text()) if use_cache and CACHE.exists() else {}

    # ---------- setup ----------
    def _schema_text(self):
        out = []
        for t, desc in TABLES.items():
            try:
                cols = self.con.execute(f"DESCRIBE {t}").df()
            except duckdb.Error:
                continue
            col_txt = ", ".join(f"{r.column_name} {r.column_type}" for r in cols.itertuples())
            out.append(f"- {t}: {desc}\n  columns: {col_txt}")
        names = self.con.execute("SELECT string_agg(current_name, ', ' ORDER BY current_name) FROM dim_station").fetchall()[0][0]
        out.append(f"Station current_name values: {names}")
        return "\n".join(out)

    # ---------- LLM ----------
    def llm(self, prompt):
        key = hashlib.sha256((self.model + prompt).encode()).hexdigest()
        if self.use_cache and key in self.cache:
            return self.cache[key]
        if self._client is None:
            from google import genai
            self._client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
        from google.genai import types
        for attempt in range(5):
            try:
                r = self._client.models.generate_content(
                    model=self.model, contents=prompt,
                    config=types.GenerateContentConfig(temperature=0))
                text = r.text.strip()
                break
            except Exception as e:                      # rate limits on the free tier: wait and retry
                if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e) or "503" in str(e):
                    time.sleep(2 ** attempt * 5)
                    continue
                raise
        else:
            raise RuntimeError("Gemini kept refusing (rate limit). Try again in a minute.")
        if self.use_cache:
            self.cache[key] = text
            CACHE.parent.mkdir(exist_ok=True)
            CACHE.write_text(json.dumps(self.cache))
        return text

    # ---------- steps ----------
    @staticmethod
    def _json(text):
        m = re.search(r"\{.*\}", text, re.S)
        return json.loads(m.group(0)) if m else {}

    @staticmethod
    def guard(sql):
        s = re.sub(r"--.*?$|/\*.*?\*/", "", sql, flags=re.S | re.M).strip().rstrip(";")
        if ";" in s:
            raise ValueError("Only one statement is allowed.")
        if not re.match(r"(?is)^\s*(with|select)\b", s):
            raise ValueError("Only SELECT queries are allowed.")
        if re.search(r"(?i)\b(insert|update|delete|drop|create|alter|copy|attach|detach|pragma|install|load|export|import|call|set)\b", s):
            raise ValueError("The query contains a blocked keyword.")
        if re.search(r"(?i)read_(csv|parquet|json)|glob\(|'[^']*\.(csv|parquet|json)'", s):
            raise ValueError("Queries may only use the project tables.")
        return s

    def write_sql(self, question, error=None, previous=None):
        prompt = f"You write DuckDB SQL for a Dubai Metro ridership database.\n\nTables:\n{self.schema}\n\n{RULES}\n\nQuestion: {question}"
        if error:
            prompt += f"\n\nYour previous query:\n{previous}\nfailed with this error:\n{error}\nFix it."
        return self._json(self.llm(prompt)).get("sql", "")

    def run_sql(self, sql):
        return self.con.execute(f"SELECT * FROM ({sql}) LIMIT 200").df()

    def write_answer(self, question, df, strict=False):
        table = df.head(20).to_string(index=False, float_format=lambda x: f'{x:,.2f}'.rstrip('0').rstrip('.'))
        prompt = (f"Question: {question}\n\nQuery result:\n{table}\n\n"
                  "Answer in 1-3 short sentences of plain English for a business reader. "
                  "Use ONLY numbers that appear in the query result; you may round them. Do not calculate new numbers. "
                  "Note: fct_official_monthly numbers are official totals; fct_station_* numbers come from a sample.")
        if strict:
            prompt += "\nYour last answer used a number that is not in the result. Quote numbers exactly as they appear in the result."
        return self.llm(prompt)

    @staticmethod
    def numbers_in(text):
        return [float(x.replace(",", "")) for x in re.findall(r"(?<![\w.])-?\d[\d,]*\.?\d*", text)]

    def check_numbers(self, answer, df, question):
        allowed = set()
        for v in df.select_dtypes("number").to_numpy().ravel().tolist() + self.numbers_in(question):
            if pd.isna(v):
                continue
            for x in (v, abs(v)):
                for scale in (1, 1e3, 1e6, 1e9, 0.01, 100):
                    allowed.add(round(x / scale, 0)); allowed.add(round(x / scale, 1)); allowed.add(round(x / scale, 2))
        for c in df.columns:                         # numbers inside text or date columns (years, months)
            if not pd.api.types.is_numeric_dtype(df[c]):
                for s in df[c].astype(str):
                    allowed.update(self.numbers_in(s))
        bad = [n for n in self.numbers_in(answer)
               if not any(abs(n - a) <= max(0.051, abs(a) * 0.005) for a in allowed)]
        return bad

    # ---------- main ----------
    def ask(self, question, verbose=False):
        sql, df, err = None, None, None
        for attempt in range(3):
            try:
                sql = self.guard(self.write_sql(question, error=err, previous=sql))
                df = self.run_sql(sql)
                break
            except Exception as e:
                err = str(e)[:500]
                if verbose: print(f"  SQL attempt {attempt + 1} failed: {err}")
        if df is None:
            return {"question": question, "answer": f"Sorry, I could not build a working query ({err}).", "sql": sql, "result": None, "verified": False}
        answer = self.write_answer(question, df)
        bad = self.check_numbers(answer, df, question)
        if bad:
            answer = self.write_answer(question, df, strict=True)
            bad = self.check_numbers(answer, df, question)
        if bad:
            answer += f"\n(Warning: these numbers could not be matched to the data: {bad})"
        return {"question": question, "answer": answer, "sql": sql, "result": df, "verified": not bad}
