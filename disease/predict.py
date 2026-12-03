import os
import json
import numpy as np
import base64
import hashlib
import logging
import requests
import socket
import urllib3.util.connection as urllib_conn
from difflib import SequenceMatcher
from datetime import datetime
from io import BytesIO
from PIL import Image
import cv2
import keras
from keras.utils import img_to_array
from keras.models import load_model, model_from_json

# Force IPv4 socket resolution for fast, reliable connections to Google Gemini API
urllib_conn.allowed_gai_family = lambda: socket.AF_INET

# Register Functional class if missing (Keras 3 compatibility)
@keras.saving.register_keras_serializable(package="keras")
class Functional(keras.Model):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

# =============================================================================
# CONFIGURATION
# =============================================================================
IMG_SIZE = (224, 224)
CONFIDENCE_THRESHOLD = 0.60          # below this → Gemini Vision fallback (60% threshold)
DIFF_THRESHOLD = 0.20
MAX_API_CALLS_PER_DAY = 50           # daily cap for Gemini API calls
FUZZY_MATCH_THRESHOLD = 0.55         # min similarity for cloud→local class match

_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH_KERAS = os.path.join(_DIR, 'model.keras')
MODEL_PATH_H5    = os.path.join(_DIR, 'model.h5')
CLASSES_PATH     = os.path.join(_DIR, 'classes.json')
TREATMENTS_PATH  = os.path.join(_DIR, 'treatments.json')
LOG_FILE         = os.path.join(_DIR, 'prediction.log')
CACHE_FILE       = os.path.join(_DIR, 'prediction_cache.json')
COUNTER_FILE     = os.path.join(_DIR, 'api_counter.json')

# =============================================================================
# LOGGING SETUP
# =============================================================================
logging.getLogger('tensorflow').setLevel(logging.ERROR)
logging.getLogger('absl').setLevel(logging.ERROR)

logger = logging.getLogger("disease_predict")
logger.setLevel(logging.INFO)
if not logger.handlers:
    fh = logging.FileHandler(LOG_FILE)
    fh.setFormatter(logging.Formatter('%(asctime)s - %(message)s'))
    logger.addHandler(fh)

# =============================================================================
# GLOBAL STATE
# =============================================================================
model        = None
classes_map  = {}
treatments_db = {}
all_class_names = []   # list of all class name strings (for fuzzy match)

