from typing import Optional, List
from chromadb.utils import embedding_functions
from chromadb.api.types import EmbeddingFunction, Documents, Embeddings
import httpx


class OllamaEmbeddingFunction(EmbeddingFunction):
    def __init__(
        self,
        model: str = "qwen3-embedding:0.6b-fp16",
        host: str = "http://localhost:11434"
    ):
        self.model = model
        self.host = host.rstrip("/")
    
    def __call__(self, input: Documents) -> Embeddings:
        embeddings = []
        with httpx.Client(timeout=60.0) as client:
            for text in input:
                response = client.post(
                    f"{self.host}/api/embeddings",
                    json={
                        "model": self.model,
                        "prompt": text
                    }
                )
                response.raise_for_status()
                data = response.json()
                embeddings.append(data["embedding"])
        return embeddings


def get_embedding_function(
    model: str = "text-embedding-3-small",
    api_key: Optional[str] = None,
    provider: str = "openai",
    base_url: Optional[str] = None
):
    if provider == "ollama":
        return OllamaEmbeddingFunction(
            model=model,
            host=base_url or "http://localhost:11434"
        )
    
    if provider == "openai" and api_key:
        return embedding_functions.OpenAIEmbeddingFunction(
            api_key=api_key,
            model_name=model,
            api_base=base_url
        )
    
    if provider == "huggingface":
        return embedding_functions.SentenceTransformerEmbeddingFunction(
            model_name=model
        )
    
    if provider == "cohere" and api_key:
        return embedding_functions.CohereEmbeddingFunction(
            api_key=api_key,
            model_name=model
        )
    
    return embedding_functions.DefaultEmbeddingFunction()


__all__ = ["get_embedding_function", "OllamaEmbeddingFunction"]
