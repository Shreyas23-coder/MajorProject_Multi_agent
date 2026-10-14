# Alternative Vector Store Review and Decision

**Reviewed:** 2026-10-13 (UTC)  
**Purpose:** Record the alternatives reviewed after the installed ChromaDB version failed the required vulnerability audit, and the selected storage design.  
**Decision:** The user approved the Python standard-library SQLite design on 2026-10-13. ChromaDB was removed from the active lock files and virtual environment; the application and ingestion scripts now store chunks in `app.db`. No replacement package was installed. The Phase 1 retrieval acceptance gate remains to be measured against the real corpus.

## Project requirements to preserve

Phase 1 expects a local, persistent store for three collections (`vtu_notes`, `vtu_syllabus`, and `industry_trends`), cosine-distance ranking, metadata filters, and citation metadata. Chunking and the M1 retrieval gate are defined in `03_PHASE1_SPEC.md` and `PDF_TO_SQLITE_PIPELINE.md`. The selected SQLite design is being implemented and must meet the same 20-question top-five retrieval gate before Phase 1 agents are built.

## Candidate A — `sqlite-vec==0.1.9`

| Check | Result |
|---|---|
| Package name (exact) | `sqlite-vec` (Python import is `sqlite_vec`) |
| Why needed? Could an approved package or standard library do this? | Adds vector similarity search to SQLite, which is already part of the project. Python's standard-library `sqlite3` can persist vectors and metadata but has no built-in nearest-neighbor index or cosine function. |
| Official project page and source repo | The upstream project is [asg017/sqlite-vec](https://github.com/asg017/sqlite-vec); its README documents Python installation and describes the extension as a pre-v1 SQLite vector-search extension. |
| PyPI ↔ source link check | **Failed / unresolved.** The [PyPI project page](https://pypi.org/project/sqlite-vec/) says `TODO readme`, lists `todo.com` as its Homepage, and identifies one PyPI maintainer, `alex.garcia`. The upstream repository is `asg017/sqlite-vec`, but PyPI metadata does not link to that repository. Upstream docs say `pip install sqlite-vec`, but that alone does not establish that this PyPI project links back to the same source. Do not install until the maintainer/source identity is independently corrected and verified. |
| Latest stable version and upload date (≥14 days) | Latest stable: `0.1.9`, uploaded 2026-03-31; it satisfies the 14-day age rule. The newer `0.1.10` entries are alpha prereleases and are not proposed. |
| First release and number of releases | PyPI shows the first stable version `0.1.0` on 2024-08-01 and ten stable versions through `0.1.9`, alongside many alpha releases. |
| Maintainer / organization | PyPI lists one maintainer (`alex.garcia`) and no organization. The upstream GitHub account is `asg017`. The package metadata does not make their identity relationship clear. |
| Look-alike check against approved names | Not on the project's approved package list. `sqlite-vec` is not a close spelling of an approved name, based on a manual comparison; `scripts/vet_package.py` was not run as part of this research. |
| `pip-audit` / OSV result | No `pip-audit` run was made because the package is not installed. PyPI's current JSON metadata reports no vulnerability entries. OSV/GHSA records CVE-2024-46488 (heap buffer overflow) for `sqlite-vec` 0.1.1; the advisory points to 0.1.3 as the fixed release, so 0.1.9 is later than that fix. This is not a substitute for a fresh local `pip-audit` after an approved install. |
| Search for “compromised” / “malicious” | Searches did not surface a confirmed compromise report for this package. That is not proof of safety; the unresolved PyPI metadata/source mismatch remains a material concern. |
| Windows wheel / files inspected | PyPI lists a Windows x86-64 wheel for 0.1.9, SHA-256 `4a28dc12fa4b53d7b1dced22da2488fade444e96b5d16fd2d698cd670675cf32`. The wheel contents and native extension were **not** downloaded or inspected. PyPI says the wheel was not uploaded through Trusted Publishing. |
| Decision | **Do not approve at this time.** Source provenance is unresolved, and the package is pre-v1. Reconsider only after PyPI project metadata is fixed and the wheel contents, hashes, dependency inventory, and post-install audit are reviewed under the secure-install protocol. |

Sources: [PyPI project and release history](https://pypi.org/project/sqlite-vec/), [upstream repository](https://github.com/asg017/sqlite-vec), [upstream releases](https://github.com/asg017/sqlite-vec/releases), [OSV advisory GHSA-vrcx-gx3g-j3h8](https://osv.dev/vulnerability/GHSA-vrcx-gx3g-j3h8), [upstream security-advisories page](https://github.com/asg017/sqlite-vec/security/advisories).

## Candidate B — `lancedb`

| Check | Result |
|---|---|
| Package name (exact) | `lancedb` |
| Why needed? Could an approved package or standard library do this? | Provides an embedded, persistent vector database with vector queries and metadata. It can replace ChromaDB functionally, but changes application and ingestion code. SQLite plus a small local cosine scorer could cover the current project's retrieval needs without a new package, subject to a performance benchmark. |
| Official project page and source repo | [Official LanceDB docs](https://lancedb.github.io/lancedb/) and [lancedb/lancedb repository](https://github.com/lancedb/lancedb). PyPI links to that repository, and the repository publishes the Python SDK package. |
| PyPI ↔ source link check | Pass: PyPI metadata points to `github.com/lancedb/lancedb`, which is the project repository. |
| Latest version and upload date (≥14 days) | Latest stable found: `0.40.0`, uploaded 2026-10-07. On the review date it is six days old, so **fails the 14-day cooldown**. The older 0.38.0 Windows wheel is not a workaround: the protocol's age check is against the latest release, and selecting an older version would need separate security and compatibility justification. |
| First release / number of releases | Long-running project with numerous releases since 2023; recent history is frequent (0.38.0, 0.39.0, 0.40.0 in roughly five weeks). Exact lifetime count was not established in this review. |
| Maintainer / organization | LanceDB project organization and its listed PyPI maintainers. PyPI release 0.40.0 has a verified GitHub Actions publishing attestation. |
| Look-alike check against approved names | Not on the approved list; no close spelling match found by manual review. The helper was not run. |
| `pip-audit` / OSV result | Not installed, so `pip-audit` was not run. The official repository's `deny.toml` explicitly records several Rust advisories as accepted/ignored, including pending PyO3 advisories and other transitive advisories. This needs a version-specific review before considering a package approval. |
| Search for “compromised” / “malicious” | No confirmed package compromise surfaced in the reviewed results. The current release's trusted-publishing attestation is a positive provenance signal, not a vulnerability audit. |
| Windows wheel / dependencies inspected | A 0.38.0 Windows x64 ABI3 wheel exists, but is about 104 MB. Its declared base dependencies include `numpy`, `pyarrow`, `pydantic`, `lance-namespace`, and other packages; transitive closure, hashes, wheel contents, and current-version Windows artifact were not fully reviewed. No artifact was downloaded. |
| Decision | **Do not approve now.** The latest release fails the cooldown, and the dependency footprint/advisory exceptions need more review. Reassess after the cooldown and a complete lockfile vetting report. |

Sources: [PyPI release history](https://pypi.org/project/lancedb/), [PyPI 0.38.0 metadata and wheel list](https://pypi.org/pypi/lancedb/0.38.0/json), [official Python API and local persistence docs](https://lancedb.github.io/lancedb/python/python/), [official repository advisory policy](https://github.com/lancedb/lancedb/blob/main/deny.toml), [security advisories](https://github.com/lancedb/lancedb/security/advisories).

## Candidate C — Existing Python `sqlite3` (no added package)

| Check | Result |
|---|---|
| Package name | None. `sqlite3`, `json`, `struct`, and `math` are in Python's standard library. |
| Fit | Store each chunk, its embedding bytes, collection name, and citation/filter metadata in a SQLite table. Apply allowed metadata filters in SQL, compute cosine similarity for remaining rows, then sort and return top-k chunks. This preserves local persistence and cosine retrieval without installing another package. |
| Trade-off | This is a small custom vector-search implementation, not an indexed vector database. Query cost grows with the number of candidate vectors and dimensions. It may be sufficient for the current single-user study project, but that must be measured using the real dataset and the Phase 1 M1 top-five retrieval test. No performance claim has been verified. |
| Project impact | Requires replacing the former ChromaDB ingestion/retrieval code and updating the architecture, pipeline guide, and dependency locks. The user approved this change on 2026-10-13. |
| Security / installation | No third-party package, package installer, new wheel, or transitive dependency is involved. Continue to bind SQL parameters and avoid loading SQLite extensions. |
| Decision | **Selected with the user's approval on 2026-10-13.** Implement the standard-library SQLite cosine-search path, then measure it against the M1 retrieval and latency gate. |

## Recommendation and next decision

Neither package-based candidate was ready to install under `05_SECURE_INSTALL_PROTOCOL.md`: `sqlite-vec` had unresolved PyPI-to-source provenance, and LanceDB's newest release was too recent for the cooldown and carried a substantial dependency tree with advisory exceptions to review. The user approved standard-library SQLite on 2026-10-13.

The approved plan is:

1. Use standard-library SQLite cosine search for Phase 1 and measure M1 retrieval and latency.
2. Revisit an indexed vector store only if the SQLite scan is too slow, after reviewing its current release, wheels, complete dependency list, and security findings.

This decision approves the standard-library SQLite architecture only. Any future package install still requires explicit approval after its full vetting report, per `05_SECURE_INSTALL_PROTOCOL.md`.
