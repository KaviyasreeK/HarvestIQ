import json
import os

treatments = {
    "Leaf_blight_(Isariopsis_Leaf_Spot)": {
        "disease": "Leaf Blight",
        "home_remedy": "Mix Trichoderma viride at 1 kg per acre with farmyard manure. Apply neem oil (10,000 ppm) at 1 liter per acre using a power sprayer.",
        "medicine": "Spray Mancozeb 75% WP at 400g per acre or Chlorothalonil 75% WP at 400g per acre mixed in 200 liters of water.",
        "home_remedy_ta": "1 கிலோ ட்ரைகோடெர்மா விரிடியை தொழுஉரத்துடன் கலந்து ஏக்கருக்கு இடவும். 1 லிட்டர் வேப்பெண்ணெயை (10000 ppm) பவர் ஸ்ப்ரேயர் மூலம் தெளிக்கவும்.",
        "medicine_ta": "மான்கோசெப் 75% WP 400 கிராம் அல்லது குளோரோதலோனில் 400 கிராமை 200 லிட்டர் நீரில் கலந்து ஏக்கருக்கு தெளிக்கவும்."
    },
    "Tomato Hornworms": {
        "disease": "Tomato Hornworms",
        "home_remedy": "Use light traps at 1 per acre. Release Trichogramma chilonis egg parasitoids at 20,000 per acre.",
        "medicine": "Spray Bacillus thuringiensis (Bt) at 400g per acre or Spinosad 45% SC at 60 ml per acre.",
        "home_remedy_ta": "ஏக்கருக்கு 1 விளக்குப்பொறி வைக்கவும். ட்ரைகோகிரம்மா முட்டை ஒட்டுண்ணிகளை ஏக்கருக்கு 20,000 என்ற அளவில் விடவும்.",
        "medicine_ta": "பாசில்லஸ் துரிஞ்சியென்சிஸ் (Bt) 400 கிராம் அல்லது ஸ்பினோசாட் 45% SC 60 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Late_blight": {
        "disease": "Late Blight",
        "home_remedy": "Improve field drainage. Spray Pseudomonas fluorescens at 1 kg per acre mixed in 200 liters of water.",
        "medicine": "Spray Metalaxyl 8% + Mancozeb 64% WP at 500g per acre or Cymoxanil + Mancozeb at 600g per acre.",
        "home_remedy_ta": "வயலில் நீர் தேங்காமல் பார்த்துக் கொள்ளவும். 1 கிலோ சூடோமோனாஸ் துகள் மருந்தை 200 லிட்டர் நீரில் கலந்து தெளிக்கவும்.",
        "medicine_ta": "மெட்டாலாக்சில் + மான்கோசெப் 500 கிராம் அல்லது சைமோக்சானில் + மான்கோசெப் 600 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "catterpillar": {
        "disease": "Caterpillar",
        "home_remedy": "Install pheromone traps at 5 per acre. Spray Neem Seed Kernel Extract (NSKE) 5% at 20 liters per acre.",
        "medicine": "Spray Chlorantraniliprole 18.5% SC at 60 ml per acre or Emamectin Benzoate 5% SG at 80g per acre.",
        "home_remedy_ta": "ஏக்கருக்கு 5 இனக்கவர்ச்சிப் பொறிகளை வைக்கவும். 5% வேப்பங்கொட்டை சாற்றை ஏக்கருக்கு 20 லிட்டர் தெளிக்கவும்.",
        "medicine_ta": "குளோரான்ட்ரினிலிப்ரோல் 60 மில்லி அல்லது எமாமெக்டின் பென்சோயேட் 80 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "banana_cordana": {
        "disease": "Banana Cordana",
        "home_remedy": "Remove and destroy severely affected leaves. Ensure proper spacing for aeration. Spray Pseudomonas at 1 kg/acre.",
        "medicine": "Spray Propiconazole 25% EC at 200 ml per acre or Mancozeb 75% WP at 400g per acre.",
        "home_remedy_ta": "பாதிக்கப்பட்ட இலைகளை வெட்டி அழிக்கவும். நல்ல காற்றோட்டம் இருக்க மரங்களுக்கு இடையே இடைவெளி விடவும்.",
        "medicine_ta": "புரோபிகோனசோல் 25% EC 200 மில்லி அல்லது மான்கோசெப் 75% WP 400 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "chilli_leafspot": {
        "disease": "Chilli Leaf Spot",
        "home_remedy": "Spray Neem oil (10,000 ppm) at 1 liter per acre. Avoid excess nitrogen application.",
        "medicine": "Spray Copper Oxychloride 50% WP at 500g per acre or Carbendazim 12% + Mancozeb 63% WP at 400g per acre.",
        "home_remedy_ta": "1 லிட்டர் வேப்பெண்ணெயை (10000 ppm) ஏக்கருக்கு தெளிக்கவும். அதிக தழைச்சத்து (நைட்ரஜன்) இடுவதை தவிர்க்கவும்.",
        "medicine_ta": "காப்பர் ஆக்ஸிகுளோரைடு 500 கிராம் அல்லது கார்பென்டாசிம் + மான்கோசெப் 400 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Africanized Honey Bees (Killer Bees)": {
        "disease": "Honey Bees (Beneficial)",
        "home_remedy": "Do not disturb. They are highly beneficial for field pollination and increase crop yield significantly.",
        "medicine": "No chemical spraying recommended during active foraging hours to protect bee populations.",
        "home_remedy_ta": "இவற்றை தொந்தரவு செய்ய வேண்டாம். இவை மகரந்த சேர்க்கைக்கு மிகவும் பயனுள்ளவை.",
        "medicine_ta": "தேனீக்களைப் பாதுகாக்க, பகல் நேரங்களில் ரசாயன மருந்துகள் தெளிப்பதைத் தவிர்க்கவும்."
    },
    "Corn Borers": {
        "disease": "Corn Borers",
        "home_remedy": "Release Trichogramma chilonis at 40,000/acre. Use pheromone traps (5/acre) to monitor adult moths.",
        "medicine": "Spray Chlorantraniliprole 18.5% SC at 60 ml per acre or Spinosad 45% SC at 60 ml per acre.",
        "home_remedy_ta": "ஏக்கருக்கு 40,000 ட்ரைகோகிரம்மா முட்டை ஒட்டுண்ணிகளை விடவும். 5 இனக்கவர்ச்சிப் பொறிகளை வைக்கவும்.",
        "medicine_ta": "குளோரான்ட்ரினிலிப்ரோல் 60 மில்லி அல்லது ஸ்பினோசாட் 45% SC 60 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Bacterial_spot": {
        "disease": "Bacterial Spot",
        "home_remedy": "Avoid overhead sprinkler irrigation. Apply Pseudomonas fluorescens at 1 kg per acre via drip.",
        "medicine": "Spray Copper Hydroxide 77% WP at 400g per acre mixed with Streptomycin sulphate at 40g per acre.",
        "home_remedy_ta": "தெளிப்பு நீர் பாசனத்தை தவிர்க்கவும். சொட்டு நீர் பாசனம் மூலம் சூடோமோனாஸ் 1 கிலோவை ஏக்கருக்கு செலுத்தவும்.",
        "medicine_ta": "காப்பர் ஹைட்ராக்சைடு 400 கிராம் மற்றும் ஸ்ட்ரெப்டோமைசின் 40 கிராமை கலந்து ஏக்கருக்கு தெளிக்கவும்."
    },
    "Leaf_scorch": {
        "disease": "Leaf Scorch",
        "home_remedy": "Maintain optimal soil moisture using drip irrigation. Apply organic mulch to reduce heat stress.",
        "medicine": "Apply micronutrient mixture (Zn, Fe, B) via foliar spray at 1 kg per acre to correct deficiencies.",
        "home_remedy_ta": "சொட்டு நீர் பாசனம் மூலம் ஈரப்பதத்தை பராமரிக்கவும். வெப்பத்தை குறைக்க காய்ந்த இலை சருகுகளை மூடாக்காக இடவும்.",
        "medicine_ta": "நுண்ணூட்டச் சத்துக் கலவையை (ஜிங்க், இரும்பு, போரான்) ஏக்கருக்கு 1 கிலோ வீதம் இலைவழியாக தெளிக்கவும்."
    },
    "cauliflower_bacterial _spot _rot": {
        "disease": "Cauliflower Bacterial Rot",
        "home_remedy": "Ensure proper field drainage. Rotate crops with non-brassica species. Apply bio-control agents.",
        "medicine": "Spray Copper Oxychloride 50% WP at 500g per acre + Plantomycin at 40g per acre.",
        "home_remedy_ta": "வயலில் நீர் தேங்காமல் பார்த்துக் கொள்ளவும். பயிர் சுழற்சி முறையை பின்பற்றவும்.",
        "medicine_ta": "காப்பர் ஆக்ஸிகுளோரைடு 500 கிராம் + பிளான்டோமைசின் 40 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "radish_mosaic": {
        "disease": "Radish Mosaic Virus",
        "home_remedy": "Remove and burn infected plants immediately. Control aphid vectors using Neem oil (10,000 ppm).",
        "medicine": "Spray Imidacloprid 17.8% SL at 60 ml per acre or Thiamethoxam 25% WG at 40g per acre to control vectors.",
        "home_remedy_ta": "பாதிக்கப்பட்ட செடிகளை பிடுங்கி எரிக்கவும். வைரஸை பரப்பும் அசுவினிகளை கட்டுப்படுத்த வேப்பெண்ணெய் தெளிக்கவும்.",
        "medicine_ta": "இமிடாகுளோப்ரிட் 60 மில்லி அல்லது தயாமெத்தாக்சம் 40 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "bees": {
        "disease": "Bees (Beneficial)",
        "home_remedy": "Highly beneficial for pollination. Avoid pesticide application during flowering stages.",
        "medicine": "Do not use broad-spectrum insecticides. Use safe bio-pesticides if necessary.",
        "home_remedy_ta": "மகரந்த சேர்க்கைக்கு உதவும் நண்பன். பூக்கும் தருணங்களில் மருந்து தெளிப்பதை தவிர்க்கவும்.",
        "medicine_ta": "கடுமையான ரசாயன பூச்சிக்கொல்லிகளைப் பயன்படுத்த வேண்டாம். இயற்கை மருந்துகளை மட்டும் பயன்படுத்தவும்."
    },
    "radish_black_leaf_spot": {
        "disease": "Radish Black Leaf Spot",
        "home_remedy": "Improve aeration. Spray Pseudomonas fluorescens at 1 kg per acre.",
        "medicine": "Spray Mancozeb 75% WP at 400g per acre or Chlorothalonil 75% WP at 400g per acre.",
        "home_remedy_ta": "காற்றோட்டத்தை மேம்படுத்தவும். சூடோமோனாஸ் 1 கிலோவை ஏக்கருக்கு தெளிக்கவும்.",
        "medicine_ta": "மான்கோசெப் 75% WP 400 கிராம் அல்லது குளோரோதலோனில் 400 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "cauliflower_Blackrot": {
        "disease": "Cauliflower Black Rot",
        "home_remedy": "Use hot water treated seeds. Remove infected debris from the field.",
        "medicine": "Spray Copper Hydroxide at 400g/acre mixed with Streptomycin at 40g/acre.",
        "home_remedy_ta": "சுடுநீரில் நேர்த்தி செய்யப்பட்ட விதைகளை பயன்படுத்தவும். வயலில் உள்ள பழைய செடி குப்பைகளை அகற்றவும்.",
        "medicine_ta": "காப்பர் ஹைட்ராக்சைடு 400 கிராம் மற்றும் ஸ்ட்ரெப்டோமைசின் 40 கிராமை கலந்து ஏக்கருக்கு தெளிக்கவும்."
    },
    "groundnut_early_leaf_spot": {
        "disease": "Groundnut Early Leaf Spot",
        "home_remedy": "Apply Trichoderma viride at 1 kg per acre to soil. Spray Neem seed kernel extract (NSKE) 5%.",
        "medicine": "Spray Chlorothalonil 75% WP at 400g per acre or Tebuconazole 25.9% EC at 200 ml per acre.",
        "home_remedy_ta": "1 கிலோ ட்ரைகோடெர்மாவை மண்ணில் இடவும். 5% வேப்பங்கொட்டை சாற்றை தெளிக்கவும்.",
        "medicine_ta": "குளோரோதலோனில் 400 கிராம் அல்லது டெபுகோனசோல் 200 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Early_blight": {
        "disease": "Early Blight",
        "home_remedy": "Avoid overhead watering. Apply Pseudomonas fluorescens at 1 kg/acre as a foliar spray.",
        "medicine": "Spray Mancozeb 75% WP at 400g per acre or Azoxystrobin 23% SC at 200 ml per acre.",
        "home_remedy_ta": "செடியின் மேல் நீர் தெளிப்பதைத் தவிர்க்கவும். சூடோமோனாஸ் 1 கிலோவை இலைவழியாக தெளிக்கவும்.",
        "medicine_ta": "மான்கோசெப் 400 கிராம் அல்லது அசோக்ஸிஸ்ட்ரோபின் 200 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Spider_mites Two-spotted_spider_mite": {
        "disease": "Spider Mites",
        "home_remedy": "Keep field well irrigated to reduce dust. Spray Neem oil (10,000 ppm) at 1 liter per acre.",
        "medicine": "Spray Abamectin 1.9% EC at 150 ml per acre or Spiromesifen 22.9% SC at 200 ml per acre.",
        "home_remedy_ta": "வயலில் புழுதி பறக்காமல் ஈரப்பதத்துடன் வைத்திருக்கவும். 1 லிட்டர் வேப்பெண்ணெயை ஏக்கருக்கு தெளிக்கவும்.",
        "medicine_ta": "அபாமெக்டின் 150 மில்லி அல்லது ஸ்பிரோமெசிஃபென் 200 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Tomato_mosaic_virus": {
        "disease": "Tomato Mosaic Virus",
        "home_remedy": "Remove and burn infected plants. Disinfect agricultural tools using 1% Sodium Hypochlorite.",
        "medicine": "No cure for virus. Spray Imidacloprid 17.8% SL at 60 ml per acre to kill insect vectors.",
        "home_remedy_ta": "பாதிக்கப்பட்ட செடிகளை எரிக்கவும். விவசாய கருவிகளை கிருமிநாசினி கொண்டு சுத்தம் செய்யவும்.",
        "medicine_ta": "வைரஸுக்கு மருந்து இல்லை. அதை பரப்பும் பூச்சிகளை அழிக்க இமிடாகுளோப்ரிட் 60 மில்லியை தெளிக்கவும்."
    },
    "Tomato_Yellow_Leaf_Curl_Virus": {
        "disease": "Tomato Yellow Leaf Curl",
        "home_remedy": "Eradicate infected plants immediately. Install yellow sticky traps (15 per acre) to catch whiteflies.",
        "medicine": "Spray Diafenthiuron 50% WP at 250g per acre to control the whitefly vectors.",
        "home_remedy_ta": "பாதிக்கப்பட்ட செடிகளை அழிக்கவும். வெள்ளை ஈக்களை பிடிக்க ஏக்கருக்கு 15 மஞ்சள் ஒட்டுப்பொறிகளை வைக்கவும்.",
        "medicine_ta": "வெள்ளை ஈக்களை கட்டுப்படுத்த டையபென்தியூரான் 250 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Powdery_mildew": {
        "disease": "Powdery Mildew",
        "home_remedy": "Spray Sulphur 80% WDG at 1 kg per acre. Ensure adequate plant spacing for airflow.",
        "medicine": "Spray Hexaconazole 5% EC at 200 ml per acre or Penconazole 10% EC at 200 ml per acre.",
        "home_remedy_ta": "ஏக்கருக்கு 1 கிலோ கந்தகத் தூளை (சல்பர்) தூவவும். செடிகளுக்கு இடையே நல்ல காற்றோட்டம் இருப்பதை உறுதி செய்யவும்.",
        "medicine_ta": "ஹெக்ஸாகோனசோல் 200 மில்லி அல்லது பென்கோனசோல் 200 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Fruit Flies": {
        "disease": "Fruit Flies",
        "home_remedy": "Install Cue-lure pheromone traps at 10 traps per acre. Collect and deeply bury fallen infested fruits.",
        "medicine": "Spray Spinosad 45% SC at 60 ml per acre or use poison baits (Malathion + Jaggery).",
        "home_remedy_ta": "ஏக்கருக்கு 10 இனக்கவர்ச்சிப் பொறிகளை வைக்கவும். கீழே விழுந்த பழங்களை சேகரித்து ஆழமாக புதைக்கவும்.",
        "medicine_ta": "ஸ்பினோசாட் 45% SC 60 மில்லியை தெளிக்கவும் அல்லது விஷ உணவுப் பொறிகளை (மாலத்தியான் + வெல்லம்) பயன்படுத்தவும்."
    },
    "Spider Mites": {
        "disease": "Spider Mites",
        "home_remedy": "Reduce dust by proper irrigation. Spray Neem oil (10,000 ppm) at 1 liter per acre.",
        "medicine": "Spray Propargite 57% EC at 400 ml per acre or Abamectin 1.9% EC at 150 ml per acre.",
        "home_remedy_ta": "மண்ணில் ஈரப்பதம் காத்து புழுதியை குறைக்கவும். வேப்பெண்ணெய் 1 லிட்டரை ஏக்கருக்கு தெளிக்கவும்.",
        "medicine_ta": "புரொபார்கைட் 400 மில்லி அல்லது அபாமெக்டின் 150 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "groundnut_early_rust": {
        "disease": "Groundnut Rust",
        "home_remedy": "Apply Trichoderma viride to soil. Spray Neem seed kernel extract (NSKE) 5%.",
        "medicine": "Spray Hexaconazole 5% EC at 200 ml per acre or Chlorothalonil 75% WP at 400g per acre.",
        "home_remedy_ta": "மண்ணில் ட்ரைகோடெர்மா விரிடி இடவும். 5% வேப்பங்கொட்டை சாற்றை தெளிக்கவும்.",
        "medicine_ta": "ஹெக்ஸாகோனசோல் 200 மில்லி அல்லது குளோரோதலோனில் 400 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "banana_pestalotiopsis": {
        "disease": "Banana Pestalotiopsis",
        "home_remedy": "Remove heavily infected leaves. Spray Pseudomonas fluorescens at 1 kg per acre.",
        "medicine": "Spray Mancozeb 75% WP at 400g per acre or Propiconazole 25% EC at 200 ml per acre.",
        "home_remedy_ta": "பாதிக்கப்பட்ட இலைகளை வெட்டவும். சூடோமோனாஸ் 1 கிலோவை ஏக்கருக்கு தெளிக்கவும்.",
        "medicine_ta": "மான்கோசெப் 400 கிராம் அல்லது புரோபிகோனசோல் 200 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "chilli_whitefly": {
        "disease": "Chilli Whitefly",
        "home_remedy": "Install yellow sticky traps at 15-20 per acre. Spray Neem oil (10,000 ppm) at 1 liter per acre.",
        "medicine": "Spray Diafenthiuron 50% WP at 250g per acre or Spiromesifen 22.9% SC at 200 ml per acre.",
        "home_remedy_ta": "ஏக்கருக்கு 15-20 மஞ்சள் ஒட்டுப்பொறிகளை வைக்கவும். 1 லிட்டர் வேப்பெண்ணெயை தெளிக்கவும்.",
        "medicine_ta": "டையபென்தியூரான் 250 கிராம் அல்லது ஸ்பிரோமெசிஃபென் 200 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Cercospora_leaf_spot Gray_leaf_spot": {
        "disease": "Cercospora Leaf Spot",
        "home_remedy": "Maintain weed-free field and proper plant spacing. Spray Pseudomonas at 1 kg per acre.",
        "medicine": "Spray Carbendazim 12% + Mancozeb 63% WP at 400g per acre.",
        "home_remedy_ta": "வயலில் களைகள் இல்லாமல் மற்றும் சரியான இடைவெளியுடன் பராமரிக்கவும். சூடோமோனாஸ் தெளிக்கவும்.",
        "medicine_ta": "கார்பென்டாசிம் + மான்கோசெப் 400 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "ants": {
        "disease": "Ants",
        "home_remedy": "Deep ploughing exposes nests. Apply organic manure mixed with neem cake at 100 kg per acre.",
        "medicine": "Apply Chlorpyrifos 20% EC at 500 ml per acre as soil drench if infestation is extremely severe.",
        "home_remedy_ta": "ஆழமாக உழுவதன் மூலம் எறும்புப் புற்றுகளை அழிக்கலாம். ஏக்கருக்கு 100 கிலோ வேப்பம் புண்ணாக்கை உரத்துடன் கலந்து இடவும்.",
        "medicine_ta": "தாக்கம் மிக அதிகமாக இருந்தால் குளோர்பைரிபாஸ் 500 மில்லியை மண்ணில் ஊற்றவும்."
    },
    "groundnut_late_leaf_spot": {
        "disease": "Groundnut Late Leaf Spot",
        "home_remedy": "Avoid waterlogging. Apply Trichoderma viride via soil application.",
        "medicine": "Spray Tebuconazole 25.9% EC at 200 ml per acre or Chlorothalonil 75% WP at 400g per acre.",
        "home_remedy_ta": "வயலில் நீர் தேங்குவதை தவிர்க்கவும். மண்ணில் ட்ரைகோடெர்மா விரிடி இடவும்.",
        "medicine_ta": "டெபுகோனசோல் 200 மில்லி அல்லது குளோரோதலோனில் 400 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Cedar_apple_rust": {
        "disease": "Cedar Apple Rust",
        "home_remedy": "Remove alternative hosts (cedar/juniper trees) near orchards. Spray Neem oil as preventive measure.",
        "medicine": "Spray Myclobutanil 10% WP at 200g per acre or Mancozeb 75% WP at 400g per acre.",
        "home_remedy_ta": "தோட்டத்தின் அருகே உள்ள மாற்று புரவலன் மரங்களை அகற்றவும். வேப்பெண்ணெய் தெளிக்கவும்.",
        "medicine_ta": "மைக்ளோபியூட்டானில் 200 கிராம் அல்லது மான்கோசெப் 400 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Common_rust_": {
        "disease": "Common Rust",
        "home_remedy": "Ensure early planting. Apply adequate potash fertilizer to improve plant resistance.",
        "medicine": "Spray Mancozeb 75% WP at 400g per acre or Azoxystrobin 23% SC at 200 ml per acre.",
        "home_remedy_ta": "முன்கூட்டியே நடவு செய்யவும். செடியின் எதிர்ப்பு சக்தியை அதிகரிக்க சாம்பல் சத்து (பொட்டாஷ்) உரமிடவும்.",
        "medicine_ta": "மான்கோசெப் 400 கிராம் அல்லது அசோக்ஸிஸ்ட்ரோபின் 200 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "wasp": {
        "disease": "Wasp",
        "home_remedy": "Wasps are natural predators of many agricultural pests. Do not destroy unless posing direct danger to workers.",
        "medicine": "No chemical control recommended as they assist in natural pest management.",
        "home_remedy_ta": "குளவிகள் பல விவசாய பூச்சிகளை அழிக்கும் நண்பன். விவசாயிகளுக்கு ஆபத்து இல்லையெனில் அழிக்க வேண்டாம்.",
        "medicine_ta": "இயற்கை பூச்சிக் கட்டுப்பாட்டிற்கு உதவுவதால் ரசாயன மருந்துகள் பரிந்துரைக்கப்படவில்லை."
    },
    "Aphids": {
        "disease": "Aphids",
        "home_remedy": "Release Ladybird beetles or Chrysoperla predators. Spray Neem oil (10,000 ppm) at 1 liter/acre.",
        "medicine": "Spray Imidacloprid 17.8% SL at 60 ml per acre or Thiamethoxam 25% WG at 40g per acre.",
        "home_remedy_ta": "பொறிவண்டு அல்லது கிரைசோபெர்லா போன்ற இரைவிழுங்கிகளை விடவும். 1 லிட்டர் வேப்பெண்ணெய் தெளிக்கவும்.",
        "medicine_ta": "இமிடாகுளோப்ரிட் 60 மில்லி அல்லது தயாமெத்தாக்சம் 40 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Cabbage Loopers": {
        "disease": "Cabbage Loopers",
        "home_remedy": "Use light traps. Spray Bacillus thuringiensis (Bt) at 400g per acre.",
        "medicine": "Spray Spinosad 45% SC at 60 ml per acre or Indoxacarb 14.5% SC at 150 ml per acre.",
        "home_remedy_ta": "விளக்குப்பொறி பயன்படுத்தவும். பாசில்லஸ் துரிஞ்சியென்சிஸ் (Bt) 400 கிராமை ஏக்கருக்கு தெளிக்கவும்.",
        "medicine_ta": "ஸ்பினோசாட் 60 மில்லி அல்லது இந்தோக்சாகார்ப் 150 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Western Corn Rootworms": {
        "disease": "Corn Rootworms",
        "home_remedy": "Implement strict crop rotation with non-host crops like soybeans. Deep summer ploughing.",
        "medicine": "Apply Fipronil 0.3% GR at 7 kg per acre as soil application before planting.",
        "home_remedy_ta": "சோயாபீன்ஸ் போன்ற மாற்று பயிர்களுடன் பயிர் சுழற்சி முறையை பின்பற்றவும். கோடையில் ஆழமாக உழவும்.",
        "medicine_ta": "நடவுக்கு முன் பிப்ரோனில் 0.3% GR 7 கிலோவை ஏக்கருக்கு மண்ணில் இடவும்."
    },
    "banana_panama": {
        "disease": "Banana Panama Disease (Fusarium Wilt)",
        "home_remedy": "Strictly use disease-free suckers/tissue culture. Apply Trichoderma viride at 2 kg/acre enriched in FYM.",
        "medicine": "No effective cure once infected. Drench soil with Carbendazim 50% WP at 2g/liter in early stages.",
        "home_remedy_ta": "நோய் தாக்காத கன்றுகளை மட்டுமே நடவும். 2 கிலோ ட்ரைகோடெர்மாவை தொழுஉரத்துடன் கலந்து மண்ணில் இடவும்.",
        "medicine_ta": "முற்றிலும் குணப்படுத்த முடியாது. ஆரம்ப நிலையில் கார்பென்டாசிம் மருந்தை வேரில் ஊற்றவும்."
    },
    "chilli_yellowish": {
        "disease": "Chilli Yellowing (Nutrient/Viral)",
        "home_remedy": "If nutrient related, apply well-decomposed FYM at 10 tons/acre. If viral, remove infected plants.",
        "medicine": "Apply micronutrient mixture foliar spray (Zinc, Boron). If virus vector, spray Imidacloprid 60ml/acre.",
        "home_remedy_ta": "சத்துக் குறைபாடாக இருந்தால் 10 டன் தொழுஉரம் இடவும். வைரஸ் நோயாக இருந்தால் செடியை பிடுங்கி எரிக்கவும்.",
        "medicine_ta": "நுண்ணூட்டச் சத்து கலவையை இலைவழியாக தெளிக்கவும். வைரஸ் பரப்பும் பூச்சிகளுக்கு இமிடாகுளோப்ரிட் தெளிக்கவும்."
    },
    "Colorado Potato Beetles": {
        "disease": "Potato Beetles",
        "home_remedy": "Use crop rotation. Spray Bacillus thuringiensis subsp. tenebrionis at 400g per acre.",
        "medicine": "Spray Spinosad 45% SC at 60 ml per acre or Thiamethoxam 25% WG at 40g per acre.",
        "home_remedy_ta": "பயிர் சுழற்சி முறையை பின்பற்றவும். பாசில்லஸ் துரிஞ்சியென்சிஸ் 400 கிராமை ஏக்கருக்கு தெளிக்கவும்.",
        "medicine_ta": "ஸ்பினோசாட் 60 மில்லி அல்லது தயாமெத்தாக்சம் 40 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "groundnut_rust": {
        "disease": "Groundnut Rust",
        "home_remedy": "Use resistant varieties. Spray Neem oil (10,000 ppm) at 1 liter per acre.",
        "medicine": "Spray Hexaconazole 5% EC at 200 ml per acre or Propiconazole 25% EC at 200 ml per acre.",
        "home_remedy_ta": "நோய் எதிர்ப்பு சக்தி கொண்ட ரகங்களை நடவும். 1 லிட்டர் வேப்பெண்ணெயை ஏக்கருக்கு தெளிக்கவும்.",
        "medicine_ta": "ஹெக்ஸாகோனசோல் 200 மில்லி அல்லது புரோபிகோனசோல் 200 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Northern_Leaf_Blight": {
        "disease": "Northern Leaf Blight",
        "home_remedy": "Plough under crop residues after harvest. Spray Pseudomonas fluorescens at 1 kg per acre.",
        "medicine": "Spray Mancozeb 75% WP at 400g per acre or Azoxystrobin 23% SC at 200 ml per acre.",
        "home_remedy_ta": "அறுவடைக்கு பின் பயிர் கழிவுகளை உழுது மண்ணில் புதைக்கவும். சூடோமோனாஸ் 1 கிலோவை ஏக்கருக்கு தெளிக்கவும்.",
        "medicine_ta": "மான்கோசெப் 400 கிராம் அல்லது அசோக்ஸிஸ்ட்ரோபின் 200 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Thrips": {
        "disease": "Thrips",
        "home_remedy": "Install blue sticky traps at 15 per acre. Spray Neem oil (10,000 ppm) at 1 liter per acre.",
        "medicine": "Spray Spinetoram 11.7% SC at 180 ml per acre or Fipronil 5% SC at 400 ml per acre.",
        "home_remedy_ta": "ஏக்கருக்கு 15 நீல ஒட்டுப்பொறிகளை வைக்கவும். 1 லிட்டர் வேப்பெண்ணெயை ஏக்கருக்கு தெளிக்கவும்.",
        "medicine_ta": "ஸ்பினெடோரம் 180 மில்லி அல்லது பிப்ரோனில் 400 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Septoria_leaf_spot": {
        "disease": "Septoria Leaf Spot",
        "home_remedy": "Practice 3-year crop rotation. Apply Pseudomonas fluorescens at 1 kg per acre.",
        "medicine": "Spray Chlorothalonil 75% WP at 400g per acre or Difenoconazole 25% EC at 150 ml per acre.",
        "home_remedy_ta": "3 ஆண்டு பயிர் சுழற்சி முறையை பின்பற்றவும். சூடோமோனாஸ் 1 கிலோவை ஏக்கருக்கு தெளிக்கவும்.",
        "medicine_ta": "குளோரோதலோனில் 400 கிராம் அல்லது டிபெனோகோனசோல் 150 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "groundnut_nutrition_deficiency": {
        "disease": "Nutrient Deficiency",
        "home_remedy": "Apply farmyard manure at 10 tons per acre and Gypsum at 200 kg per acre during pegging stage.",
        "medicine": "Apply multi-micronutrient mixture via foliar spray as per soil test recommendations.",
        "home_remedy_ta": "ஏக்கருக்கு 10 டன் தொழுஉரம் மற்றும் விழுது இறங்கும் பருவத்தில் 200 கிலோ ஜிப்சம் இடவும்.",
        "medicine_ta": "மண் பரிசோதனை முடிவுகளின்படி நுண்ணூட்டச் சத்து கலவையை இலைவழியாக தெளிக்கவும்."
    },
    "banana_yb_sigatoka": {
        "disease": "Banana Yellow Sigatoka",
        "home_remedy": "Prune severely diseased leaves. Ensure field drainage. Spray Pseudomonas fluorescens.",
        "medicine": "Spray Propiconazole 25% EC at 200 ml per acre or Mancozeb 75% WP at 400g per acre.",
        "home_remedy_ta": "பாதிக்கப்பட்ட இலைகளை கவாத்து செய்யவும். வயலில் நீர் தேங்காமல் பார்த்து சூடோமோனாஸ் தெளிக்கவும்.",
        "medicine_ta": "புரோபிகோனசோல் 200 மில்லி அல்லது மான்கோசெப் 400 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Apple_scab": {
        "disease": "Apple Scab",
        "home_remedy": "Apply 5% Urea to fallen leaves in autumn to speed up decomposition. Prune trees for airflow.",
        "medicine": "Spray Captan 50% WP at 500g per acre or Myclobutanil 10% WP at 200g per acre.",
        "home_remedy_ta": "இலையுதிர் காலத்தில் கீழே விழுந்த இலைகள் மீது 5% யூரியா தெளித்து மட்கச் செய்யவும். கவாத்து செய்யவும்.",
        "medicine_ta": "கேப்டான் 500 கிராம் அல்லது மைக்ளோபியூட்டானில் 200 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Citrus Canker": {
        "disease": "Citrus Canker",
        "home_remedy": "Prune infected twigs and burn them. Control leaf-miner insects using Neem oil.",
        "medicine": "Spray Copper Oxychloride 50% WP at 500g/acre + Streptomycin at 40g/acre.",
        "home_remedy_ta": "பாதிக்கப்பட்ட கிளைகளை வெட்டி எரிக்கவும். வேப்பெண்ணெய் தெளித்து இலைத்துளைப்பான்களை கட்டுப்படுத்தவும்.",
        "medicine_ta": "காப்பர் ஆக்ஸிகுளோரைடு 500 கிராம் + ஸ்ட்ரெப்டோமைசின் 40 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Fall Armyworms": {
        "disease": "Fall Armyworms",
        "home_remedy": "Install pheromone traps at 10/acre. Apply sand + lime (9:1) directly into the plant whorls.",
        "medicine": "Spray Spinetoram 11.7% SC at 100 ml per acre or Emamectin Benzoate 5% SG at 80g per acre.",
        "home_remedy_ta": "ஏக்கருக்கு 10 இனக்கவர்ச்சிப் பொறிகளை வைக்கவும். மணல் மற்றும் சுண்ணாம்பு (9:1) கலவையை குருத்தில் தூவவும்.",
        "medicine_ta": "ஸ்பினெடோரம் 100 மில்லி அல்லது எமாமெக்டின் பென்சோயேட் 80 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Brown Marmorated Stink Bugs": {
        "disease": "Stink Bugs",
        "home_remedy": "Use pheromone-baited traps at field borders. Spray Neem oil (10,000 ppm) heavily.",
        "medicine": "Spray Bifenthrin 10% EC at 250 ml per acre or Lambda-cyhalothrin 5% EC at 200 ml per acre.",
        "home_remedy_ta": "வயல் வரப்புகளில் இனக்கவர்ச்சிப் பொறிகளை வைக்கவும். வேப்பெண்ணெயை அடர்த்தியாக தெளிக்கவும்.",
        "medicine_ta": "பைபென்த்ரின் 250 மில்லி அல்லது லாம்ப்டா-சைகலோத்ரின் 200 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Target_Spot": {
        "disease": "Target Spot",
        "home_remedy": "Improve canopy airflow by pruning lower leaves. Spray Pseudomonas fluorescens at 1 kg per acre.",
        "medicine": "Spray Chlorothalonil 75% WP at 400g per acre or Azoxystrobin 23% SC at 200 ml per acre.",
        "home_remedy_ta": "கீழ் இலைகளை கவாத்து செய்து காற்றோட்டத்தை அதிகரிக்கவும். சூடோமோனாஸ் 1 கிலோவை ஏக்கருக்கு தெளிக்கவும்.",
        "medicine_ta": "குளோரோதலோனில் 400 கிராம் அல்லது அசோக்ஸிஸ்ட்ரோபின் 200 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "moth": {
        "disease": "Moth (Lepidoptera Pests)",
        "home_remedy": "Install light traps at 1 per acre and pheromone traps at 5-10 per acre.",
        "medicine": "Spray Bacillus thuringiensis (Bt) at 400g per acre or Chlorantraniliprole 18.5% SC at 60 ml per acre.",
        "home_remedy_ta": "ஏக்கருக்கு 1 விளக்குப்பொறி மற்றும் 5-10 இனக்கவர்ச்சிப் பொறிகளை வைக்கவும்.",
        "medicine_ta": "பாசில்லஸ் துரிஞ்சியென்சிஸ் (Bt) 400 கிராம் அல்லது குளோரான்ட்ரினிலிப்ரோல் 60 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "radish_flea_beetle": {
        "disease": "Flea Beetle",
        "home_remedy": "Use floating row covers. Apply Neem cake to the soil at 100 kg per acre.",
        "medicine": "Spray Imidacloprid 17.8% SL at 60 ml per acre or Thiamethoxam 25% WG at 40g per acre.",
        "home_remedy_ta": "பாதுகாப்பு வலைகளை பயன்படுத்தவும். ஏக்கருக்கு 100 கிலோ வேப்பம் புண்ணாக்கை மண்ணில் இடவும்.",
        "medicine_ta": "இமிடாகுளோப்ரிட் 60 மில்லி அல்லது தயாமெத்தாக்சம் 40 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "Haunglongbing_(Citrus_greening)": {
        "disease": "Citrus Greening",
        "home_remedy": "Remove and destroy infected trees completely. Eradicate Asian citrus psyllid vectors.",
        "medicine": "No cure. Spray Imidacloprid 17.8% SL at 60 ml per acre to control the psyllid vectors.",
        "home_remedy_ta": "பாதிக்கப்பட்ட மரங்களை வேரோடு பிடுங்கி எரிக்கவும். இதை பரப்பும் அசுவினிகளை அழிக்கவும்.",
        "medicine_ta": "இதற்கு மருந்து இல்லை. நோய் பரப்பும் பூச்சிகளை அழிக்க இமிடாகுளோப்ரிட் 60 மில்லியை தெளிக்கவும்."
    },
    "chilli_anthracnose": {
        "disease": "Chilli Anthracnose",
        "home_remedy": "Use disease-free seeds. Spray Pseudomonas fluorescens at 1 kg per acre.",
        "medicine": "Spray Azoxystrobin 23% SC at 200 ml per acre or Carbendazim 12% + Mancozeb 63% WP at 400g per acre.",
        "home_remedy_ta": "தரமான விதைகளை பயன்படுத்தவும். சூடோமோனாஸ் 1 கிலோவை ஏக்கருக்கு தெளிக்கவும்.",
        "medicine_ta": "அசோக்ஸிஸ்ட்ரோபின் 200 மில்லி அல்லது கார்பென்டாசிம் + மான்கோசெப் 400 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "healthy": {
        "disease": "Healthy Crop",
        "home_remedy": "Crop is perfectly healthy! Continue regular application of farmyard manure and proper irrigation.",
        "medicine": "No chemical treatment required. Apply prophylactic Neem oil spray every 15 days.",
        "home_remedy_ta": "பயிர் மிகவும் ஆரோக்கியமாக உள்ளது! தொடர்ந்து தொழுஉரம் இட்டு, முறையாக நீர் பாய்ச்சவும்.",
        "medicine_ta": "ரசாயன மருந்து தேவையில்லை. முன்னெச்சரிக்கையாக 15 நாட்களுக்கு ஒருமுறை வேப்பெண்ணெய் தெளிக்கவும்."
    },
    "banana_sigatoka": {
        "disease": "Banana Sigatoka",
        "home_remedy": "Remove and burn infected leaves. Ensure proper drainage. Spray Pseudomonas fluorescens.",
        "medicine": "Spray Propiconazole 25% EC at 200 ml per acre or Tebuconazole 25.9% EC at 200 ml per acre.",
        "home_remedy_ta": "பாதிக்கப்பட்ட இலைகளை வெட்டி எரிக்கவும். நல்ல வடிகால் வசதி செய்து சூடோமோனாஸ் தெளிக்கவும்.",
        "medicine_ta": "புரோபிகோனசோல் 200 மில்லி அல்லது டெபுகோனசோல் 200 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "banana_insectpest": {
        "disease": "Banana Insect Pest (Weevils/Aphids)",
        "home_remedy": "Use longitudinal split pseudostem traps at 40 per acre. Spray Neem oil (10,000 ppm).",
        "medicine": "Apply Chlorpyrifos 20% EC at 1 liter per acre as soil drench around the pseudostem.",
        "home_remedy_ta": "ஏக்கருக்கு 40 வாழைகிழங்கு பொறிகளை வைக்கவும். வேப்பெண்ணெய் தெளிக்கவும்.",
        "medicine_ta": "வாழைமரத்தை சுற்றி குளோர்பைரிபாஸ் 1 லிட்டரை ஏக்கருக்கு மண்ணில் ஊற்றவும்."
    },
    "banana_moko": {
        "disease": "Banana Moko Disease",
        "home_remedy": "Eradicate infected plants immediately. Disinfect tools with 1% Sodium Hypochlorite.",
        "medicine": "No chemical cure. Prevent spread by controlling insect vectors and ensuring strict field sanitation.",
        "home_remedy_ta": "பாதிக்கப்பட்ட மரங்களை உடனடியாக அழிக்கவும். கருவிகளை கிருமிநாசினி கொண்டு சுத்தம் செய்யவும்.",
        "medicine_ta": "மருந்து இல்லை. நோய் பரப்பும் பூச்சிகளை கட்டுப்படுத்தி வயலை சுத்தமாக பராமரிக்கவும்."
    },
    "banana_bract_mosaic_virus": {
        "disease": "Banana Bract Mosaic Virus",
        "home_remedy": "Uproot and destroy infected plants. Keep field weed-free. Control aphid vectors using Neem oil.",
        "medicine": "Spray Imidacloprid 17.8% SL at 60 ml per acre or Thiamethoxam 25% WG at 40g per acre to control vectors.",
        "home_remedy_ta": "பாதிக்கப்பட்ட மரங்களை வேரோடு பிடுங்கி எரிக்கவும். அசுவினிகளை கட்டுப்படுத்த வேப்பெண்ணெய் தெளிக்கவும்.",
        "medicine_ta": "வைரஸை பரப்பும் அசுவினிகளை அழிக்க இமிடாகுளோப்ரிட் 60 மில்லி அல்லது தயாமெத்தாக்சம் 40 கிராமை தெளிக்கவும்."
    },
    "grasshopper": {
        "disease": "Grasshoppers",
        "home_remedy": "Deep summer ploughing destroys egg pods. Maintain clean field borders.",
        "medicine": "Spray Malathion 50% EC at 400 ml per acre or Chlorpyrifos 20% EC at 500 ml per acre.",
        "home_remedy_ta": "கோடையில் ஆழமாக உழுவதன் மூலம் முட்டைகளை அழிக்கலாம். வயல் வரப்புகளை சுத்தமாக வைக்கவும்.",
        "medicine_ta": "மாலத்தியான் 400 மில்லி அல்லது குளோர்பைரிபாஸ் 500 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "snail": {
        "disease": "Snails",
        "home_remedy": "Hand-pick during night/early morning. Apply coarse sand or ash borders around the field.",
        "medicine": "Broadcast Metaldehyde 2.5% pellets at 2 kg per acre uniformly across the field.",
        "home_remedy_ta": "இரவு அல்லது அதிகாலையில் கையால் பிடித்து அழிக்கவும். வரப்பை சுற்றி மணல் அல்லது சாம்பல் தூவவும்.",
        "medicine_ta": "மெட்டல்டிகைடு 2.5% மாத்திரைகளை ஏக்கருக்கு 2 கிலோ வீதம் வயலில் பரவலாக தூவவும்."
    },
    "slug": {
        "disease": "Slugs",
        "home_remedy": "Remove hiding places like heavy mulch or debris. Trap using shallow beer or yeast traps.",
        "medicine": "Broadcast Metaldehyde 2.5% pellets at 2 kg per acre uniformly across the field.",
        "home_remedy_ta": "வயலில் உள்ள குப்பைகளை அகற்றவும். ஈஸ்ட் பொறிகளை பயன்படுத்தி பிடிக்கலாம்.",
        "medicine_ta": "மெட்டல்டிகைடு 2.5% மாத்திரைகளை ஏக்கருக்கு 2 கிலோ வீதம் வயலில் பரவலாக தூவவும்."
    },
    "earwig": {
        "disease": "Earwigs",
        "home_remedy": "Earwigs are largely beneficial predators of aphids. Control only if crop damage is significant using oil traps.",
        "medicine": "Apply Carbaryl 50% WP at 400g per acre only if infestation reaches economic threshold.",
        "home_remedy_ta": "இவை அசுவினிகளை உண்ணும் நண்பன். பயிருக்கு அதிக சேதம் ஏற்பட்டால் மட்டும் எண்ணெய் பொறிகளை பயன்படுத்தவும்.",
        "medicine_ta": "சேதம் மிக அதிகமாக இருந்தால் மட்டும் கார்பரைல் 400 கிராமை ஏக்கருக்கு தெளிக்கவும்."
    },
    "weevil": {
        "disease": "Weevils",
        "home_remedy": "Use pheromone traps specific to the weevil species. Practice strict crop rotation.",
        "medicine": "Apply Chlorpyrifos 20% EC at 1 liter per acre as soil drench or spray depending on the crop.",
        "home_remedy_ta": "பயிர் சுழற்சி முறையை பின்பற்றவும். இனக்கவர்ச்சிப் பொறிகளை பயன்படுத்தவும்.",
        "medicine_ta": "குளோர்பைரிபாஸ் 1 லிட்டரை ஏக்கருக்கு மண்ணில் ஊற்றவும் அல்லது தெளிக்கவும்."
    },
    "beetle": {
        "disease": "Beetles",
        "home_remedy": "Use light traps at night to attract adult beetles. Deep summer ploughing to expose pupae.",
        "medicine": "Spray Spinosad 45% SC at 60 ml per acre or Imidacloprid 17.8% SL at 60 ml per acre.",
        "home_remedy_ta": "இரவில் விளக்குப்பொறி வைத்து வண்டுகளை பிடிக்கலாம். கோடையில் ஆழமாக உழவும்.",
        "medicine_ta": "ஸ்பினோசாட் 60 மில்லி அல்லது இமிடாகுளோப்ரிட் 60 மில்லியை ஏக்கருக்கு தெளிக்கவும்."
    },
    "earthworms": {
        "disease": "Earthworms (Beneficial)",
        "home_remedy": "Extremely beneficial for soil aeration and fertility (Vermicomposting). Do not apply harsh chemicals.",
        "medicine": "No treatment required. Avoid using toxic soil-drench pesticides.",
        "home_remedy_ta": "மண் வளத்தை பெருக்கும் உழவனின் நண்பன். ரசாயன மருந்துகளை மண்ணில் ஊற்ற வேண்டாம்.",
        "medicine_ta": "மருந்து தேவையில்லை. நச்சுத்தன்மை வாய்ந்த பூச்சிக்கொல்லிகளை தவிர்க்கவும்."
    }
}

treatments_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'treatments.json')
with open(treatments_path, "w", encoding="utf-8") as f:
    json.dump(treatments, f, ensure_ascii=False, indent=4)
print(f"Successfully generated {treatments_path}")
