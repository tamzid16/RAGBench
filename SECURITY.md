# Security

RAGBench is a local/self-hosted evaluation laboratory. Uploaded content is parsed as data and is never executed.

## Document handling

- accepted uploads are limited to PDF, DOCX, TXT, and Markdown
- filenames are reduced to a sanitized basename and stored with a generated UUID prefix
- both per-file and total batch sizes are bounded
- extracted text length is capped before persistence
- PDF and DOCX signatures/containers are validated before parsing
- DOCX archives reject unsafe paths, excessive entry counts, oversized expansion, and suspicious compression ratios
- TXT/Markdown reject NUL bytes and invalid UTF-8
- parser failures return controlled client errors
- deleting a dataset/document removes only files under the configured upload directory

## Model and network boundaries

The generation integration talks only to the configured Ollama endpoint. RAGBench does not include autonomous browsing, shell execution, arbitrary tool calling, or execution of uploaded documents.

## Deployment boundary

RAGBench intentionally ships as a self-hosted/single-user engineering lab and does **not** include multi-user authentication. Do not expose the API directly to the public internet. Put it behind an authenticated reverse proxy/VPN if remote access is required.

Docker Compose credentials are development defaults, not production secrets. Replace them before deploying outside a trusted development environment. Keep `.env` files out of source control; the repository includes only `.env.example`.

## Experiment integrity

After a dataset is referenced by an experiment run, its documents and questions are locked until all runs for that dataset are deleted. This is an evaluation-integrity control rather than an access-control feature: it prevents corpus/label edits from silently invalidating comparisons.

## Reporting

For security issues, use a private repository security advisory rather than a public issue when possible.
