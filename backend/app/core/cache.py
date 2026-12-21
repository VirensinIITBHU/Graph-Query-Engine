from langchain_community.cache import RedisSemanticCache
from langchain_openai import OpenAIEmbeddings
from langchain.globals import set_llm_cache
import os

def init_semantic_cache():
    
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
    embeddings = OpenAIEmbeddings(
        model=os.getenv("EMBEDDING_MODEL", "openai/text-embedding-3-small"),
        api_key=os.getenv("EMBEDDING_API_KEY"),
        base_url=os.getenv("EMBEDDING_BASE_URL", "https://openrouter.ai/api/v1"),
        # Send plain strings: OpenRouter rejects the token-array input langchain sends by default.
        check_embedding_ctx_length=False,
    )
    
    set_llm_cache(RedisSemanticCache(
        embedding=embeddings,
        redis_url=redis_url,
        score_threshold=0.95 
    ))