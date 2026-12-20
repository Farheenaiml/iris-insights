from .embeddings import EmbeddingModel
from .vector_store import FaissVectorStore
from collections import Counter
import math
import os
import re
import time
from typing import List, Dict, Tuple

class Retriever:
    def __init__(self, embedding_model: EmbeddingModel, vector_store: FaissVectorStore):
        self.embedding_model = embedding_model
        self.vector_store = vector_store
        self.lightweight = os.getenv("IRIS_LIGHTWEIGHT_RETRIEVAL", "").lower() in {"1", "true", "yes"}
        self.lexical_documents = list(vector_store.metadata)

    def add_lexical_documents(self, documents: List[Dict]) -> None:
        self.lexical_documents.extend(documents)
        
    def retrieve(self, query: str, top_k: int = 5) -> Tuple[List[Dict], float]:
        start_time = time.time()
        if self.lightweight:
            query_terms = set(re.findall(r"[a-z0-9]+", query.lower()))
            if not query_terms or not self.lexical_documents:
                return [], time.time() - start_time

            documents = []
            document_frequency = Counter()
            for metadata in self.lexical_documents:
                terms = re.findall(r"[a-z0-9]+", str(metadata.get("text", "")).lower())
                term_counts = Counter(terms)
                documents.append((metadata, term_counts, len(terms)))
                document_frequency.update(term_counts.keys())

            average_length = max(
                1.0,
                sum(length for _, _, length in documents) / len(documents),
            )
            ranked = []
            for metadata, term_counts, length in documents:
                score = 0.0
                for term in query_terms:
                    frequency = term_counts[term]
                    if frequency:
                        inverse_frequency = math.log(
                            1 + (len(documents) - document_frequency[term] + 0.5)
                            / (document_frequency[term] + 0.5)
                        )
                        score += inverse_frequency * (
                            frequency * 2.2
                            / (frequency + 1.2 * (0.25 + 0.75 * length / average_length))
                        )
                if score > 0:
                    ranked.append((score, metadata))

            ranked.sort(key=lambda item: item[0], reverse=True)
            retrieved_chunks = [
                {
                    "text": metadata.get("text", ""),
                    "metadata": metadata,
                    "distance": 1 / (1 + score),
                }
                for score, metadata in ranked[:max(0, top_k)]
            ]
            return retrieved_chunks, time.time() - start_time

        query_emb = self.embedding_model.embed_query(query)
        results = self.vector_store.search(query_emb, top_k=top_k)
        
        retrieved_chunks = []
        for meta, distance in results:
            retrieved_chunks.append({
                "text": meta.get("text", ""),
                "metadata": meta,
                "distance": distance
            })
            
        retrieval_time = time.time() - start_time
        return retrieved_chunks, retrieval_time
