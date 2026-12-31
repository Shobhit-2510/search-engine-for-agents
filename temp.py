import sys
sys.path.insert(0, "blocker1/bm25-search")

from main import search_for_agent

response = search_for_agent(
    "How do boolean operations short-circuit?",
    top_k=2,
    max_evidence=2,
)

for r in response["results"]:
    print(r['evidence'])
