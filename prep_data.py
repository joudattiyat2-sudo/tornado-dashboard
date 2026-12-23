"""Stage 2 data preparation - repeats the Stage 1 cleaning rules and saves a small, analysis-ready file.

Run once:  python prep_data.py path/to/tornados.csv
Output:    data/tornadoes_clean.csv.gz  (68,692 tornado records, the file the Streamlit app and Power BI use)
"""
import sys, calendar
import numpy as np, pandas as pd

src = sys.argv[1] if len(sys.argv) > 1 else "tornados.csv"
df = pd.read_csv(src).drop_duplicates().reset_index(drop=True)          # 1 exact duplicate removed
df["date"] = pd.to_datetime(df["date"])

end_zero = (df["elat"] == 0) | (df["elon"] == 0)                         # placeholder zeros -> NaN
df["has_end_point"] = ~end_zero
df.loc[end_zero, ["elat", "elon"]] = np.nan
df.loc[df["wid"] == 0, "wid"] = np.nan

region_map = {
    "Northeast": ["CT","ME","MA","NH","RI","VT","NJ","NY","PA"],
    "Midwest":   ["IL","IN","MI","OH","WI","IA","KS","MN","MO","NE","ND","SD"],
    "South":     ["DE","DC","FL","GA","MD","NC","SC","VA","WV","AL","KY","MS","TN","AR","LA","OK","TX"],
    "West":      ["AZ","CO","ID","MT","NV","NM","UT","WY","AK","CA","HI","OR","WA"],
    "Territories": ["PR","VI"],
}
state_to_region = {s: r for r, v in region_map.items() for s in v}
season_of = {12:"Winter",1:"Winter",2:"Winter",3:"Spring",4:"Spring",5:"Spring",
             6:"Summer",7:"Summer",8:"Summer",9:"Autumn",10:"Autumn",11:"Autumn"}

df["decade"] = (df["yr"] // 10 * 10).astype(int)
df["month_name"] = df["mo"].map(lambda m: calendar.month_abbr[m])
df["season"] = df["mo"].map(season_of)
df["hour_reported"] = pd.to_datetime(df["time"], format="%H:%M:%S").dt.hour
df["region"] = df["st"].map(state_to_region)
df["strength"] = pd.cut(df["mag"], [-0.5,1.5,3.5,5.5],
                        labels=["Weak (F/EF 0-1)","Strong (F/EF 2-3)","Violent (F/EF 4-5)"]).astype(object)
df["casualties"] = df["inj"] + df["fat"]
df["deadly"] = df["fat"] > 0
df["loss_musd"] = df["loss"] / 1e6
df["area_sq_mi"] = df["len"] * (df["wid"] / 1760)
df["scale_era"] = np.where(df["yr"] >= 2007, "EF scale (2007-2022)", "F scale (1950-2006)")
df["date"] = df["date"].dt.strftime("%Y-%m-%d")

cols = ["om","yr","mo","dy","date","hour_reported","st","region","mag","strength","inj","fat","casualties",
        "deadly","loss_musd","slat","slon","elat","elon","len","wid","area_sq_mi","decade","month_name",
        "season","scale_era","ns","sn","has_end_point"]
out = df[cols]
out.to_csv("data/tornadoes_clean.csv.gz", index=False, compression="gzip")
print(len(out), "rows,", out.shape[1], "columns saved")
