#!/usr/bin/env python3
import argparse
import os
import sys

from dotenv import load_dotenv
from elasticsearch import Elasticsearch
from openai import OpenAI

load_dotenv()

EMBED_MODEL = "text-embedding-3-small"
ES_INDEX = "veor-reference"
ENTITY_TYPES = ["creature", "location", "magic_item", "page"]


def get_clients():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("Error: OPENAI_API_KEY not set. Copy .env.example to .env and add your key.")
        sys.exit(1)
    return Elasticsearch("http://localhost:9200"), OpenAI(api_key=api_key)


def search(query, entity_type=None, k=5):
    es, openai = get_clients()

    resp = openai.embeddings.create(input=[query], model=EMBED_MODEL)
    query_vector = resp.data[0].embedding

    filter_clause = []
    if entity_type:
        filter_clause.append({"term": {"entity_type": entity_type}})

    results = es.search(
        index=ES_INDEX,
        body={
            "knn": {
                "field": "embedding",
                "query_vector": query_vector,
                "k": k,
                "num_candidates": 100,
                "filter": filter_clause,
            },
            "_source": ["name", "entity_type", "area_code", "chapter_title", "text"],
        },
    )

    hits = results["hits"]["hits"]
    if not hits:
        print("No results found.")
        return

    for hit in hits:
        src = hit["_source"]
        score = hit["_score"]
        print(f"\n[{score:.4f}] {src['name']} ({src['entity_type']})")
        if src.get("chapter_title"):
            print(f"  Chapter : {src['chapter_title']} {src.get('area_code', '')}")
        if src.get("text"):
            snippet = src["text"][:300].replace("\n", " ")
            print(f"  Preview : {snippet}...")


def main():
    parser = argparse.ArgumentParser(
        description="Semantic search over Vecna: Eve of Ruin using Elasticsearch + OpenAI embeddings."
    )
    parser.add_argument("query", help="Natural language search query")
    parser.add_argument(
        "--type",
        choices=ENTITY_TYPES,
        help="Filter results by entity type",
        dest="entity_type",
    )
    parser.add_argument(
        "--results",
        type=int,
        default=5,
        help="Number of results to return (default: 5)",
    )
    args = parser.parse_args()
    search(args.query, entity_type=args.entity_type, k=args.results)


if __name__ == "__main__":
    main()
