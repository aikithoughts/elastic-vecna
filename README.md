# Elastic Vecna

A semantic search engine for *Vecna: Eve of Ruin*, built with Elasticsearch and OpenAI embeddings.

Ask questions in plain English. Get answers from the sourcebook — even when your words don't match the text.

---

## The problem with keyword search

If you want to find rooms inside Landro the Colossus, you might search for **"Landro's leg"**. A traditional keyword search returns nothing — because no room is named that. You'd need to already know the chapter title ("The Ruined Colossus") and browse from there.

Semantic search understands what you mean, not just what you typed:

```
$ python search.py "Landro's leg" --type location

[0.7699] Leg Shafts (location)
  Chapter : The Ruined Colossus L7
  Preview : The hollow leg shafts of the colossus...

[0.6887] Right Foot (location)
  Chapter : The Ruined Colossus L5
  Preview : The stone door at the toe end of this hollow foot...
```

No keyword overlap. Pure meaning.

---

## How it works

### Indexing

Each entry in the sourcebook — creatures, locations, magic items — is stored as a document in Elasticsearch. Before indexing, each document's text is sent to OpenAI's `text-embedding-3-small` model, which converts it into a **1,536-dimensional vector** representing its meaning.

```
"Left Foot — The stone door at the toe end of this hollow foot..."
        ↓  OpenAI embedding
[0.0231, -0.0817, 0.0042, ... ]  ← 1,536 numbers
```

These vectors are stored in a `dense_vector` field in Elasticsearch.

### Querying

At search time, your query goes through the same embedding model. Elasticsearch then runs a **kNN (k-Nearest Neighbors)** search — finding the documents whose vectors are closest to your query vector in meaning, using cosine similarity.

```
"Landro's leg"  →  query vector  →  kNN search  →  ranked results
```

### Why not just use keyword search?

| | Keyword search | Semantic search |
|---|---|---|
| Matches | Exact words | Meaning and context |
| "fire breath" with no results | Returns nothing | Finds creatures with breath weapons |
| "dangerous room" | Needs that phrase in the text | Finds rooms with traps and encounters |
| Speed | Very fast | Slightly slower (embedding API call) |
| Cost | Free | Small per-query API cost |

Elasticsearch supports both approaches and can combine them — a technique called **hybrid search** — for the best of both worlds.

---

## Setup

### Prerequisites

- [Docker](https://www.docker.com/)
- Python 3.10+
- An [OpenAI API key](https://platform.openai.com/api-keys)

### 1. Start Elasticsearch

```bash
docker run -d --name elasticsearch \
  -p 9200:9200 -p 9300:9300 \
  -e "discovery.type=single-node" \
  -e "xpack.security.enabled=false" \
  docker.elastic.co/elasticsearch/elasticsearch:8.13.0
```

Verify it's running:

```bash
curl http://localhost:9200
```

### 2. Clone the repo and install dependencies

```bash
git clone https://github.com/aikithoughts/elastic-vecna.git
cd elastic-vecna
python3 -m venv .venv
.venv/bin/pip install openai elasticsearch python-dotenv
```

### 3. Configure your API key

```bash
cp .env.example .env
```

Edit `.env` and add your OpenAI API key:

```
OPENAI_API_KEY=your-key-here
```

### 4. Create the index and load data

```bash
# Create the index with the mapping
curl -X PUT "http://localhost:9200/veor-reference" \
  -H "Content-Type: application/json" \
  -d @veor_index_mapping.json

# Load the documents
curl -X POST "http://localhost:9200/_bulk" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @veor_reference.ndjson
```

### 5. Generate embeddings

This sends each document's text to OpenAI and stores the resulting vectors in Elasticsearch. With 741 documents it takes about a minute and costs less than one cent.

```bash
.venv/bin/python embed.py
```

---

## Usage

```bash
.venv/bin/python search.py "your query here"
.venv/bin/python search.py "your query" --type [creature|location|magic_item|page]
.venv/bin/python search.py "your query" --results 10
```

### Examples

```bash
# Find rooms by description
python search.py "a room with a hidden secret" --type location

# Find creatures by behavior
python search.py "undead that drains life" --type creature

# Find magic items by effect
python search.py "item that lets you fly" --type magic_item

# Open-ended search across everything
python search.py "Vecna's phylactery"
```

---

## Key concepts

**`text` vs `keyword` fields** — Elasticsearch stores strings two ways. `text` fields are analyzed (broken into tokens) for full-text search. `keyword` fields are stored exactly as-is for filtering and sorting. The `name` field uses both simultaneously via Elasticsearch's multi-field feature.

**`dense_vector`** — A field type that stores a fixed-length array of floats. Setting `index: true` and `similarity: cosine` tells Elasticsearch to build a kNN index on it so vectors can be searched efficiently.

**kNN search** — Finds the *k* documents whose vectors are closest to the query vector. Elasticsearch uses the HNSW (Hierarchical Navigable Small World) algorithm — an approximate nearest neighbor approach that trades a small amount of accuracy for large speed gains at scale.

**The Bulk API** — Elasticsearch's `_bulk` endpoint processes thousands of index, update, or delete operations in a single HTTP request using newline-delimited JSON (NDJSON). Each operation is two lines: an action line and a document line.

---

## Architecture

```
veor_reference.ndjson          veor_index_mapping.json
        ↓                               ↓
   Bulk API                      PUT /veor-reference
        ↓                               ↓
   741 documents         +       schema (field types)
        ↓
   embed.py → OpenAI text-embedding-3-small
        ↓
   dense_vector field (1,536 dims) added to each document
        ↓
   search.py → query → OpenAI → kNN search → ranked results
```

---

## Data

This project uses reference data from *Vecna: Eve of Ruin* (D&D 5e, 2024). The data covers creatures, locations, magic items, and page-level content from the adventure.

---

## License

MIT
