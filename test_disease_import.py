import sys
import os

# Add current directory to path
sys.path.append(os.getcwd())

try:
    from disease.predict import predict_disease
    print("Successfully imported predict_disease")
except Exception as e:
    print(f"Error importing predict_disease: {e}")
    import traceback
    traceback.print_exc()
