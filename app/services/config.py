import os
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
import ssl
import pathlib
import certifi
import httpx
import huggingface_hub as hub
import truststore


# ==========================================
# Paths & Directories (defined first to be used everywhere)
# ==========================================
BASE_DIR = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

# ==========================================
# 1. SSL & Corporate Proxy Configuration
# ==========================================
def setup_ssl_and_proxy():
    """تهيئة شهادات الأمان لتجاوز جدار حماية الشركة (Corporate Proxy)"""
    truststore.inject_into_ssl()
    
    # مسارات شهادات الشركة (كما هي في جهازك)
    _PROXY_CA = BASE_DIR / "proxy-ca 3.crt"
    _BUNDLE = BASE_DIR / "corp-ca-bundle.pem"

    if not _BUNDLE.exists() and _PROXY_CA.exists():
        _BUNDLE.write_text(
            pathlib.Path(certifi.where()).read_text(encoding="utf-8")
            + "\n" + _PROXY_CA.read_text(encoding="utf-8"),
            encoding="utf-8",
        )

    if _BUNDLE.exists():
        _SSL_CTX = ssl.create_default_context(cafile=str(_BUNDLE))
                # Offline mode: models load from local cache, no proxy needed
        # hub.set_client_factory(lambda: httpx.Client(follow_redirects=True, timeout=None, verify=_SSL_CTX))
        print(f"[*] HF offline mode — loading models from local cache")


    os.environ["REQUESTS_CA_BUNDLE"] = certifi.where()
    os.environ["SSL_CERT_FILE"]      = certifi.where()
    os.environ["CURL_CA_BUNDLE"]     = certifi.where()
    os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "0"

# ==========================================
# 2. Paths & Directories
# ==========================================
CACHE_DIR = BASE_DIR / ".cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# البحث عن أول ملف PDF في مجلد البيانات
try:
    PDF_PATH = next(DATA_DIR.glob("*.pdf"))
except StopIteration:
    PDF_PATH = None

# إعداد Tesseract للويندوز
TESSERACT_DIR = r"C:\Program Files\Tesseract-OCR"

# ==========================================
# 3. Model Names
# ==========================================
EMBEDDING_MODEL_NAME = "BAAI/bge-small-en-v1.5"
RERANKER_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"
GENERATOR_MODEL_NAME = "Qwen/Qwen2.5-0.5B-Instruct"
JUDGE_MODEL_NAME = "Qwen/Qwen2.5-1.5B-Instruct"  # <--- تأكد من وجود هذا السطر


# ==========================================
# 4. Database Config
# ==========================================
INDEX_NAME = "RagChunks"
CHROMA_DIR = CACHE_DIR / "chroma"

# تنفيذ تهيئة الـ SSL عند استدعاء هذا الملف
setup_ssl_and_proxy()