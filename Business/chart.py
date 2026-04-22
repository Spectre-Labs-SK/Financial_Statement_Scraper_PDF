import sqlite3
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from pathlib import Path

DB_PATH = Path(__file__).parent / "metis_health.db"
conn = sqlite3.connect(DB_PATH)

# Use MAX per year to pull consolidated statement figures (not schedule sub-totals)
def get_max(labels):
    placeholders = ",".join("?" * len(labels))
    df = pd.read_sql(
        f"SELECT year, MAX(amount) as amount FROM trends "
        f"WHERE label IN ({placeholders}) GROUP BY year ORDER BY year",
        conn, params=labels
    )
    return df.dropna(subset=["amount"])

def get_sum(labels):
    placeholders = ",".join("?" * len(labels))
    df = pd.read_sql(
        f"SELECT year, SUM(amount) as amount FROM trends "
        f"WHERE label IN ({placeholders}) GROUP BY year ORDER BY year",
        conn, params=labels
    )
    return df.dropna(subset=["amount"])

federal  = get_max(["Federal government funding"])
covid    = get_sum(["COVID supplies and relief", "COVID transport", "Covid"])
excess   = get_max(["Excess of revenue over expenses",
                    "Excess of revenue over expenses before other items"])

conn.close()

TEAL = "#1A7A6E"
GOLD = "#C9A84C"
RED  = "#C0392B"
BG   = "#0D1F2D"
GRID = "#1A3A4A"

def fmt_m(v):
    return f"${v/1e6:.1f}M"

fig = make_subplots(
    rows=1, cols=2,
    subplot_titles=(
        "Federal Government Funding (2020–2025)",
        "COVID-Era Health Funding Spike"
    ),
    horizontal_spacing=0.14
)

## Chart 1: Federal funding trend (MAX to de-duplicate)
fig.add_trace(go.Bar(
    name="Federal Funding",
    x=federal.year, y=federal.amount,
    marker_color=TEAL, opacity=0.9,
    text=[fmt_m(v) for v in federal.amount],
    textposition="outside", textfont=dict(color="white"),
    hovertemplate="%{x}: %{customdata}<extra>Federal Funding</extra>",
    customdata=[fmt_m(v) for v in federal.amount]
), row=1, col=1)

## Chart 2: COVID funding spike
fig.add_trace(go.Bar(
    name="COVID Health Funding",
    x=covid.year, y=covid.amount,
    marker_color=GOLD, opacity=0.9,
    text=[fmt_m(v) for v in covid.amount],
    textposition="outside", textfont=dict(color="white"),
    hovertemplate="%{x}: %{customdata}<extra>COVID Funding</extra>",
    customdata=[fmt_m(v) for v in covid.amount]
), row=1, col=2)

fig.update_layout(
    title=dict(
        text="Métis Nation – Saskatchewan Secretariat: Financial Trends",
        font=dict(size=22, color=GOLD), x=0.5
    ),
    plot_bgcolor=BG, paper_bgcolor=BG,
    font=dict(color="white", family="sans-serif"),
    legend=dict(bgcolor="#122535", bordercolor=GRID, borderwidth=1),
    hovermode="x unified",
    height=560,
    margin=dict(b=110)
)

for col in [1, 2]:
    fig.update_xaxes(gridcolor=GRID, dtick=1, row=1, col=col)
    fig.update_yaxes(gridcolor=GRID, tickprefix="$", tickformat=",.0f", row=1, col=col)

fig.add_annotation(
    text=(
        "<b>Data note:</b> Scraped from MN-S Annual Reports 2021, 2023 & 2025 using Python + pdfplumber. "
        "Federal funding reflects consolidated statement figures only. "
        "Mental health spending is not separately reported in MN-S financial statements — "
        "it is embedded within the broader Health program schedule. "
        "COVID figures drawn from dedicated COVID program schedule lines."
    ),
    xref="paper", yref="paper",
    x=0.5, y=-0.22,
    showarrow=False,
    font=dict(size=11, color="#8A9BA8"),
    align="center",
    xanchor="center"
)

fig.write_html(str(Path(__file__).parent / "metis_trends.html"))
print("Chart saved → Business/metis_trends.html")
print("Open in your browser.")
