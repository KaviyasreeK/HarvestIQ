import pandas as pd
from crop_recommendation.database import dataset_engine

try:
    df = pd.read_sql_table('geo_lookup', dataset_engine)
    coimbatore = df[df['district'].str.contains('Coimbatore', case=False)]
    print("=== Coimbatore Geo Lookup ===")
    print(coimbatore[['district', 'taluk', 'internal_tract', 'dominant_soil_type', 'baseline_n_kg_ha', 'baseline_p_kg_ha', 'baseline_k_kg_ha']])
    
    df_rules = pd.read_sql_table('crop_rules', dataset_engine)
    rules_coimbatore = df_rules[df_rules['district'].str.contains('Coimbatore', case=False)]
    print("\n=== Coimbatore Crop Rules (Sample) ===")
    print(rules_coimbatore[['district', 'soil_type', 'n_value', 'p_value', 'k_value']].drop_duplicates().head(10))
except Exception as e:
    print(f"Error: {e}")
