from sqlalchemy import inspect
from crop.db import source_engine

inspector = inspect(source_engine)
print("Tables in SOURCE_DATABASE:", inspector.get_table_names())
