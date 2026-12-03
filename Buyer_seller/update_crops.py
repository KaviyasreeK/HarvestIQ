import json

new_crops = {
    'Paddy (Common)': (23.00, ['Paddy(Common)', 'Paddy'], '🌾', 'நெல்'),
    'Paddy (Basmati)': (45.00, ['Paddy(Basmati)', 'Basmati Paddy'], '🌾', 'பாஸ்மதி நெல்'),
    'Wheat': (22.75, ['Wheat'], '🌿', 'கோதுமை'),
    'Maize': (20.90, ['Maize'], '🌽', 'மக்காச்சோளம்'),
    'Jowar (Sorghum)': (31.80, ['Jowar(Sorghum)', 'Jowar'], '🌿', 'சோளம்'),
    'Bajra (Pearl Millet)': (25.00, ['Bajra(Pearl Millet)', 'Bajra'], '🌿', 'கம்பு'),
    'Ragi (Finger Millet)': (38.46, ['Ragi(Finger Millet)', 'Ragi'], '🌿', 'கேழ்வரகு'),
    'Onion': (25.00, ['Onion'], '🧅', 'வெங்காயம்'),
    'Potato': (18.00, ['Potato'], '🥔', 'உருளைக்கிழங்கு'),
    'Tomato': (30.00, ['Tomato'], '🍅', 'தக்காளி'),
    'Green Chilli': (40.00, ['Green Chilli'], '🌶️', 'பச்சை மிளகாய்'),
    'Red Chilli': (180.00, ['Red Chilli', 'Chilly Capsicum', 'Dry Chillies'], '🌶️', 'காய்ந்த மிளகாய்'),
    'Brinjal': (25.00, ['Brinjal'], '🍆', 'கத்திரிக்காய்'),
    'Cabbage': (15.00, ['Cabbage'], '🥬', 'முட்டைகோஸ்'),
    'Cauliflower': (20.00, ['Cauliflower'], '🥦', 'காலிபிளவர்'),
    'Sugarcane': (3.15, ['Sugarcane'], '🎋', 'கரும்பு'),
    'Cotton': (66.20, ['Cotton', 'Cotton(Lint)'], '🏵️', 'பருத்தி'),
    'Groundnut': (63.77, ['Groundnut'], '🥜', 'நிலக்கடலை'),
    'Soyabean': (46.00, ['Soyabean'], '🫘', 'சோயாபீன்'),
    'Banana': (20.00, ['Banana', 'Banana - Green'], '🍌', 'வாழைப்பழம்'),
    'Mango': (50.00, ['Mango', 'Mango(Raw-Ripe)'], '🥭', 'மாம்பழம்'),
    'Coconut': (35.00, ['Coconut', 'Coconut Oil'], '🥥', 'தேங்காய்'),
    'Turmeric': (85.00, ['Turmeric', 'Turmeric(Bulb)'], '🟡', 'மஞ்சள்'),
    'Black Gram (Urad)': (69.50, ['Black Gram(Urd Whole)', 'Urad'], '🫘', 'உளுந்து'),
    'Green Gram (Moong)': (85.58, ['Green Gram(Moong)(Whole)', 'Moong'], '🫛', 'பாசிப்பயிறு'),
    'Red Gram (Arhar/Tur)': (70.00, ['Red gram/Arhar/Tur(whole)', 'Arhar'], '🫘', 'துவரம்பருப்பு'),
    'Mustard': (56.50, ['Mustard', 'Mustard Oil'], '🌻', 'கடுகு'),
    'Lemon': (50.00, ['Lemon'], '🍋', 'எலுமிச்சை'),
    'Capsicum': (45.00, ['Capsicum'], '🫑', 'குடைமிளகாய்'),
    'Garlic': (120.00, ['Garlic'], '🧄', 'பூண்டு'),
    'Ginger (Fresh)': (60.00, ['Ginger(Fresh)', 'Ginger'], '🫚', 'இஞ்சி'),
    'Carrot': (30.00, ['Carrot'], '🥕', 'கேரட்'),
    'Bitter Gourd': (35.00, ['Bitter gourd', 'Bitter Gourd'], '🥒', 'பாகற்காய்'),
    'Drumstick': (40.00, ['Drumstick'], '🥢', 'முருங்கைக்காய்'),
    'Apple': (100.00, ['Apple'], '🍎', 'ஆப்பிள்'),
    'Guava': (40.00, ['Guava'], '🍐', 'கொய்யா'),
    'Papaya': (25.00, ['Papaya'], '🍈', 'பப்பாளி'),
    'Pomegranate': (80.00, ['Pomegranate'], '🍑', 'மாதுளை'),
    'Grapes': (60.00, ['Grapes'], '🍇', 'திராட்சை'),
    'Pineapple': (40.00, ['Pineapple'], '🍍', 'அன்னாசி'),
    'Orange': (50.00, ['Orange'], '🍊', 'ஆரஞ்சு'),
    'Sweet Potato': (25.00, ['Sweet Potato'], '🍠', 'சர்க்கரைவள்ளிக்கிழங்கு'),
    'Pumpkin': (15.00, ['Pumpkin'], '🎃', 'பூசணிக்காய்'),
    'Bottle Gourd': (20.00, ['Bottle Gourd'], '🥒', 'சுரைக்காய்'),
    'Ridge Gourd': (30.00, ['Ridge Gourd(Tori)'], '🥒', 'பீர்கங்காய்'),
    'Snake Gourd': (25.00, ['Snake Gourd'], '🥒', 'புடலங்காய்'),
    'Ash Gourd': (20.00, ['Ash Gourd'], '🍈', 'சாம்பல் பூசணி'),
    'Cucumber': (20.00, ['Cucumber'], '🥒', 'வெள்ளரிக்காய்'),
    'Coriander Leaves': (40.00, ['Coriander(Leaves)'], '🌿', 'கொத்தமல்லி இலை'),
    'Mint Leaves': (30.00, ['Mint(Pudina)'], '🌿', 'புதினா'),
    'Curry Leaves': (40.00, ['Curry Leaves'], '🌿', 'கறிவேப்பிலை'),
    'Spinach': (20.00, ['Spinach'], '🥬', 'பசலைக்கீரை'),
    'Amaranthus': (15.00, ['Amaranthus'], '🥬', 'முளைக்கீரை'),
    'Sesame (Gingelly)': (80.00, ['Sesame', 'Gingelly Oil'], '🧆', 'எள்'),
    'Castor Seed': (60.00, ['Castor Seed'], '🧆', 'ஆமணக்கு'),
    'Coriander Seed': (90.00, ['Coriander(Seed)'], '🧆', 'கொத்தமல்லி விதை'),
    'Cumin Seed': (250.00, ['Cumin Seed(Jeera)'], '🧆', 'சீரகம்'),
    'Fenugreek': (80.00, ['Methi(Seeds)'], '🧆', 'வெந்தயம்'),
    'Arecanut': (350.00, ['Arecanut(Betelnut-Whole)'], '🌰', 'பாக்கு'),
    'Cashewnut': (700.00, ['Cashewnut'], '🥜', 'முந்திரி'),
    'Cardamom': (1500.00, ['Cardamom'], '🫘', 'ஏலக்காய்'),
    'Clove': (800.00, ['Cloves'], '🫘', 'கிராம்பு'),
    'Black Pepper': (500.00, ['Black Pepper'], '🧆', 'மிளகு'),
    'Tea': (200.00, ['Tea'], '🍵', 'தேயிலை'),
    'Coffee': (250.00, ['Coffee'], '☕', 'காபி'),
    'Rubber': (150.00, ['Rubber'], '🌳', 'ரப்பர்'),
    'Tapioca': (20.00, ['Tapioca'], '🥔', 'மரவள்ளிக்கிழங்கு'),
    'Jackfruit': (30.00, ['Jack Fruit'], '🍈', 'பலாப்பழம்'),
    'Watermelon': (15.00, ['Water Melon'], '🍉', 'தர்பூசணி'),
}

