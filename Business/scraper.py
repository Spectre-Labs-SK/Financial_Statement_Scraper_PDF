import pdfplumber
import pandas as pd
import sqlite3
import re
from pathlib import Path
from collections import Counter

## CONFIG

HERE = Path(__file__).parent
PDF_PATH = HERE / "mn-s-financial-statements-2025.pdf"
DB_PATH = HERE / "metis_health.db"

# commas only valid as thousand separators (groups of 3 digits)
NUMBER_RE = re.compile(r"^-?\d{1,3}(,\d{3})*(\.\d+)?$|^-$")
YEAR_RE = re.compile(r"^20\d\d$")

## HELPER: Clean numeric strings to floats

def clean_money(val):
    if val is None: return None
    cleaned = re.sub(r"[,$\s]", "", str(val))
    if cleaned == "-": return 0.0
    try: return float(cleaned)
    except ValueError: return None

def trailing_num_count(tokens):
    n = 0
    for t in reversed(tokens):
        if NUMBER_RE.match(t):
            n += 1
        else:
            break
    return n

## Parse one page of text into a DataFrame

def parse_page(page_num, text):
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    if not lines:
        return None

    # detect the dominant column count across all lines
    counts = Counter()
    for line in lines:
        n = trailing_num_count(line.split())
        if n >= 2:
            counts[n] += 1

    if not counts:
        return None

    col_count = counts.most_common(1)[0][0]

    # find year-based column names: first line with >= 2 year tokens
    col_names = []
    for line in lines:
        years = [t for t in line.split() if YEAR_RE.match(t)]
        if len(years) >= 2:
            col_names = years
            break

    # ensure col_names has exactly col_count entries
    if len(col_names) >= col_count:
        col_names = col_names[-col_count:]
    else:
        col_names = [f"col_{i+1}" for i in range(col_count - len(col_names))] + col_names

    # parse rows: any line whose trailing number count >= col_count
    rows = []
    for line in lines:
        tokens = line.split()
        n = trailing_num_count(tokens)
        if n < col_count:
            continue
        nums = tokens[-col_count:]
        label = " ".join(tokens[:-col_count])
        # skip header rows where label is empty and all values look like years
        if not label and all(YEAR_RE.match(v) for v in nums):
            continue
        rows.append([label] + nums)

    if len(rows) < 3:
        return None

    df = pd.DataFrame(rows, columns=["label"] + col_names)
    df["source_page"] = page_num
    return df

## EXTRACT ALL PAGES

def extract_tables(pdf_path):
    all_frames = []
    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            text = page.extract_text()
            if not text:
                continue
            df = parse_page(page_num, text)
            if df is not None:
                all_frames.append(df)
    return all_frames

## CLEAN NUMERIC COLUMNS

def process_tables(frames):
    clean_frames = []
    for df in frames:
        for col in df.columns:
            if col in ("label", "source_page"):
                continue
            df[col] = df[col].apply(clean_money)
        numeric_cols = [c for c in df.columns if c not in ("label", "source_page")]
        if df[numeric_cols].notna().any().any():
            clean_frames.append(df)
    return clean_frames

## SAVE TO DB

def save_to_db(frames, db_path):
    conn = sqlite3.connect(db_path)
    for i, df in enumerate(frames):
        table_name = f"financial_table_{i+1}"
        df.to_sql(table_name, conn, if_exists="replace", index=False)
        print(f" Saved: {table_name} ({len(df)} rows)")
    conn.close()

## RUN

if __name__ == "__main__":
    print("Extracting tables...")
    raw = extract_tables(PDF_PATH)
    print(f"Found {len(raw)} tables")
    clean = process_tables(raw)
    print(f"Financial tables: {len(clean)}")
    save_to_db(clean, DB_PATH)
    print(f"Done. Database saved to {DB_PATH}")
