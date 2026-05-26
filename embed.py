import os
from elasticsearch import Elasticsearch
from openai import OpenAI

OPENAI_API_KEY = os.environ["OPENAI_API_KEY"]
ES_INDEX = "veor-reference"
EMBED_MODEL = "text-embedding-3-small"
BATCH_SIZE = 50

es = Elasticsearch("http://localhost:9200")
openai = OpenAI(api_key=OPENAI_API_KEY)


def fetch_all_documents():
    docs = []
    resp = es.search(index=ES_INDEX, body={"query": {"match_all": {}}}, size=1000)
    for hit in resp["hits"]["hits"]:
        docs.append({"id": hit["_id"], "text": hit["_source"].get("text", "")})
    return docs


def generate_embeddings(texts):
    resp = openai.embeddings.create(input=texts, model=EMBED_MODEL)
    return [item.embedding for item in resp.data]


def bulk_update(docs, embeddings):
    operations = []
    for doc, embedding in zip(docs, embeddings):
        operations.append({"update": {"_index": ES_INDEX, "_id": doc["id"]}})
        operations.append({"doc": {"embedding": embedding}})
    es.bulk(operations=operations)


def main():
    print("Fetching documents...")
    docs = fetch_all_documents()
    print(f"Found {len(docs)} documents")

    for i in range(0, len(docs), BATCH_SIZE):
        batch = docs[i : i + BATCH_SIZE]
        texts = [d["text"] for d in batch]
        print(f"Embedding batch {i // BATCH_SIZE + 1} ({len(batch)} docs)...")
        embeddings = generate_embeddings(texts)
        bulk_update(batch, embeddings)

    print("Done.")


if __name__ == "__main__":
    main()
