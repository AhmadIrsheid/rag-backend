import json
import copy
import weaviate
from langchain_weaviate import WeaviateVectorStore
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
import config

def get_embeddings_model():
    """تهيئة نموذج تحويل النصوص إلى أرقام (Embeddings)"""
    print(f"[*] Loading Embedding Model: {config.EMBEDDING_MODEL_NAME}")
    return HuggingFaceEmbeddings(
        model_name=config.EMBEDDING_MODEL_NAME,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )

def _chroma_safe(doc):
    """تنظيف الـ Metadata لتتوافق مع Chroma (تحويل الـ Lists إلى Strings)"""
    d = copy.copy(doc)
    d.metadata = {
        k: (v if isinstance(v, (str, int, float, bool)) or v is None else json.dumps(v))
        for k, v in doc.metadata.items()
    }
    return d

def build_or_load_vector_store(chunks, embeddings):
    """بناء قاعدة البيانات أو تحميلها إذا كانت موجودة (Weaviate أو Chroma)"""
    try:
        # محاولة الاتصال بـ Weaviate
        client = weaviate.connect_to_local()
        assert client.is_ready()
        print("[*] Connected to local Weaviate instance.")
        
        if client.collections.exists(config.INDEX_NAME):
            client.collections.delete(config.INDEX_NAME)
            
        vectorstore = WeaviateVectorStore.from_documents(
            chunks, embedding=embeddings, client=client,
            index_name=config.INDEX_NAME, text_key="text",
        )
        print(f"[*] Stored {len(chunks)} chunks in Weaviate.")
        return vectorstore

    except Exception as e:
        # الخطة البديلة: استخدام Chroma
        print(f"[*] Weaviate not reachable. Using Chroma fallback.")
        
        vectorstore = Chroma(
            collection_name=config.INDEX_NAME, 
            embedding_function=embeddings,
            persist_directory=str(config.CHROMA_DIR),
        )
        
        # إذا تم تمرير Chunks، نقوم بإعادة بناء القاعدة لتجنب التكرار
        if chunks:
            print("[*] Resetting and populating Chroma database...")
            vectorstore.reset_collection()
            vectorstore.add_documents([_chroma_safe(c) for c in chunks])
            print(f"[*] Stored {len(chunks)} chunks in Chroma.")
            
        return vectorstore

def delete_document_vectors(vectorstore, filename):
    """Delete all vectors whose metadata filename matches the given file.
    Returns the number of vectors removed (best-effort)."""
    if vectorstore is None:
        return 0
    try:
        col = vectorstore._collection  # underlying chromadb collection
        existing = col.get(where={"filename": filename})
        ids = existing.get("ids", []) if isinstance(existing, dict) else []
        if ids:
            col.delete(ids=ids)
        return len(ids)
    except Exception as e:
        print(f"[DELETE] Vector delete failed: {e}")
        try:
            vectorstore.delete(where={"filename": filename})
            return -1
        except Exception as e2:
            print(f"[DELETE] Fallback delete failed: {e2}")
            return 0
