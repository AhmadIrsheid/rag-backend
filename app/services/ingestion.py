import os
import pickle
import re
from collections import defaultdict
from langchain_unstructured import UnstructuredLoader
import config

def parse_and_chunk():
    """قراءة ملف الـ PDF، تقطيعه، واستخراج الصور وربطها"""
    
    if not config.PDF_PATH:
        raise FileNotFoundError("No PDF file found in the data directory.")

    print(f"[*] Processing Document: {config.PDF_PATH.name}")

    # تهيئة مجلدات الـ Cache الخاصة بالملف الحالي
    doc_cache_dir = config.CACHE_DIR / config.PDF_PATH.stem
    doc_cache_dir.mkdir(parents=True, exist_ok=True)
    images_dir = doc_cache_dir / "images"
    images_dir.mkdir(exist_ok=True)
    chunks_cache_file = doc_cache_dir / "chunks.pkl"

    # إضافة مسار Tesseract للويندوز
    if os.path.isdir(config.TESSERACT_DIR) and config.TESSERACT_DIR not in os.environ["PATH"]:
        os.environ["PATH"] = config.TESSERACT_DIR + os.pathsep + os.environ["PATH"]

    # 1. التحقق من وجود Cache
    if chunks_cache_file.exists():
        with open(chunks_cache_file, "rb") as f:
            chunks = pickle.load(f)
        print(f"[*] Loaded {len(chunks)} chunks from cache.")
        return chunks, images_dir

    # 2. القراءة والتقطيع (إذا لم يكن هناك Cache)
    print("[*] Parsing and chunking PDF... This might take a while.")
    loader = UnstructuredLoader(
        file_path=str(config.PDF_PATH),
        strategy="fast",
        extract_image_block_types=["Image", "Table"],
        extract_image_block_output_dir=str(images_dir),
        chunking_strategy="by_title",
        max_characters=1400,
        new_after_n_chars=1200,
        combine_text_under_n_chars=250,
        overlap=140,
    )
    chunks = loader.load()

    # 3. ربط الصور بالنصوص (Linking Images)
    saved_images = sorted(p for p in images_dir.glob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    images_by_page = defaultdict(list)
    
    for p in saved_images:
        m = re.search(r"-(\d+)-\d+$", p.stem)
        if m:
            images_by_page[int(m.group(1))].append(str(p))

    for c in chunks:
        page = c.metadata.get("page_number")
        c.metadata["image_paths"] = images_by_page.get(page, [])

    # 4. حفظ النتيجة (Caching)
    with open(chunks_cache_file, "wb") as f:
        pickle.dump(chunks, f)
        
    print(f"[*] Parsed and cached {len(chunks)} chunks.")
    return chunks, images_dir