# An external check on the paper finder

28 December 2026. The application’s text model has already been developed using the example notebook and the 2021 metadata snapshot. No MIR rows trained the distributed weights. I inspected the development CSV headers and group counts. The test split has not yet been retrieved or scored.

## Task

Use the chronological development and test CSVs from [Garikaparthi and colleagues, ACL 2025](https://aclanthology.org/2025.acl-long.1390/), pinned to [the dataset repository](https://github.com/Anikethh/Methodology-Inspiration-Retrieval/tree/5a793828a6894856123819cefa637b3e21bd5477). Keep the material local. Only aggregate counts and scores will ship. A user of the optional reproduction script needs to obtain the same files under the upstream [terms](https://github.com/Anikethh/Methodology-Inspiration-Retrieval/blob/5a793828a6894856123819cefa637b3e21bd5477/LICENSE), including conditions on MultiCite-derived material.

Use one problem statement per actual citing ID and one abstract per unique cited paper ID within the split. Include every target from that split in each candidate pool. A cited paper is a labeled inspiration if at least one of its contexts for the query has inspirational = 1. This collapses repeated citation contexts and mixed intents to a single positive label. Report the number of mixed edges, duplicate abstracts, queries without positives and cross-split duplicate proposals. Do not pass citation text, intents, keywords, citing abstracts, dates or paper IDs to the scorer. Ties use the lexical order of the cited ID. Use all queries with at least one positive. Exclude test queries whose full normalized proposal already appears in development.

## Comparisons

Evaluate first-return relevance, any positive in five, mean fraction of positives retrieved in five, and mean reciprocal rank of the first positive. Primary measure is the mean fraction of positives retrieved in five. Record expected recall for a uniform random ordering, BM25, normalized literal similarity using the same vocabulary as the notebook, and that similarity plus the learned mechanism link. Also count the number of queries with a positive above the application’s display cutoff among its first five displayed items. Report missed queries including abstentions. Do not tune the scorer on test outcomes.

This is a problem-to-method association task in a restricted pool, not a reproduction of the authors' full protocol. Labels are incomplete and many useful documents may be unmarked. These mainly NLP proposals have no dated failure gates. The text model uses newer metadata than the queries, so the result cannot be a historical forecast. No conclusion about real-world novelty, degree of interdisciplinarity or clinical, scientific or commercial utility follows from it.
