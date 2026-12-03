import pandas as pd
from crop.db import source_engine

df = pd.read_sql_query("SELECT * FROM crop_tn_soil WHERE \"District\" LIKE '%%Coimbatore%%'", source_engine)
print(df)
