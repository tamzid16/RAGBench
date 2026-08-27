# Retrieval Foundations

Retrieval-Augmented Generation separates evidence selection from answer generation. A query is transformed into a representation that can be compared with indexed document chunks. Dense retrieval represents text as vectors and commonly ranks candidates with cosine similarity. Sparse retrieval uses lexical statistics rather than embedding geometry.

Chunking changes what the retriever can see. Small chunks can improve localization but may lose surrounding context. Large chunks preserve context but can dilute the signal used for retrieval. Overlap helps preserve concepts that cross chunk boundaries, at the cost of a larger index and more duplicate evidence.

Top-k is another retrieval control. A larger k can improve recall but increases context size and may introduce irrelevant material. A small k reduces context noise but can miss useful evidence.
