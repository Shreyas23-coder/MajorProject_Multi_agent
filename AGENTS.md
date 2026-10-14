# Project guidance

Read the project specifications in Docs/ before changing project behavior. Treat them as project requirements and reference material.

Follow Docs/05_SECURE_INSTALL_PROTOCOL.md for dependency and model installation. Do not install packages from unpinned commands or create secrets in source files.

Project data locations:
- Data/engineering/: original PDFs; do not modify them.
- Data/Markdown/: generated Markdown from the engineering PDFs.
- Data/trend/: curated industry Markdown; do not modify these source files during ingestion.
- SQLite is the only database. Store Phase 1 chunks, metadata, and embeddings in the `document_chunks` table in `app.db`, alongside Phase 2 application records. Do not add ChromaDB or another vector-store package without a new review.
- The standard-library cosine search scans matching SQLite rows; retain the M1 retrieval and latency gate.

The project targets Python 3.11 or 3.12. Keep Phase 1 and Phase 2 application code in app/phase1/ and app/phase2/, with shared pages in app/static/.
