import requests
try:
    response = requests.post("http://127.0.0.1:8000/chat", json={"query": "test"})
    print(response.status_code)
    for line in response.iter_lines():
        print(line)
except Exception as e:
    print("Error:", e)
