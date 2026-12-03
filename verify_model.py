import sys
import os

# Add current directory to path
sys.path.append(os.getcwd())

from disease.predict import init_system, model
print("Calling init_system...")
init_system()
if model:
    print("Model loaded successfully!")
else:
    print("Model failed to load.")