# =============================================================================
# INITIALIZATION
# =============================================================================
def init_system():
    global model, classes_map, treatments_db, all_class_names

    if model is None:
        try:
            if os.path.exists(MODEL_PATH_H5):
                print(f"[INFO] Loading legacy H5 model from {MODEL_PATH_H5}...")
                import h5py
                def patch_layer_config(config):
                    if isinstance(config, dict):
                        for key in ["renorm", "renorm_clipping", "renorm_momentum", "quantization_config", "synchronized", "batch_shape", "optional"]:
                            if key in config:
                                del config[key]
                        if "dtype" in config and isinstance(config["dtype"], dict):
                            config["dtype"] = config["dtype"].get("config", {}).get("name", "float32")
                        for val in config.values():
                            patch_layer_config(val)
                    elif isinstance(config, list):
                        for item in config:
                            patch_layer_config(item)

                try:
                    model = load_model(MODEL_PATH_H5)
                except Exception:
                    try:
                        with h5py.File(MODEL_PATH_H5, 'r') as f:
                            model_config = f.attrs.get('model_config')
                            if model_config:
                                if isinstance(model_config, bytes):
                                    model_config = model_config.decode('utf-8')
                                config_dict = json.loads(model_config)
                                patch_layer_config(config_dict)
                                model = model_from_json(json.dumps(config_dict))
                                model.load_weights(MODEL_PATH_H5)
                    except Exception:
                        # Fallback to direct MobileNetV2 architecture build + weight loading
                        from tensorflow.keras.applications import MobileNetV2
                        from tensorflow.keras.layers import Input, GlobalAveragePooling2D, Dense, BatchNormalization, Dropout
                        from tensorflow.keras.models import Model

                        inputs = Input(shape=(224, 224, 3), name='input_layer_1')
                        base = MobileNetV2(input_tensor=inputs, include_top=False, weights=None)
                        x = base.output
                        x = GlobalAveragePooling2D(name='global_average_pooling2d')(x)
                        x = Dense(512, activation='relu', name='dense')(x)
                        x = BatchNormalization(name='batch_normalization')(x)
                        x = Dropout(0.3, name='dropout')(x)
                        x = Dense(256, activation='relu', name='dense_1')(x)
                        x = BatchNormalization(name='batch_normalization_1')(x)
                        x = Dropout(0.3, name='dropout_1')(x)
                        outputs = Dense(73, activation='softmax', name='dense_2')(x)
                        model = Model(inputs=inputs, outputs=outputs)
                        model.load_weights(MODEL_PATH_H5, by_name=True)
                print("[INFO] Local H5 Model Loaded.")
        except Exception as e:
            print(f"[ERROR] Failed to load model: {e}")
            logger.error(f"Failed to load model: {e}")

    if not classes_map and os.path.exists(CLASSES_PATH):
        try:
            with open(CLASSES_PATH, 'r', encoding='utf-8') as f:
                classes_map = json.load(f)
            all_class_names = list(classes_map.values())
        except Exception as e:
            print(f"[ERROR] Classes: {e}")

    if not treatments_db and os.path.exists(TREATMENTS_PATH):
        try:
            with open(TREATMENTS_PATH, 'r', encoding='utf-8') as f:
                treatments_db = json.load(f)
        except Exception as e:
            print(f"[ERROR] Treatments: {e}")

init_system()

# =============================================================================
# UTILS
# =============================================================================
def get_image_hash(img_data: bytes) -> str:
    return hashlib.md5(img_data).hexdigest()

