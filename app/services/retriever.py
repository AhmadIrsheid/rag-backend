from sentence_transformers import CrossEncoder
import config

# تحميل الـ Reranker مرة واحدة لتجنب بطء التحميل مع كل سؤال
print(f"[*] Loading Reranker Model: {config.RERANKER_MODEL_NAME}")
reranker_model = CrossEncoder(config.RERANKER_MODEL_NAME)

def retrieve_and_rerank(query, vectorstore, initial_k=50, top_k=5):
    """البحث الأولي ثم إعادة الترتيب الدقيق"""
    
    # 1. البحث السريع (Vector Search)
    retriever = vectorstore.as_retriever(search_kwargs={"k": initial_k})
    candidates = retriever.invoke(query)
    print(f"\n[*] Retrieved {len(candidates)} candidate chunks from database.")

    # 2. إعادة الترتيب (Reranking)
    scores = reranker_model.predict([(query, d.page_content) for d in candidates])
    
    # دمج السكور مع القطع وترتيبها تنازلياً
    ranked = sorted(zip(scores, candidates), key=lambda x: x[0], reverse=True)
    
    # أخذ أفضل النتائج
    top_chunks = [d for _, d in ranked[:top_k]]
    
    print(f"[*] Reranking complete. Kept top {top_k} chunks.")
    return top_chunks