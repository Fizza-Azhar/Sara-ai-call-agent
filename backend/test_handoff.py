import requests

payload = {
    "caller_id": "03001234567",
    "transcript": "I want to return my damaged shirt",
    "intent": "return_request",
    "confidence": 22
}

response = requests.post("http://localhost:5000/handoff", json=payload)
print(response.json())