import sys
import sqlite3
import pandas as pd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from scraper import extract_tables, process_tables

HERE = Path(__file__).parent
DB_PATH = HERE / "metis_health.db"

PDFS = [
    HERE / "MN-S-Financial-Statements-2021.pdf",
    HERE / "MN-S-Financial-Statements-2023.pdf",
    HERE / "mn-s-financial-statements-2025.pdf",
]

all_trends = []

for pdf in PDFS:
    print(f"Scraping {pdf.name}...")
    raw = extract_tables(pdf)
    clean = process_tables(raw)
    print(f"  → {len(clean)} tables")

    for i, df in enumerate(clean):
        year_cols = [c for c in df.columns if str(c).isdigit()]
        if not year_cols:
            continue
        melted = df.melt(
            id_vars=["label", "source_page"],
            value_vars=year_cols,
            var_name="year",
            value_name="amount",
        )
        melted["schedule"] = f"table_{i+1}"
        melted["source_pdf"] = pdf.name
        all_trends.append(melted)

trends = pd.concat(all_trends, ignore_index=True)
trends = trends.dropna(subset=["amount"])
trends["year"] = trends["year"].astype(int)
trends = trends[trends["label"].str.strip() != ""]
trends = trends.sort_values(["schedule", "label", "year"]).reset_index(drop=True)

conn = sqlite3.connect(DB_PATH)
trends.to_sql("trends", conn, if_exists="replace", index=False)
conn.close()

print(f"\nDone. {len(trends)} rows across years: {sorted(trends['year'].unique())}")
print(f"Saved to trends table in {DB_PATH}")