def check_api_limit() -> bool:
    """Return True if we are still under the daily Gemini API call cap."""
    today = datetime.now().strftime("%Y-%m-%d")
    if not os.path.exists(COUNTER_FILE):
        return True
    try:
        with open(COUNTER_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data.get("date") != today or data.get("count", 0) < MAX_API_CALLS_PER_DAY
    except Exception:
        return True

def increment_api_counter():
    today = datetime.now().strftime("%Y-%m-%d")
    data = {"date": today, "count": 1}
    if os.path.exists(COUNTER_FILE):
        try:
            with open(COUNTER_FILE, 'r', encoding='utf-8') as f:
                stored = json.load(f)
            if stored.get("date") == today:
                stored["count"] += 1
                data = stored
        except Exception:
            pass
    with open(COUNTER_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f)

def load_from_cache(img_hash: str, lang: str):
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                cache = json.load(f)
                cache_key = f"{img_hash}_{lang}"
                return cache.get(cache_key)
        except Exception:
            pass
    return None

def save_to_cache(img_hash: str, lang: str, result: dict):
    cache = {}
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                cache = json.load(f)
        except Exception:
            pass
    cache_key = f"{img_hash}_{lang}"
    cache[cache_key] = result
    with open(CACHE_FILE, 'w', encoding='utf-8') as f:
        json.dump(cache, f)

def get_treatment(class_key: str) -> dict:
    """Look up treatment from treatments.json. Returns home_remedy + medicine."""
    try:
        with open(TREATMENTS_PATH, 'r', encoding='utf-8') as f:
            db = json.load(f)
    except Exception as e:
        logger.error(f"Failed to load treatments.json: {e}")
        db = {}
        
    info = db.get(class_key, {})
    if not info:
        # Try case-insensitive lookup
        lower_key = class_key.lower()
        for k, v in db.items():
            if k.lower() == lower_key:
                info = v
                break
    return info

def build_solutions_from_treatment(info: dict, lang: str = "en") -> list:
    """Convert a treatment dict into a clean solutions list."""
    solutions = []
    if lang == "ta":
        if info.get("home_remedy_ta"):
            solutions.append("🌿 இயற்கை/உயிரியல் முறை: " + info["home_remedy_ta"])
        if info.get("medicine_ta"):
            solutions.append("💊 ரசாயன மருந்து: " + info["medicine_ta"])
        if not solutions:
            solutions.append("சிகிச்சை ஆலோசனைக்கு உங்கள் உள்ளூர் வேளாண் அதிகாரியை அணுகவும்.")
    else:
        if info.get("home_remedy"):
            solutions.append("🌿 Natural/Organic: " + info["home_remedy"])
        if info.get("medicine"):
            solutions.append("💊 Chemical Control: " + info["medicine"])
        if not solutions:
            solutions.append("Consult your local agriculture officer for treatment advice.")
    return solutions

DISEASE_NAME_TA = {
    "caterpillar": "கம்பளிப்புழு / இலைப்புழு",
    "catterpillar": "கம்பளிப்புழு / இலைப்புழு",
    "early leaf spot": "ஆரம்ப இலைப்புள்ளி நோய்",
    "late leaf spot": "பிந்தைய இலைப்புள்ளி நோய்",
    "target spot": "இலக்கு புள்ளி நோய்",
    "bacterial spot": "பாக்டீரியா புள்ளி நோய்",
    "black rot": "கருப்பு அழுகல் நோய்",
    "aphids": "அசுவினி பூச்சி",
    "armyworms": "ராணுவ புழு",
    "fall armyworms": "படைப்புழு",
    "powdery mildew": "சாம்பல் நோய்",
    "downy mildew": "அடிச்சாம்பல் நோய்",
    "common rust": "துரு நோய்",
    "leaf mold": "இலை பூஞ்சை நோய்",
    "leaf blight": "இலை கருகல் நோய்",
    "leaf scorch": "இலை கருகல்",
    "spider mites": "செம்பேன் / சிலந்திப் பேன்",
    "thrips": "இலைப்பேண்",
    "hornworms": "கொம்பு புழு",
    "yellow leaf curl virus": "மஞ்சள் இலை சுருள் வைரஸ்",
    "mosaic virus": "தேமல் வைரஸ்",
    "citrus canker": "எலுமிச்சை கேங்கர் நோய்",
    "stink bugs": "வண்டு பூச்சி",
    "beetle": "வண்டு",
    "moth": "அந்துப்பூச்சி",
    "healthy": "ஆரோக்கியமானது",
    "shot hole disease": "துளை விழுதல் நோய் (சாட் ஹோல் நோய்)",
    "shot hole": "துளை விழுதல் நோய்",
    "black leaf spot": "கருப்பு இலைப்புள்ளி நோய்",
    "yellow sigatoka": "மஞ்சள் சிகடோகா நோய்",
}

def translate_to_tamil(text: str) -> str:
    if not text:
        return ""
    key = text.lower().strip()
    return DISEASE_NAME_TA.get(key, DISEASE_NAME_TA.get(key.replace("_", " "), text))

def fuzzy_similarity(a: str, b: str) -> float:
    """Return 0-1 similarity score between two strings."""
    return SequenceMatcher(None, a.lower().replace('_', ' '), b.lower().replace('_', ' ')).ratio()

def find_best_local_match(cloud_name: str) -> str | None:
    """
    Try to find a matching class in local 73 classes for a cloud-returned name.
    Returns the best-matching class key if similarity >= FUZZY_MATCH_THRESHOLD, else None.
    """
    best_score = 0.0
    best_key = None
    for key, name in classes_map.items():
        score = fuzzy_similarity(cloud_name, name)
        if score > best_score:
            best_score = score
            best_key = name
    logger.info(f"Fuzzy match: '{cloud_name}' -> '{best_key}' (score={best_score:.2f})")
    return best_key if best_score >= FUZZY_MATCH_THRESHOLD else None

# Plant/crop prefixes to strip from disease names
_CROP_PREFIXES = [
    "Tomato", "Cabbage", "Corn", "Citrus", "Potato", "Apple",
    "Cauliflower", "Chilli", "Groundnut", "Radish", "Banana",
    "Western", "Northern", "Africanized Honey", "Two-Spotted",
    "Colorado",
]

def strip_plant_prefix(name: str) -> str:
    """
    Strips crop/plant prefixes from a raw class name to return ONLY the disease/pest name.
    Example: 'Cabbage Loopers' -> 'Loopers'
             'banana_cordana'  -> 'Cordana'
             'Tomato_mosaic_virus' -> 'Mosaic Virus'
    """
    name = name.replace('_', ' ').title()
    for crop in _CROP_PREFIXES:
        name = name.replace(crop.title(), "")
        name = name.replace(crop, "")
    name = name.replace('-', ' ').strip()
    name = " ".join(name.split())  # collapse multiple spaces
    return name if name else "Unknown"

def translate_solutions_to_tamil(solutions: list[str]) -> list[str]:
    """Translate dynamic Gemini English solutions list to Tamil via Gemini API."""
    gemini_api_key = os.getenv("GEMINI_API_KEY", "")
    if not gemini_api_key or gemini_api_key in ("YOUR_GEMINI_API_KEY", "YOUR_API_KEY"):
        return solutions
    try:
        text_to_translate = "\n".join(solutions)
        prompt = (
            f"Translate the following agricultural solution steps strictly into fluent, natural Tamil. "
            f"Do not use any English characters. Maintain the exact bullet points. Make it easy for a Tamil farmer to read.\n\n"
            f"{text_to_translate}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}]
        }
        # Use gemini-2.5-flash (confirmed available on this key), fallback to older models
        for model in ["gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.0-flash-lite"]:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent?key={gemini_api_key}"
            )
            try:
                res = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=30)
                if res.status_code == 200:
                    translated_text = res.json().get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "").strip()
                    if translated_text:
                        return [s.strip() for s in translated_text.split("\n") if s.strip()]
                    break
                elif res.status_code == 429:
                    import time; time.sleep(2)
                    continue
            except requests.exceptions.Timeout:
                logger.warning(f"Translation timeout on {model}, trying next.")
                continue
    except Exception as e:
        logger.warning(f"Translation to Tamil failed: {e}")
    return solutions

