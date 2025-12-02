# Simple Message Search API

This repository contains a small **search engine** built on top of the third‑party
`/messages` endpoint exposed by the November 7 API.  The goal of the project
is to expose a simple `/search` REST API that accepts a query and returns a
paginated list of matching records.  The implementation uses Python 3.12 and
FastAPI and can be run locally or deployed to a cloud platform.  The API was
designed to return results in well under 100 ms by loading the remote
messages into memory at start‑up and performing efficient in‑memory filtering.

## Background

The November 7 API exposes a `/messages` endpoint that returns
paginated chat messages.  The OpenAPI specification describes the endpoint
as returning paginated messages, with 100 messages per page by default【393854398029744†L18-L26】.
Each message is an object with the fields `id`, `user_id`, `user_name`,
`timestamp` and `message`【393854398029744†L32-L36】.  In total there are roughly 3.3 k
messages available from the API.  Because the source data set is relatively
small, it can be fetched once at start‑up and searched in memory with very
little overhead.

## Running the service locally

1. **Install dependencies.**  The service uses the latest stable version of
   Python.  Create a virtual environment and install the requirements:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Start the server.**  Launch the API using Uvicorn:

   ```bash
   uvicorn app.main:app --reload
   ```

   By default the API listens on `http://127.0.0.1:8000`.  The `/search`
   endpoint can then be queried with a `q` parameter and optional
   `page`/`page_size` parameters:

   ```bash
   curl 'http://127.0.0.1:8000/search?q=Paris&page=1&page_size=5'
   ```

   The first request triggers the background loader to fetch all messages
   from the November 7 API.  Subsequent searches reuse the in‑memory cache.

3. **Configuration.**  The base URL for the November 7 API can be
   overridden via the `NOVEMBER7_API_URL` environment variable.  This is
   useful if you want to point the service at a different data source.

## API specification

The `/search` endpoint accepts the following query parameters:

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `q`       | string | – (required) | Search term.  The search is case‑insensitive and matches substrings in the message text or user name. |
| `page`    | integer | `1` | Page number (1‑based). |
| `page_size` | integer | `10` | Number of results per page. |

The response contains the total number of matching records, the current page
and page size, and a list of message objects.  Message objects mirror the
schema described in the November 7 API【393854398029744†L32-L36】.

Example response:

```json
{
  "total": 2,
  "page": 1,
  "page_size": 10,
  "items": [
    {
      "id": "b1e9bb83-18be-4b90-bbb8-83b7428e8e21",
      "user_id": "cd3a350e-dbd2-408f-afa0-16a072f56d23",
      "user_name": "Sophia Al‑Farsi",
      "timestamp": "2025-05-05T07:47:20.159073+00:00",
      "message": "Please book a private jet to Paris for this Friday."
    },
    {
      "id": "824dbe11-5d3f-4a6c-9e0c-0a3758fe4463",
      "user_id": "cd3a350e-dbd2-408f-afa0-16a072f56d23",
      "user_name": "Sophia Al‑Farsi",
      "timestamp": "2025-08-30T20:20:03.159354+00:00",
      "message": "I suspect overcharge in the latest invoice, could you please review it?"
    }
  ]
}
```

## Design notes (Bonus 1)

The simplest approach—and the one implemented here—is to load the
entire messages data set into memory at start‑up and perform a case‑
insensitive substring search over the `message` and `user_name` fields.  This
approach has several advantages:

* **Low latency.**  Once cached, searching 3.3 k messages in memory is
  extremely fast.  Scanning the list and filtering based on a substring
  easily satisfies the 100 ms response requirement.
* **No external dependencies.**  The project only depends on FastAPI and
  `httpx`; no database or search server is required.  Deployment is
  straightforward and the service can run anywhere Python runs.

Alternative approaches we considered include:

1. **Delegating search to the upstream API.**  The November 7 API accepts
   `skip` and `limit` parameters but does **not** provide a query parameter for
   search【393854398029744†L18-L26】.  Offloading search to the upstream API therefore
   isn’t possible without retrieving all messages.

2. **Building an inverted index in memory.**  To reduce per‑query overhead we
   could tokenize each message into terms and build a mapping from terms to
   document identifiers.  Searches would then intersect posting lists instead
   of scanning the entire list.  This would trade a small amount of
   complexity and memory overhead for slightly faster queries.  Given the
   small size of the data set, the benefit is negligible.

3. **Using a full‑text search library such as Whoosh.**  Whoosh is a
   pure‑Python search engine that can index free‑form text and uses the
   Okapi BM25 ranking function【859706475764311†L50-L56】.  It is designed to be
   fast and portable【859706475764311†L52-L63】, and could provide more
   sophisticated ranking, stemming and fuzzy matching than a simple substring
   search.  For example, Whoosh would allow prefix searches, phrase queries
   and ranking by relevance.  However, introducing Whoosh adds an extra
   dependency and requires building and maintaining an index.  For a data
   set of only a few thousand messages the overhead is not justified.

4. **Deploying an external search service (e.g. Elasticsearch).**  For larger
   or frequently updated data sets it may be desirable to index messages in
   a dedicated search engine.  An external service could handle complex
   queries, ranking and filtering at scale.  This approach introduces
   operational complexity and costs and is overkill for the current use case.

## Reducing latency to ~30 ms (Bonus 2)

The current implementation already delivers sub‑100 ms responses by
preloading messages into memory.  To push latency down toward 30 ms we
recommend the following optimisations:

1. **Optimise I/O.**  Use asynchronous HTTP requests with connection pooling to
   fetch the messages once at start‑up.  Avoid blocking calls in the request
   handler itself.

2. **Avoid scanning the entire list.**  Build a simple inverted index or use
   a dedicated search library (e.g. Whoosh).  Pre‑tokenise messages and
   construct posting lists so that a query only touches the subset of
   messages containing the search term.  Whoosh uses Okapi BM25 ranking and
   can run entirely in Python【859706475764311†L50-L56】, making it a
   good option if more advanced search features are needed.

3. **Use compiled regular expressions.**  For substring searches, compile
   regular expressions ahead of time and reuse them.  This reduces per‑query
   overhead.

4. **Parallelise search when necessary.**  For larger data sets, use
   multi‑processing or asynchronous worker pools to partition the messages and
   search them concurrently.  Given the small size of the current data set,
   concurrency is unlikely to be necessary.

## Deployment

The service can be deployed to any platform capable of running Python.
Included in the repository is a simple Dockerfile for containerised
deployment.  For example, to build and run the image locally:

```bash
docker build -t message-search .
docker run -p 8000:8000 message-search
```

This will start the API on port 8000.  When deploying to a cloud platform
(e.g. Google Cloud Run, AWS Fargate, Heroku, Render, or Railway) ensure that
the service has outbound internet access so it can retrieve the source
messages on start‑up.  The `/search` endpoint remains the only public
endpoint and can be queried by clients.

## License

This project is provided for demonstration purposes and carries no warranty."# project" 
"# project" 
"# project" 
