import os
import shutil
from pathlib import Path

# Set paths
base_dir = Path(r"c:\backend_connect\Project\backeup 2 with cloud api")
src_project = base_dir / "newly updated crop recomentaton" / "Project"
dst_crop = base_dir / "crop"
src_frontend = src_project / "frontend"
dst_frontend = base_dir / "frontend"

def migrate():
    print("Starting migration...")
    
    # 1. Copy backend python files and sql/db to crop
    files_to_copy = [
        "db.py", "models.py", "repository.py", "schemas.py", 
        "source_data.py", "schema.sql", "predict.py", 
        "profit_model.py", "train.py", ".env"
    ]
    
    for f in files_to_copy:
        src_file = src_project / f
        dst_file = dst_crop / f
        if src_file.exists():
            print(f"Copying {f} to crop/")
            shutil.copy2(src_file, dst_file)
            
            # If it's a python file, we might need to update imports
            if f.endswith('.py'):
                with open(dst_file, 'r', encoding='utf-8') as file:
                    content = file.read()
                
                # Replace local imports with crop. prefix
                for module in ["models", "schemas", "db", "repository", "source_data", "profit_model", "predict"]:
                    content = content.replace(f"from {module} import", f"from crop.{module} import")
                    content = content.replace(f"import {module}\n", f"import crop.{module}\n")
                
                with open(dst_file, 'w', encoding='utf-8') as file:
                    file.write(content)
    
    # Copy harvestiq.db to root
    db_src = src_project / "harvestiq.db"
    db_dst = base_dir / "harvestiq.db"
    if db_src.exists():
        print("Copying harvestiq.db to root")
        shutil.copy2(db_src, db_dst)
        
    # 2. Copy data and model directories to crop/
    for folder in ["data", "model"]:
        src_folder = src_project / folder
        dst_folder = dst_crop / folder
        if src_folder.exists():
            print(f"Copying {folder} to crop/")
            if dst_folder.exists():
                shutil.rmtree(dst_folder)
            shutil.copytree(src_folder, dst_folder)
            
    # 3. Replace frontend
    if src_frontend.exists():
        print("Replacing frontend directory...")
        if dst_frontend.exists():
            shutil.rmtree(dst_frontend)
        shutil.copytree(src_frontend, dst_frontend)
        
    # 4. Cleanup
    print("Cleaning up old folder...")
    shutil.rmtree(base_dir / "newly updated crop recomentaton")
    
    print("Migration complete!")

if __name__ == "__main__":
    migrate()