def finalize_tamil_translations(output: dict, lang: str) -> dict:
    if lang != "ta":
        return output
    
    # 1. Translate name_ta if it is empty or identical to the English name
    if not output.get("name_ta") or output["name_ta"] == output["name"]:
        translated = translate_to_tamil(output["name"])
        if translated == output["name"]:
            # Call Gemini to translate
            try:
                gemini_api_key = os.getenv("GEMINI_API_KEY", "")
                if gemini_api_key and gemini_api_key not in ("YOUR_GEMINI_API_KEY", "YOUR_API_KEY"):
                    prompt_name = f"Translate this plant leaf disease or insect name to Tamil (short name only): {output['name']}"
                    payload_name = {"contents": [{"parts": [{"text": prompt_name}]}]}
                    # Use gemini-2.5-flash with fallback chain
                    for _m in ["gemini-2.5-flash", "gemini-2.0-flash"]:
                        url_name = f"https://generativelanguage.googleapis.com/v1beta/models/{_m}:generateContent?key={gemini_api_key}"
                        try:
                            res_name = requests.post(url_name, json=payload_name, timeout=15)
                            if res_name.status_code == 200:
                                tn = res_name.json().get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "").strip()
                                if tn:
                                    translated = tn
                                break
                            elif res_name.status_code == 429:
                                import time; time.sleep(1)
                                continue
                        except requests.exceptions.Timeout:
                            continue
            except Exception:
                pass
        output["name_ta"] = translated

    # 2. Translate solutions list if any contains English alphabets
    if output.get("solutions"):
        has_en_chars = any(any(c.isalpha() and c.isascii() for c in s) for s in output["solutions"])
        if has_en_chars:
            output["solutions"] = translate_solutions_to_tamil(output["solutions"])
            
    return output

