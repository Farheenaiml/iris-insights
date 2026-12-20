import numpy as np
from typing import Any, List

class EmbeddingModel:
    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.model_name = model_name
        self.model: Any | None = None

    def _load_model(self) -> Any:
        if self.model is None:
            import torch
            from sentence_transformers import SentenceTransformer

            torch.set_num_threads(1)
            self.model = SentenceTransformer(self.model_name, device="cpu")
        return self.model

    def embed_texts(self, texts: List[str], batch_size: int = 32) -> np.ndarray:
        """
        Generate embeddings for a list of texts in batches.
        """
        embeddings = self._load_model().encode(texts, batch_size=batch_size, show_progress_bar=False)
        return np.array(embeddings)
        
    def embed_query(self, query: str) -> np.ndarray:
        return self._load_model().encode([query])[0]
