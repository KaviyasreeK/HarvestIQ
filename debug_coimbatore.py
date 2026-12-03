import pandas as pd
from crop.db import source_engine

df = pd.read_sql_table("crop_tn_soil", source_engine)
coimbatore_data = df[df['District'].str.contains('Coimbatore', case=False, na=False)]
print("Coimbatore data in crop_tn_soil:")
print(coimbatore_data[['District', 'Recommended_Soil_Type']])