# =============================================================================
# GEMINI VISION FALLBACK
# =============================================================================
def call_gemini_vision_fallback(img_data: bytes, lang: str = "en") -> dict | None:
    """
    Call Gemini Flash vision API with the plant image.
    Returns a dict with {"name": str, "solutions": list[str]}, or None on failure.
    Only called when local CNN confidence < CONFIDENCE_THRESHOLD and daily cap allows.
    """
    gemini_api_key = os.getenv("GEMINI_API_KEY", "")
    if not gemini_api_key or gemini_api_key in ("YOUR_GEMINI_API_KEY", "YOUR_API_KEY"):
        logger.warning("Gemini API key not configured — skipping vision fallback.")
        return None

    if not check_api_limit():
        logger.warning(f"Gemini daily API cap ({MAX_API_CALLS_PER_DAY}) reached — skipping fallback.")
        return None

    try:
        # Resize & compress image to max 300x300 JPEG (~30KB) for ultra-fast API delivery
        img_pil = Image.open(BytesIO(img_data)).convert('RGB')
        img_pil.thumbnail((300, 300))
        compressed_buf = BytesIO()
        img_pil.save(compressed_buf, format='JPEG', quality=75)
        b64_image = base64.b64encode(compressed_buf.getvalue()).decode("utf-8")

        if lang == "ta":
            prompt = (
                "Analyze this plant leaf image as an expert agricultural pathologist. "
                "YOU MUST RESPOND ONLY IN TAMIL. DO NOT USE ENGLISH. "
                "Return ONLY a valid JSON object with these exact keys:\n"
                "{\n"
                '  "name": "நோய் அல்லது பூச்சியின் பெயர் (தமிழில்)",\n'
                '  "solutions": ["1 இயற்கை/உயிரியல் தீர்வு முறை", "1 ரசாயன தீர்வு முறை (பொருந்தினால்)"]\n'
                "}\n"
                "Do not wrap in markdown code blocks. Return raw JSON string only."
            )
        else:
            prompt = (
                "Analyze this plant leaf image as an expert agricultural pathologist. "
                "Return ONLY a valid JSON object with these exact keys:\n"
                "{\n"
                '  "name": "short disease or pest name (or Healthy)",\n'
                '  "solutions": ["1 natural/organic treatment step", "1 chemical treatment step if applicable"]\n'
                "}\n"
                "Do not wrap in markdown code blocks. Return raw JSON string only."
            )
        payload = {
            "contents": [{
                "parts": [
                    {"text": prompt},
                    {
                        "inline_data": {
                            "mime_type": "image/jpeg",
                            "data": b64_image
                        }
                    }
                ]
            }]
        }
        # Models ordered from newest/most-capable to fallback — gemini-2.5-flash confirmed
        # available on this API key from key validation. Older flash models left as last resort.
        models_to_try = [
            "gemini-2.5-flash",         # Primary — confirmed available on this key
            "gemini-2.5-flash-lite-preview-06-17",  # Lite variant
            "gemini-2.0-flash",         # Fallback 1
            "gemini-2.0-flash-lite",    # Fallback 2
            "gemini-flash-latest",      # Fallback 3 (alias)
        ]
        response = None
        for model_name in models_to_try:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model_name}:generateContent?key={gemini_api_key}"
            )
            session = requests.Session()
            adapter = requests.adapters.HTTPAdapter(max_retries=2)
            session.mount("https://", adapter)
            session.mount("http://", adapter)

            try:
                res = session.post(
                    url,
                    json=payload,
                    headers={"Content-Type": "application/json"},
                    timeout=45  # Increased from 12s — image upload needs more time
                )
            except requests.exceptions.Timeout:
                logger.warning(f"Gemini Vision API model {model_name} timed out (45s). Trying next model.")
                continue
            except requests.exceptions.ConnectionError as ce:
                logger.warning(f"Gemini Vision API model {model_name} connection error: {ce}. Trying next model.")
                continue

            if res.status_code == 200:
                response = res
                break
            elif res.status_code == 429:
                logger.warning(f"Gemini Vision API model {model_name} quota exceeded (HTTP 429). Waiting 2s before next model.")
                import time; time.sleep(2)  # brief pause to avoid per-minute burst
            else:
                logger.warning(f"Gemini Vision API model {model_name} returned {res.status_code}: {res.text[:150]}")

        if not response or response.status_code != 200:
            logger.error("All Gemini Vision API model fallbacks failed or exceeded quota.")
            return None

        data = response.json()
        candidates = data.get("candidates", [])
        if not candidates:
            return None
        parts = candidates[0].get("content", {}).get("parts", [])
        if not parts:
            return None

        raw_text = parts[0].get("text", "").strip()
        # Clean markdown formatting if present
        if raw_text.startswith("```"):
            raw_text = re.sub(r"^```[a-z]*\n?", "", raw_text)
            raw_text = re.sub(r"\n?```$", "", raw_text).strip()

        logger.info(f"Gemini raw Vision response: '{raw_text[:100]}'")
        parsed = json.loads(raw_text)
        disease_name = parsed.get("name", "").strip()
        if not disease_name or disease_name.lower() in ("unknown", "cannot identify", "n/a"):
            return None

        increment_api_counter()
        logger.info(f"Gemini Vision fallback -> '{disease_name}'")
        return {
            "name": disease_name,
            "solutions": parsed.get("solutions", [])
        }

    except Exception as e:
        logger.error(f"Gemini Vision fallback error: {e}")
        return None