# api_clients.py
with open("c:/college/niral/backend/api_clients.py", "r", encoding="utf-8") as f:
    api_content = f.read()

import re

comm_map_str = "COMMODITY_MAP = {\n"
for k, v in new_crops.items():
    comm_map_str += f'    "{k}": {json.dumps(v[1])},\n'
comm_map_str += "}"
api_content = re.sub(r'COMMODITY_MAP = \{[\s\S]*?\}', comm_map_str, api_content)

bench_map_str = "COMMODITY_BENCHMARK_PRICE_KG = {\n"
for k, v in new_crops.items():
    bench_map_str += f'    "{k}": {v[0]:.2f},\n'
bench_map_str += "}"
api_content = re.sub(r'COMMODITY_BENCHMARK_PRICE_KG = \{[\s\S]*?\}', bench_map_str, api_content)

with open("c:/college/niral/backend/api_clients.py", "w", encoding="utf-8") as f:
    f.write(api_content)

# app.js
with open("c:/college/niral/frontend/app.js", "r", encoding="utf-8") as f:
    app_content = f.read()

emoji_map_str = "const PRODUCT_EMOJI = {\n"
for k, v in new_crops.items():
    emoji_map_str += f'  "{k}": "{v[2]}", '
emoji_map_str += "\n};"
app_content = re.sub(r'const PRODUCT_EMOJI = \{[\s\S]*?\};', emoji_map_str, app_content)

tamil_map_str = "const PRODUCT_TAMIL = {\n"
for k, v in new_crops.items():
    tamil_map_str += f'  "{k}": "{v[3]}", '
tamil_map_str += "\n};"
app_content = re.sub(r'const PRODUCT_TAMIL = \{[\s\S]*?\};', tamil_map_str, app_content)

with open("c:/college/niral/frontend/app.js", "w", encoding="utf-8") as f:
    f.write(app_content)

print("Updated crops successfully")
