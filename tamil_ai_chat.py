from tamil.utf8 import get_letters
import requests
import json

print("🚀 Tamil AI Chatbot Started")

while True:
    user_input = input("\nEnter Tamil input (or type exit): ")

    if user_input.lower() == "exit":
        break

    print("Processing...")

    get_letters(user_input)

    try:
        response = requests.post(
            "http://127.0.0.1:11434/api/generate",
            json={
                "model": "llama3.2:1b",
                "prompt": user_input,
                "stream": True
            },
            stream=True,
            timeout=120
        )

        print("\nAI RESPONSE:\n")

        full_response = ""

        for line in response.iter_lines():
            if line:
                try:
                    data = json.loads(line.decode("utf-8"))
                    if "response" in data:
                        text = data["response"]
                        print(text, end="", flush=True)
                        full_response += text
                except:
                    continue

        print("\n")

    except Exception as e:
        print("ERROR:", e)