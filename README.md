# US Tornadoes 1950-2022 - Interactive Dashboard (Stage 2)

Joud Atiyat - ID 202220180 - Instructor: Dr. Mohammad Arafeh - University of Petra

Streamlit + Plotly app on the Stage 1 dataset (NOAA SPC tornado records, 68,692 cleaned records).

## Run locally
    pip install -r requirements.txt
    streamlit run app.py

## Files
- `app.py` - the app (6 tabs, sidebar filters, linked views, individual component tab)
- `prep_data.py` - repeats the Stage 1 cleaning and writes `data/tornadoes_clean.csv.gz`
- `data/tornadoes_clean.csv.gz` - cleaned data used by the app
- `requirements.txt`, `.streamlit/config.toml`

## Linked views
Drag a box on the yearly chart to zoom all other views to those years; click bars in the Top-10 states chart to limit
all views to those states. Sidebar filters apply everywhere.

## Stage 1 charts converted to interactive
Line chart (tornadoes per year), bar chart (top states), month x hour heatmap, box plot (length by rating), stacked bars by strength.
