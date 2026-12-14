# Native M1 architecture

```text
Edge -> Next.js :3000 -> FastAPI :8000 -> PostgreSQL + vector
                              |                    ^
                              v                    |
                        private blobs <- Python job worker -> parser subprocess
```

The modular API authenticates membership per request. The Next.js proxy forwards same-origin cookies. A document and its first job are committed together. LocalStorage uses generated UUIDs beneath .local/blobs. The database stores the hash, reference and metadata. There is no public file mount.

The native launcher starts the API, web application and one worker. PostgreSQL SKIP LOCKED serializes claims across workers. Each committed claim becomes processing before parsing. The worker verifies the hash, runs a time-limited parser, then stores pages, a typed draft and the final job status in one transaction. Stalled claims older than two minutes fail on the next worker scan. Review locks the document, verifies version, source and membership, and commits the decision with an audit event. Read-only views expose approved facts.

Settings and profile are read-only. Storage is host-local. Hosting would require shared private storage and independently supervised workers.
