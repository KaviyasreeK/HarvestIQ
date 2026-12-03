import re
from typing import Optional


_ALIASES = {
    "rice": "rice",
    "rice samba": "rice",
    "rice kuruvai": "rice",
    "rice thaladi": "rice",
    "paddy": "rice",
    "paddy dhan": "rice",
    "paddy dhan common": "rice",
    "paddy dhan common faq": "rice",
    "paddy dhan common common": "rice",
    "groundnut": "groundnut",
    "ground nut": "groundnut",
    "peanut": "groundnut",
    "peanuts": "groundnut",
    "groundnut kharif": "groundnut",
    "groundnut rabi": "groundnut",
    "groundnut (kharif)": "groundnut",
    "groundnut (rabi)": "groundnut",
    "bhendi": "bhendi",
    "okra": "bhendi",
    "bhendi okra": "bhendi",
    "potato": "potato",
    "cabbage": "cabbage",
    "carrot": "carrot",
    "beans": "beans",
    "field beans": "beans",
    "french beans": "beans",
    "peas": "peas",
    "pea": "peas",
    "garden pea": "peas",
    "garden peas": "peas",
    "chilli": "chilli",
    "chillies": "chilli",
    "chilli chillies": "chilli",
    "coconut": "coconut",
    "sugarcane": "sugarcane",
    "banana": "banana",
    "black gram": "black_gram",
    "blackgram": "black_gram",
    "urd": "black_gram",
    "urad": "black_gram",
    "urd bean": "black_gram",
    "urd beans": "black_gram",
    "green gram": "green_gram",
    "red gram": "red_gram",
    "redgram": "red_gram",
    "pigeon pea": "red_gram",
    "pigeon peas": "red_gram",
    "arhar": "red_gram",
    "tur": "red_gram",
    "finger millet": "finger_millet",
    "ragi": "finger_millet",
    "finger millet ragi": "finger_millet",
    "finger millet (ragi)": "finger_millet",
    "pearl millet": "pearl_millet",
    "bajra": "pearl_millet",
    "cumbu": "pearl_millet",
    "pearl millet cumbu": "pearl_millet",
    "pearl millet (cumbu)": "pearl_millet",
    "sorghum": "sorghum",
    "jowar": "sorghum",
    "sorghum jowar": "sorghum",
    "sorghum (jowar)": "sorghum",
    "millets sorghum": "sorghum",
    "millets (sorghum)": "sorghum",
    "sesame": "sesame",
    "gingelly": "sesame",
    "sesame gingelly": "sesame",
    "sesame (gingelly)": "sesame",
    "brinjal": "brinjal",
    "eggplant": "brinjal",
    "brinjal (eggplant)": "brinjal",
    "brinjal eggplant": "brinjal",
    "moringa": "moringa",
    "drumstick": "moringa",
    "moringa (drumstick)": "moringa",
    "moringa drumstick": "moringa",
    "jasmine": "jasmine",
    "jasmine madurai": "jasmine",
    "jasmine (madurai)": "jasmine",
    "jasmine madurai thovalai": "jasmine",
    "jasmine (madurai/thovalai)": "jasmine",
    "maize": "maize",
    "corn": "maize",
    "cotton": "cotton",
    "kapas": "cotton",
    "tomato": "tomato",
    "onion": "onion",
    "turmeric": "turmeric",
    "tapioca": "tapioca",
    "cassava": "tapioca",
    "tapioca cassava": "tapioca",
    "tapioca (cassava)": "tapioca",
    "cashew": "cashew",
    "red gram pigeon pea": "red_gram",
    "red gram (pigeon pea)": "red_gram",
}

_DISPLAY_NAMES = {
    "rice": "Rice",
    "groundnut": "Groundnut",
    "bhendi": "Bhendi",
    "potato": "Potato",
    "cabbage": "Cabbage",
    "carrot": "Carrot",
    "beans": "Beans",
    "peas": "Peas",
    "chilli": "Chilli",
    "coconut": "Coconut",
    "sugarcane": "Sugarcane",
    "banana": "Banana",
    "black_gram": "Black Gram",
    "green_gram": "Green Gram",
    "red_gram": "Red Gram",
    "finger_millet": "Finger Millet",
    "pearl_millet": "Pearl Millet",
    "sorghum": "Sorghum",
    "sesame": "Sesame",
    "brinjal": "Brinjal",
    "moringa": "Moringa",
    "jasmine": "Jasmine",
    "maize": "Maize",
    "cotton": "Cotton",
    "tomato": "Tomato",
    "onion": "Onion",
    "turmeric": "Turmeric",
    "tapioca": "Tapioca",
    "cashew": "Cashew",
}

_AGMARKNET_NAMES = {
    "rice": "Paddy(Dhan)(Common)",
    "groundnut": "Groundnut",
    "bhendi": "Bhindi(Ladies Finger)",
    "potato": "Potato",
    "cabbage": "Cabbage",
    "carrot": "Carrot",
    "beans": "Beans",
    "peas": "Peas",
    "chilli": "Chilly Capsicum",
    "coconut": "Coconut",
    "sugarcane": "Sugarcane",
    "banana": "Banana",
    "black_gram": "Black Gram (Urd Beans)(Whole)",
    "green_gram": "Green Gram (Moong)(Whole)",
    "red_gram": "Arhar (Tur/Red Gram)(Whole)",
    "finger_millet": "Ragi (Finger Millet)",
    "pearl_millet": "Bajra(Pearl Millet/Cumbu)",
    "sorghum": "Jowar(Sorghum)",
    "sesame": "Sesamum(Sesame,Gingelly,Til)",
    "brinjal": "Brinjal",
    "moringa": "Drumstick",
    "jasmine": "Jasmine",
    "maize": "Maize",
    "cotton": "Cotton",
    "tomato": "Tomato",
    "onion": "Onion",
    "turmeric": "Turmeric",
    "tapioca": "Tapioca",
    "cashew": "Cashewnuts",
}


def _normalize_text(value: Optional[str]) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    text = text.replace("&", " and ")
    text = re.sub(r"[()\/,-]+", " ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def normalize_crop_key(value: Optional[str]) -> str:
    key = _normalize_text(value)
    if not key:
        return ""
    if key in _ALIASES:
        return _ALIASES[key]
    if key.startswith("rice ") or key.startswith("paddy "):
        return "rice"
    return key.replace(" ", "_")


def canonical_crop_name(value: Optional[str]) -> str:
    crop_key = normalize_crop_key(value)
    if not crop_key:
        return ""
    return _DISPLAY_NAMES.get(crop_key, " ".join(part.capitalize() for part in crop_key.split("_")))


def agmarknet_commodity_name(value: Optional[str]) -> str:
    crop_key = normalize_crop_key(value)
    return _AGMARKNET_NAMES.get(crop_key, canonical_crop_name(value))
