import requests

try:
    response = requests.post("http://127.0.0.1:8000/recommend", json={
        "N": 90, "P": 42, "K": 40, "ph": 6.8, "soil_type": "Clay", "month": "May",
        "lat": 11.0168, "lon": 76.9558, "district": "Coimbatore", "acres": 1
    })
    print(f"Status: {response.status_code}")
    print(f"Response: {response.json()}")
except Exception as e:
    print(f"Error: {e}")
