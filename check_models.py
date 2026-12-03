import requests
import os

key = "AIzaSyAWjIMaFVRROaqACkR2ANp9WjDuleqzKxE"
url = f"https://generativelanguage.googleapis.com/v1beta/models?key={key}"

print(f"Checking available models...")
try:
    response = requests.get(url)
    print(f"Status Code: {response.status_code}")
    if response.status_code == 200:
        models = response.json().get('models', [])
        for m in models:
            print(f"- {m['name']}")
    else:
        print(f"Error: {response.text}")
except Exception as e:
    print(f"Exception: {e}")
