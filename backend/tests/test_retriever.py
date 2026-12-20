import os
import unittest
from unittest.mock import patch

from rag.retriever import Retriever


class UnusedEmbeddingModel:
    def embed_query(self, query):
        raise AssertionError("lightweight retrieval must not load embeddings")


class MemoryVectorStore:
    def __init__(self, metadata):
        self.metadata = metadata

    def search(self, query_embedding, top_k=5):
        return [(metadata, 0.1) for metadata in self.metadata[:top_k]]


class EmbeddingModel:
    def embed_query(self, query):
        return [1.0]


class LightweightRetrieverTests(unittest.TestCase):
    def make_retriever(self, metadata):
        with patch.dict(os.environ, {"IRIS_LIGHTWEIGHT_RETRIEVAL": "true"}):
            return Retriever(UnusedEmbeddingModel(), MemoryVectorStore(metadata))

    def test_ranks_matching_documents_without_embeddings(self):
        retriever = self.make_retriever([
            {"text": "Dermabond was compared with sutures for wound closure."},
            {"text": "Atenolol is used in treatment of hypertension."},
            {"text": "Sutures close wounds, while Dermabond is another closure method."},
        ])

        results, _ = retriever.retrieve("Dermabond sutures", top_k=2)

        self.assertEqual(len(results), 2)
        self.assertIn("dermabond", results[0]["text"].lower())
        self.assertIn("sutures", results[0]["text"].lower())
        self.assertGreaterEqual(results[0]["distance"], 0)

    def test_returns_no_results_when_no_terms_match(self):
        retriever = self.make_retriever([{"text": "Atenolol treats hypertension."}])

        results, _ = retriever.retrieve("Dermabond sutures")

        self.assertEqual(results, [])

    def test_added_documents_are_searchable_without_embeddings(self):
        retriever = self.make_retriever([])
        retriever.add_lexical_documents([{"text": "Dermabond closes wounds."}])

        results, _ = retriever.retrieve("Dermabond")

        self.assertEqual(len(results), 1)

    def test_default_mode_keeps_vector_retrieval(self):
        metadata = [{"text": "Dermabond closes wounds."}]
        with patch.dict(os.environ, {"IRIS_LIGHTWEIGHT_RETRIEVAL": "false"}):
            retriever = Retriever(EmbeddingModel(), MemoryVectorStore(metadata))

        results, _ = retriever.retrieve("anything")

        self.assertEqual(results[0]["text"], metadata[0]["text"])


if __name__ == "__main__":
    unittest.main()
