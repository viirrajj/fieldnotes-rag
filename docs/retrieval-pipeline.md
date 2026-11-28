# Retrieval pipeline

## From question to context

The chat service splits each source into overlapping passages. With an embedding key configured, every passage receives a vector from the embedding model and is upserted into a local persistent Chroma collection with its source metadata. At query time, the question is embedded with the same model and Chroma returns the nearest passages using cosine distance. The highest scoring passages are sent to the answer model as the only reference material.

When embeddings are not configured or the embedding service is unavailable, the service scores passages with weighted term overlap. This keeps the local demo usable while preserving the retrieval and citation flow.

## Context selection

The first few high scoring passages form the answer context. A short overlap prevents paragraph boundaries from dropping important details. Each passage keeps its document name and ordinal so the answer can cite a stable source label and the interface can show the retrieved excerpt.

## Grounded answers

The answer prompt asks the model to stay within the retrieved context and use bracketed source numbers such as `[1]`. If the library does not contain relevant information, the assistant should say that it cannot find support in the indexed sources. Citations are rendered as links to the matching passage.
