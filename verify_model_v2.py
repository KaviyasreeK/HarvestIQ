import sys
import os
import traceback

# Add current directory to path
sys.path.append(os.getcwd())

from disease.predict import init_system, model

print("Calling init_system...")
try:
    init_system()
    from disease.predict import model as loaded_model
    if loaded_model:
        print("Model loaded successfully!")
    else:
        print("Model object is still None.")
except Exception as e:
    print(f"Caught top-level exception: {e}")
    traceback.print_exc()