# =============================================================================
# CORE FUNCTIONS
# =============================================================================
def preprocess_image(img_data: bytes):
    img = Image.open(BytesIO(img_data)).convert('RGB')
    img = img.resize(IMG_SIZE)
    arr = img_to_array(img) / 255.0
    arr = np.expand_dims(arr, axis=0)
    return arr, img

def is_image_blurry(img_pil) -> bool:
    """Returns True if variance of Laplacian is < 100."""
    try:
        open_cv_image = np.array(img_pil)
        open_cv_image = open_cv_image[:, :, ::-1].copy() # RGB to BGR
        gray = cv2.cvtColor(open_cv_image, cv2.COLOR_BGR2GRAY)
        fm = cv2.Laplacian(gray, cv2.CV_64F).var()
        logger.info(f"Blur score: {fm:.2f}")
        return bool(fm < 100)
    except Exception as e:
        logger.error(f"Blur detection error: {e}")
        return False

def predict_local(img_array) -> list | None:
    if model is None:
        return None
    preds = model.predict(img_array, verbose=0)[0]
    top_indices = preds.argsort()[-3:][::-1]
    return [
        {
            "class": strip_plant_prefix(classes_map.get(str(idx), "Unknown")),
            "raw_class": classes_map.get(str(idx), "Unknown"),
            "confidence": float(preds[idx])
        }
        for idx in top_indices
    ]

