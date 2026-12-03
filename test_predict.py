import base64
import json
from disease.predict import predict_disease

# A very small dummy base64 image (1x1 black pixel)
dummy_img = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="

print("Starting prediction test...")
result = predict_disease(dummy_img)

print("\n--- Prediction Result ---")
print(json.dumps(result, indent=4))
