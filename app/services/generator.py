from transformers import pipeline
import config

# متغير عالمي للحفاظ على النموذج في الذاكرة
_generator_pipeline = None

def get_generator():
    """تحميل نموذج التوليد (LLM) في الذاكرة"""
    global _generator_pipeline
    if _generator_pipeline is None:
        print(f"[*] Loading Generator Model: {config.GENERATOR_MODEL_NAME}")
        _generator_pipeline = pipeline("text-generation", model=config.GENERATOR_MODEL_NAME, dtype="auto")
    return _generator_pipeline

def generate_answer(query, context_chunks):
    """توليد الإجابة بناءً على السياق فقط"""
    
    generator = get_generator()
    
    # تجميع النصوص المستخرجة
    context_text = "\n\n---\n\n".join(d.page_content for d in context_chunks)
    
    # بناء الـ Prompt
    messages = [
        {
            "role": "system", 
            "content": "You are a security-controls assistant. Answer ONLY from the context below. If the answer is not in the context, say you don't know."
        },
        {
            "role": "user", 
            "content": f"Context:\n{context_text}\n\nQuestion: {query}"
        },
    ]

    print("[*] Generating answer...")
    out = generator(messages, max_new_tokens=256, do_sample=False)
    
    # استخراج النص النهائي
    answer = out[0]["generated_text"][-1]["content"].strip()
    return answer