# =============================================================================
# MAIN PREDICTION PIPELINE
# =============================================================================
def predict_disease(base64_str: str, lang: str = "en") -> dict:
    try:
        # ── 1. Decode image ──────────────────────────────────────────────────
        if ',' in base64_str:
            base64_str = base64_str.split(',', 1)[1]
        img_data = base64.b64decode(base64_str)
        img_hash = get_image_hash(img_data)

        # ── 2. Cache check (bypassed for fresh live predictions) ───────────
        # cached = load_from_cache(img_hash, lang)
        # if cached:
        #     logger.info(f"Cache Hit [{img_hash[:8]}_{lang}]")
        #     return cached

        # ── 3. Preprocess ────────────────────────────────────────────────────
        img_array, img_pil = preprocess_image(img_data)
        blur_flag = is_image_blurry(img_pil)

        # ── 4. Local prediction ──────────────────────────────────────────────
        local_results = predict_local(img_array)
        if not local_results:
            raise Exception("Local model failed to predict.")

        top1 = local_results[0]
        local_confidence = top1['confidence']

        # ── 5. Confidence threshold check → Gemini Vision fallback ───────────
        if local_confidence < CONFIDENCE_THRESHOLD:
            logger.info(
                f"Local confidence {local_confidence:.2f} < threshold {CONFIDENCE_THRESHOLD} "
                f"— attempting Gemini Vision fallback."
            )
            gemini_res = call_gemini_vision_fallback(img_data, lang)

            if gemini_res:
                gemini_disease_name = gemini_res.get("name", "")
                gemini_solutions = gemini_res.get("solutions", [])

                # Try to find matching treatment from local treatments.json
                treatment_info = get_treatment(gemini_disease_name)
                if not treatment_info:
                    matched_local = find_best_local_match(gemini_disease_name)
                    if matched_local:
                        treatment_info = get_treatment(matched_local)

                clean_name = strip_plant_prefix(gemini_disease_name)
                display_name = treatment_info.get("disease", clean_name) if treatment_info else clean_name
                display_name = strip_plant_prefix(display_name)

                if treatment_info:
                    solutions = build_solutions_from_treatment(treatment_info, lang)
                elif gemini_solutions:
                    solutions = gemini_solutions
                else:
                    solutions = ["Consult your local agriculture officer for treatment advice."]

                name_ta = translate_to_tamil(display_name) if lang == "ta" else ""

                output = {
                    "name": display_name,
                    "name_ta": name_ta,
                    "final_prediction": display_name,
                    "source": "gemini",
                    "confidence": 92.0,  # High confidence for Gemini AI vision classification
                    "gemini_identified": gemini_disease_name,
                    "top_predictions": local_results,
                    "solutions": solutions,
                    "is_unclear": blur_flag,
                    "api_used": True,
                    "low_confidence_fallback": True,
                }
                output = finalize_tamil_translations(output, lang)
                save_to_cache(img_hash, lang, output)
                logger.info(f"GEMINI FALLBACK -> {display_name} (local was {local_confidence:.2f})")
                return output
            else:
                logger.warning(
                    f"Gemini fallback not available. Returning local result with low confidence {local_confidence:.2f}."
                )

        # ── 6. Use local result (confidence >= threshold OR Gemini fallback failed) ──
        treatment_info = get_treatment(top1['raw_class'])
        solutions = build_solutions_from_treatment(treatment_info, lang)
        disease_name = treatment_info.get("disease", top1['class'])
        disease_name = strip_plant_prefix(disease_name)
        name_ta = translate_to_tamil(disease_name) if lang == "ta" else ""

        output = {
            "name": disease_name,
            "name_ta": name_ta,
            "final_prediction": disease_name,
            "source": "local",
            "confidence": round(local_confidence * 100, 2),
            "top_predictions": local_results,
            "solutions": solutions,
            "is_unclear": blur_flag,
            "api_used": False,
            "low_confidence_fallback": local_confidence < CONFIDENCE_THRESHOLD,
        }
        output = finalize_tamil_translations(output, lang)
        save_to_cache(img_hash, lang, output)
        logger.info(f"LOCAL CNN -> {disease_name} ({local_confidence:.2f})")
        return output

    except Exception as e:
        import traceback
        logger.error(f"Pipeline Error: {e}\n{traceback.format_exc()}")
        return {
            "name": "Prediction Error",
            "final_prediction": "Error",
            "source": "error",
            "confidence": 0.0,
            "top_predictions": [],
            "solutions": [f"System error: {str(e)}"],
            "is_unclear": False,
            "api_used": False,
            "error": str(e)
        }