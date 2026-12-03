import pandas as pd
from pathlib import Path
from crop.db import source_engine

path = Path("crop/data/CROP_RECOMMENDATION/TN_Soil_Dataset.xlsx")
if path.exists():
    print("Reading file...")
    try:
        df = pd.read_excel(path)
        print("Columns:", df.columns.tolist())
        print("First row:", df.iloc[0].to_dict())
        df.to_sql("crop_tn_soil", source_engine, if_exists="replace", index=False)
        print("Imported successfully to crop_tn_soil table.")
    except Exception as e:
        print("Error:", e)
else:
    print("File not found.")
