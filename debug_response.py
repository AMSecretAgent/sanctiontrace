import requests, json, os

r = requests.post(
    "http://localhost:8000/SanctionTrace/graphrag/answerquestion",
    json={
        "question": "What are warning signs of trade-based money laundering?",
        "method": "hybrid",
        "method_params": {
            "indices": ["Document", "DocumentChunk", "Entity", "Community"],
            "top_k": 5,
            "num_hops": 2,
            "num_seen_min": 1,
        },
    },
    auth=("mishakansha.01@gmail.com", os.environ["TG_SECRET"]),
    timeout=120,
)
print("Status:", r.status_code)
print("---KEYS---")
print(list(r.json().keys()))
print("---FULL RESPONSE---")
print(json.dumps(r.json(), indent=2)[:5000])
