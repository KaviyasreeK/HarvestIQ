import { useState, useEffect, useRef, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { ChevronLeft, ShoppingCart, Wheat, MapPin, Mic, RefreshCw, Phone, X } from "lucide-react";
import { useI18n } from "@/i18n/I18nContext";
import { PhoneShell } from "@/components/PhoneShell";

// ─── Types ────────────────────────────────────────────────────────────────────

interface Seller {
  id: number;
  name: string;
  phone: string;
  product: string;
  quantity: number;
  price: number;
  city: string;
  district: string;
  state: string;
  village?: string;
  match_status?: string;
}

interface Buyer {
  id: number;
  name: string;
  phone: string;
  product: string;
  required_quantity: number;
  budget: number;
  city: string;
  district: string;
  state: string;
  match_status?: string;
}

interface PriceHint {
  modal_price: number;
  min_price: number;
  max_price: number;
  suggested_min: number;
  suggested_max: number;
  market: string;
  is_benchmark: boolean;
}

type Screen = "landing" | "seller" | "buyer";
type Tab = "register" | "existing";

// ─── Indian States + Districts ─────────────────────────────────────────────────

const STATES_DISTRICTS: Record<string, string[]> = {
  "Andhra Pradesh": ["Visakhapatnam","Vijayawada","Guntur","Nellore","Kurnool","Tirupati","Kadapa","Anantapur","Krishna","East Godavari","West Godavari","Srikakulam","Vizianagaram","Prakasam","Chittoor"],
  "Assam": ["Guwahati","Dibrugarh","Jorhat","Silchar","Nagaon","Tezpur","Dhubri","Karimganj"],
  "Bihar": ["Patna","Gaya","Muzaffarpur","Bhagalpur","Darbhanga","Arrah","Begusarai","Samastipur","Purnia","Katihar"],
  "Chhattisgarh": ["Raipur","Bilaspur","Durg","Bhilai","Korba","Raigarh","Rajnandgaon"],
  "Gujarat": ["Ahmedabad","Surat","Vadodara","Rajkot","Bhavnagar","Jamnagar","Gandhinagar","Anand","Mehsana","Patan","Banaskantha","Junagadh","Amreli"],
  "Haryana": ["Gurugram","Faridabad","Hisar","Rohtak","Panipat","Ambala","Karnal","Sonipat","Yamunanagar","Bhiwani","Sirsa"],
  "Karnataka": ["Bengaluru","Mysuru","Hubballi","Mangaluru","Belagavi","Davanagere","Vijayapura","Shivamogga","Tumkur","Kalaburagi","Raichur","Ballari","Dharwad","Hassan","Kodagu"],
  "Kerala": ["Thiruvananthapuram","Kochi","Kozhikode","Thrissur","Kollam","Palakkad","Alappuzha","Kannur","Malappuram","Kottayam","Ernakulam","Kasaragod","Wayanad","Idukki","Pathanamthitta"],
  "Madhya Pradesh": ["Bhopal","Indore","Jabalpur","Gwalior","Ujjain","Rewa","Sagar","Satna","Dewas","Ratlam","Chhindwara","Vidisha"],
  "Maharashtra": ["Mumbai","Pune","Nagpur","Nashik","Aurangabad","Solapur","Kolhapur","Amravati","Nanded","Latur","Jalgaon","Akola","Satara","Sangli","Ratnagiri","Sindhudurg"],
  "Odisha": ["Bhubaneswar","Cuttack","Rourkela","Sambalpur","Puri","Berhampur","Balasore","Koraput","Kalahandi"],
  "Punjab": ["Ludhiana","Amritsar","Jalandhar","Patiala","Bathinda","Mohali","Hoshiarpur","Gurdaspur","Ferozepur"],
  "Rajasthan": ["Jaipur","Jodhpur","Udaipur","Kota","Bikaner","Ajmer","Sikar","Alwar","Bharatpur","Ganganagar","Churu","Nagaur","Barmer","Jaisalmer"],
  "Tamil Nadu": ["Chennai","Coimbatore","Madurai","Tiruchirappalli","Salem","Tirunelveli","Erode","Vellore","Tiruppur","Dindigul","Thanjavur","Kancheepuram","Cuddalore","Villupuram","Namakkal","Karur","Perambalur","Pudukkottai","Sivaganga","Virudhunagar","Thoothukudi","Ramanathapuram","The Nilgiris"],
  "Telangana": ["Hyderabad","Warangal","Nizamabad","Khammam","Karimnagar","Nalgonda","Mahabubnagar","Rangareddy","Medak","Adilabad"],
  "Uttar Pradesh": ["Lucknow","Kanpur","Agra","Varanasi","Allahabad","Ghaziabad","Meerut","Noida","Bareilly","Aligarh","Moradabad","Saharanpur","Gorakhpur","Jhansi","Mathura"],
  "Uttarakhand": ["Dehradun","Haridwar","Haldwani","Nainital","Roorkee","Rishikesh","Almora","Mussoorie"],
  "West Bengal": ["Kolkata","Howrah","Durgapur","Asansol","Siliguri","Bardhaman","Malda","Murshidabad","Nadia","Cooch Behar","Jalpaiguri"],
};

// ─── Tamil translations for States + Districts ─────────────────────────────────
const STATE_NAME_TA: Record<string, string> = {
  "Andhra Pradesh": "ஆந்திரப் பிரதேசம்",
  "Assam": "அசாம்",
  "Bihar": "பீஹார்",
  "Chhattisgarh": "சத்தீஸ்கர்",
  "Gujarat": "குஜராத்",
  "Haryana": "ஹரியானா",
  "Karnataka": "கர்நாடகா",
  "Kerala": "கேரளா",
  "Madhya Pradesh": "மத்தியப் பிரதேசம்",
  "Maharashtra": "மகாராஷ்டிரா",
  "Odisha": "ஒடிசா",
  "Punjab": "பஞ்சாப்",
  "Rajasthan": "ராஜஸ்தான்",
  "Tamil Nadu": "தமிழ்நாடு",
  "Telangana": "தெலங்கானா",
  "Uttar Pradesh": "உத்தரப் பிரதேசம்",
  "Uttarakhand": "உத்தராகண்ட்",
  "West Bengal": "மேற்கு வங்காளம்",
};

const DISTRICT_NAME_TA: Record<string, string> = {
  // Tamil Nadu
  "Chennai":"சென்னை","Coimbatore":"கோயம்புத்தூர்","Madurai":"மதுரை",
  "Tiruchirappalli":"திருச்சிராப்பள்ளி","Salem":"சேலம்","Tirunelveli":"திருநெல்வேலி",
  "Erode":"ஈரோடு","Vellore":"வேலூர்","Tiruppur":"திருப்பூர்","Dindigul":"திண்டுக்கல்",
  "Thanjavur":"தஞ்சாவூர்","Kancheepuram":"காஞ்சிபுரம்","Cuddalore":"கடலூர்",
  "Villupuram":"விழுப்புரம்","Namakkal":"நாமக்கல்","Karur":"கரூர்",
  "Perambalur":"பெரம்பலூர்","Pudukkottai":"புதுக்கோட்டை","Sivaganga":"சிவகங்கை",
  "Virudhunagar":"விருதுநகர்","Thoothukudi":"தூத்துக்குடி",
  "Ramanathapuram":"இராமநாதபுரம்","The Nilgiris":"நீலகிரி",
  // Andhra Pradesh
  "Visakhapatnam":"விசாகப்பட்டினம்","Vijayawada":"விஜயவாடா","Guntur":"குண்டூர்",
  "Nellore":"நெல்லூர்","Kurnool":"கர்னூல்","Tirupati":"திருப்பதி",
  "Kadapa":"கடப்பா","Anantapur":"அனந்தப்பூர்","Krishna":"கிருஷ்ணா",
  "East Godavari":"கிழக்கு கோதாவரி","West Godavari":"மேற்கு கோதாவரி",
  "Srikakulam":"ஸ்ரீகாகுளம்","Vizianagaram":"விசியநகரம்",
  "Prakasam":"பிரகாசம்","Chittoor":"சித்தூர்",
  // Assam
  "Guwahati":"குவாஹாட்டி","Dibrugarh":"திப்ருகர்","Jorhat":"ஜோர்ஹாட்",
  "Silchar":"சில்சார்","Nagaon":"நாகான்","Tezpur":"தேஸ்பூர்",
  "Dhubri":"துப்ரி","Karimganj":"கரிம்கஞ்ச்",
  // Bihar
  "Patna":"பட்னா","Gaya":"கயா","Muzaffarpur":"முஸாஃபர்பூர்",
  "Bhagalpur":"பகல்பூர்","Darbhanga":"தர்பாங்கா","Arrah":"ஆரா",
  "Begusarai":"பேகுஸராய்","Samastipur":"சமஸ்திப்பூர்","Purnia":"பூர்ணியா","Katihar":"கட்டிகார்",
  // Chhattisgarh
  "Raipur":"ரைப்பூர்","Bilaspur":"பிலாஸ்பூர்","Durg":"துர்க்",
  "Bhilai":"பிலாய்","Korba":"கோர்பா","Raigarh":"ரைகர்","Rajnandgaon":"ராஜ்நாந்த்கான்",
  // Gujarat
  "Ahmedabad":"அகமதாபாத்","Surat":"சூரத்","Vadodara":"வடோதரா",
  "Rajkot":"ராஜ்கோட்","Bhavnagar":"பாவ்நகர்","Jamnagar":"ஜாம்நகர்",
  "Gandhinagar":"காந்திநகர்","Anand":"ஆனந்த்","Mehsana":"மேசானா",
  "Patan":"பாட்டன்","Banaskantha":"பனஸ்கந்தா","Junagadh":"ஜுனாகத்","Amreli":"அம்ரேலி",
  // Haryana
  "Gurugram":"குருகிராம்","Faridabad":"ஃபரிதாபாத்","Hisar":"ஹிஸார்",
  "Rohtak":"ரோஹ்தக்","Panipat":"பானிப்பட்","Ambala":"அம்பாலா",
  "Karnal":"கர்னால்","Sonipat":"சோனிபட்","Yamunanagar":"யமுனாநகர்",
  "Bhiwani":"பிவானி","Sirsa":"சிர்சா",
  // Karnataka
  "Bengaluru":"பெங்களூரு","Mysuru":"மைசூரு","Hubballi":"ஹுப்பள்ளி",
  "Mangaluru":"மங்களூரு","Belagavi":"பேலகாவி","Davanagere":"தாவணகிரி",
  "Vijayapura":"விஜயபுரா","Shivamogga":"சிவமொக்கா","Tumkur":"தும்குரு",
  "Kalaburagi":"கலபுர்கி","Raichur":"ரைச்சூர்","Ballari":"பல்லாரி",
  "Dharwad":"தர்வாட்","Hassan":"ஹாசன்","Kodagu":"கொடகு",
  // Kerala
  "Thiruvananthapuram":"திருவனந்தபுரம்","Kochi":"கொச்சி","Kozhikode":"கோழிக்கோடு",
  "Thrissur":"திரிசூர்","Kollam":"கொல்லம்","Palakkad":"பாலக்காடு",
  "Alappuzha":"ஆலப்புழா","Kannur":"கண்ணூர்","Malappuram":"மலப்புரம்",
  "Kottayam":"கோட்டயம்","Ernakulam":"எர்ணாகுளம்","Kasaragod":"கஸர்கோடு",
  "Wayanad":"வயநாடு","Idukki":"இடுக்கி","Pathanamthitta":"பத்தனம்திட்டா",
  // Madhya Pradesh
  "Bhopal":"போபால்","Indore":"இந்தோர்","Jabalpur":"ஜபல்பூர்",
  "Gwalior":"குவாலியர்","Ujjain":"உஜ்ஜைன்","Rewa":"ரேவா",
  "Sagar":"சாகர்","Satna":"சத்னா","Dewas":"தேவாஸ்",
  "Ratlam":"ராட்லாம்","Chhindwara":"சிந்த்வாரா","Vidisha":"விதிஷா",
  // Maharashtra
  "Mumbai":"மும்பை","Pune":"புனே","Nagpur":"நாக்பூர்",
  "Nashik":"நாசிக்","Aurangabad":"அவுரங்காபாத்","Solapur":"சோலாப்பூர்",
  "Kolhapur":"கொல்ஹாப்பூர்","Amravati":"அம்ரவதி","Nanded":"நாந்தேட்",
  "Latur":"லாட்டூர்","Jalgaon":"ஜல்கான்","Akola":"அகோலா",
  "Satara":"சதாரா","Sangli":"சாங்லி","Ratnagiri":"ரத்நகிரி","Sindhudurg":"சிந்துதுர்க்",
  // Odisha
  "Bhubaneswar":"புவனேஸ்வர்","Cuttack":"கட்டாக்","Rourkela":"ரூர்கேலா",
  "Sambalpur":"சம்பல்பூர்","Puri":"பூரி","Berhampur":"பெர்ஹாம்பூர்",
  "Balasore":"பாலசோர்","Koraput":"கொராபுட்","Kalahandi":"கலஹண்டி",
  // Punjab
  "Ludhiana":"லுதியானா","Amritsar":"அமிர்தசரஸ்","Jalandhar":"ஜலந்தர்",
  "Patiala":"பாட்டியாலா","Bathinda":"பதிண்டா","Mohali":"மோஹாலி",
  "Hoshiarpur":"ஹோஷியார்பூர்","Gurdaspur":"குர்தாஸ்பூர்","Ferozepur":"ஃபிரோஸ்பூர்",
  // Rajasthan
  "Jaipur":"ஜெய்ப்பூர்","Jodhpur":"ஜோத்பூர்","Udaipur":"உதய்பூர்",
  "Kota":"கோட்டா","Bikaner":"பிகானேர்","Ajmer":"அஜ்மேர்",
  "Sikar":"சிகர்","Alwar":"அல்வார்","Bharatpur":"பரத்பூர்",
  "Ganganagar":"கங்கா நகர்","Churu":"சுரு","Nagaur":"நாகோர்",
  "Barmer":"பார்மர்","Jaisalmer":"ஜைசல்மேர்",
  // Telangana
  "Hyderabad":"ஹைதராபாத்","Warangal":"வாரங்கல்","Nizamabad":"நிஜாமாபாத்",
  "Khammam":"கம்மம்","Karimnagar":"கரீம்நகர்","Nalgonda":"நல்கொண்டா",
  "Mahabubnagar":"மஹபூப்நகர்","Rangareddy":"ரங்காரெட்டி","Medak":"மேடக்","Adilabad":"ஆதிலாபாத்",
  // Uttar Pradesh
  "Lucknow":"லக்னோ","Kanpur":"கான்பூர்","Agra":"ஆக்ரா",
  "Varanasi":"வாரணாசி","Allahabad":"அலகாபாத்","Ghaziabad":"காஜியாபாத்",
  "Meerut":"மீரட்","Noida":"நொய்டா","Bareilly":"பரேலி",
  "Aligarh":"அலிகர்","Moradabad":"முராதாபாத்","Saharanpur":"சஹாரான்பூர்",
  "Gorakhpur":"கோரக்பூர்","Jhansi":"ஜான்சி","Mathura":"மதுரா",
  // Uttarakhand
  "Dehradun":"தேராடூன்","Haridwar":"ஹரித்வார்","Haldwani":"ஹல்த்வானி",
  "Nainital":"நைனிட்டால்","Roorkee":"ரூர்கி","Rishikesh":"ரிஷிகேஷ்",
  "Almora":"அல்மோரா","Mussoorie":"மசூரி",
  // West Bengal
  "Kolkata":"கொல்கத்தா","Howrah":"ஹவுரா","Durgapur":"துர்காப்பூர்",
  "Asansol":"ஆசன்சோல்","Siliguri":"சிலிகுரி","Bardhaman":"பர்த்தமான்",
  "Malda":"மால்டா","Murshidabad":"முர்ஷிதாபாத்","Nadia":"நாடியா",
  "Cooch Behar":"கூச்பிஹார்","Jalpaiguri":"ஜல்பைகுரி",
};

// ─── Name Validation ──────────────────────────────────────────────────────────
// Returns an error message string if invalid, or "" if valid.
function validateName(name: string, lang: string): string {
  if (!name.trim()) return "";
  if (lang === "ta") {
    // Tamil Unicode block: \u0B80–\u0BFF, plus space, period, apostrophe
    const valid = /^[\u0B80-\u0BFF .']+$/.test(name);
    if (!valid) return "பெயர் தமிழ் எழுத்துக்களில் மட்டும் இருக்க வேண்டும்";
  } else {
    // English mode: only Latin letters, spaces, periods, apostrophes
    const valid = /^[A-Za-z .']+$/.test(name);
    if (!valid) return "Name must contain only English characters";
  }
  return "";
}

const PRODUCT_EMOJI: Record<string, string> = {
  "Paddy (Common)":"🌾","Paddy (Basmati)":"🌾","Wheat":"🌿","Maize":"🌽","Jowar (Sorghum)":"🌿",
  "Bajra (Pearl Millet)":"🌿","Ragi (Finger Millet)":"🌿","Onion":"🧅","Potato":"🥔","Tomato":"🍅",
  "Green Chilli":"🌶️","Red Chilli":"🌶️","Brinjal":"🍆","Cabbage":"🥬","Cauliflower":"🥦",
  "Sugarcane":"🎋","Cotton":"🏵️","Groundnut":"🥜","Soyabean":"🫘","Banana":"🍌","Mango":"🥭",
  "Coconut":"🥥","Turmeric":"🟡","Black Gram (Urad)":"🫘","Green Gram (Moong)":"🫛",
  "Red Gram (Arhar/Tur)":"🫘","Mustard":"🌻","Lemon":"🍋","Capsicum":"🫑","Garlic":"🧄",
  "Ginger (Fresh)":"🫚","Carrot":"🥕","Bitter Gourd":"🥒","Drumstick":"🥢","Apple":"🍎",
  "Guava":"🍐","Papaya":"🍈","Pomegranate":"🍑","Grapes":"🍇","Pineapple":"🍍","Orange":"🍊",
  "Watermelon":"🍉","Cardamom":"🫘","Black Pepper":"🧆","Tea":"🍵","Coffee":"☕",
  // Extended crops from backend
  "Amaranthus":"🌿","Arecanut":"🌴","Ash Gourd":"🎃","Bottle Gourd":"🫙","Cashewnut":"🥜",
  "Castor Seed":"🌱","Cluster Beans":"🫘","Coriander":"🌿","Cucumber":"🥒","Elephant Yam":"🌿",
  "Field Pea":"🫘","French Beans":"🫘","Horse Gram":"🫘","Jack Fruit":"🍈","Jowar":"🌿",
  "Kaddi":"🌿","Knol-Kol":"🥦","Ladies Finger":"🌿","Lentil":"🫘","Linseed":"🌱",
  "Litchi":"🍒","Long Melon":"🍈","Lotus Seed":"🌸","Maize (Corn)":"🌽","Methi (Fenugreek)":"🌿",
  "Moath Dal":"🫘","Mousambi (Sweet Lime)":"🍋","Niger Seed":"🌻","Okra":"🌿",
  "Peas":"🫘","Pegeon Pea":"🫘","Pumpkin":"🎃","Radish":"🥕","Ram Kela":"🍌",
  "Rice":"🍚","Ridge Gourd":"🥒","Safflower":"🌼","Sesame":"🌱","Snake Gourd":"🥒",
  "Sponge Gourd":"🥒","Spinach":"🥬","Strawberry":"🍓","Sunflower":"🌻","Tamarind":"🫘",
  "Tinda":"🥒","Tobacco":"🌿","Toor Dal":"🫘","Turnip":"🥕","Wheat (MP)":"🌿",
  "Yam":"🌿","Jowar (Fodder)":"🌿","Bajra (Fodder)":"🌿","Maize (Fodder)":"🌿",
};

const PRODUCT_TAMIL: Record<string, string> = {
  // Cereals & Millets
  "Paddy (Common)":"நெல்","Paddy (Basmati)":"பாஸ்மதி நெல்","Rice":"அரிசி",
  "Wheat":"கோதுமை","Wheat (MP)":"கோதுமை","Maize":"மக்காச்சோளம்","Maize (Corn)":"மக்காச்சோளம்",
  "Jowar (Sorghum)":"சோளம்","Jowar":"சோளம்","Jowar (Fodder)":"தீவனச்சோளம்",
  "Bajra (Pearl Millet)":"கம்பு","Bajra (Fodder)":"தீவனக்கம்பு",
  "Ragi (Finger Millet)":"கேழ்வரகு",
  // Pulses
  "Black Gram (Urad)":"உளுந்து","Green Gram (Moong)":"பாசிப்பயிறு",
  "Red Gram (Arhar/Tur)":"துவரம்பருப்பு","Toor Dal":"துவரம்பருப்பு",
  "Horse Gram":"கொள்ளு","Field Pea":"வெள்ளை பட்டாணி","Peas":"பட்டாணி",
  "Lentil":"பருப்பு","Moath Dal":"மோத்து பருப்பு","Pegeon Pea":"துவரை",
  "French Beans":"பீன்ஸ்","Cluster Beans":"கொத்தவரை",
  // Oilseeds
  "Mustard":"கடுகு","Groundnut":"நிலக்கடலை","Soyabean":"சோயாபீன்",
  "Sesame":"எள்","Linseed":"ஆளி விதை","Castor Seed":"ஆமணக்கு விதை",
  "Safflower":"குசும்ப","Sunflower":"சூரியகாந்தி","Niger Seed":"நைஜர் விதை",
  "Cashewnut":"முந்திரி","Arecanut":"கமுகு",
  // Vegetables
  "Onion":"வெங்காயம்","Potato":"உருளைக்கிழங்கு","Tomato":"தக்காளி",
  "Green Chilli":"பச்சை மிளகாய்","Red Chilli":"காய்ந்த மிளகாய்",
  "Brinjal":"கத்திரிக்காய்","Cabbage":"முட்டைகோஸ்","Cauliflower":"காலிபிளவர்",
  "Capsicum":"குடைமிளகாய்","Okra":"வெண்டைக்காய்","Ladies Finger":"வெண்டைக்காய்",
  "Garlic":"பூண்டு","Ginger (Fresh)":"இஞ்சி","Carrot":"கேரட்",
  "Bitter Gourd":"பாகற்காய்","Bottle Gourd":"சுரைக்காய்","Ridge Gourd":"பீர்க்கங்காய்",
  "Snake Gourd":"புடலங்காய்","Ash Gourd":"பூசணிக்காய்","Pumpkin":"மஞ்சள் பூசணி",
  "Tinda":"திண்டா","Sponge Gourd":"நார்ச்சுரை","Long Melon":"தர்பூசணி",
  "Drumstick":"முருங்கைக்காய்","Elephant Yam":"களா கிழங்கு","Yam":"கிழங்கு",
  "Radish":"முள்ளங்கி","Spinach":"கீரை","Methi (Fenugreek)":"வெந்தயக்கீரை",
  "Cucumber":"வெள்ளரி","Amaranthus":"அரைக்கீரை","Coriander":"கொத்தமல்லி",
  "Knol-Kol":"கோல்ரபி","Turnip":"திரிணவு",
  // Fruits
  "Banana":"வாழைப்பழம்","Ram Kela":"வாழைப்பழம்","Mango":"மாம்பழம்",
  "Coconut":"தேங்காய்","Lemon":"எலுமிச்சை","Mousambi (Sweet Lime)":"சாத்துக்குடி",
  "Orange":"ஆரஞ்சு","Apple":"ஆப்பிள்","Guava":"கொய்யா",
  "Papaya":"பப்பாளி","Pomegranate":"மாதுளை","Grapes":"திராட்சை",
  "Pineapple":"அன்னாசி","Watermelon":"தர்பூசணி","Strawberry":"ஸ்ட்ராபெரி",
  "Jack Fruit":"பலாப்பழம்","Litchi":"லிச்சி","Lotus Seed":"தாமரை விதை",
  // Spices & Others
  "Turmeric":"மஞ்சள்","Cardamom":"ஏலக்காய்","Black Pepper":"மிளகு",
  "Tea":"தேயிலை","Coffee":"காபி","Tamarind":"புளி",
  "Sugarcane":"கரும்பு","Cotton":"பருத்தி","Tobacco":"புகையிலை",
  "Maize (Fodder)":"தீவன மக்காச்சோளம்","Kaddi":"கடி",
};

// ─── API ──────────────────────────────────────────────────────────────────────

async function apiFetch(path: string, opts: RequestInit = {}) {
  const res = await fetch(path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error((data as { detail?: string }).detail || JSON.stringify(data));
  return data;
}

async function apiPost(path: string, body: unknown) {
  return apiFetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

// ─── Bilingual recommendation builder ────────────────────────────────────────
// Builds the AI match recommendation text from structured data instead of
// relying on the English string from the backend.

function buildRec(result: Record<string, unknown>, lang: string): string {
  const isTa = lang === "ta";
  const matchType = result.match_type as string;

  if (!result.success) {
    return isTa
      ? "தற்போது இந்த பொருளுக்கு பொருந்தக்கூடியவர் இல்லை."
      : "No matching party found for this product currently.";
  }

  if (matchType === "single") {
    const best = result.best_match as Record<string, unknown>;
    const seller = best.seller as Record<string, unknown>;
    const eff = best.effective_price as number;
    const savings = ((result as Record<string, unknown>).buyer_budget as number ?? 0) - eff;
    const tpk = best.transport_per_kg as number;
    if (isTa) {
      let rec = `சிறந்த பொருத்தம்: ${seller.name} (${seller.city}) — ₹${eff}/கிலோ (போக்குவரத்து உட்பட).`;
      if (tpk > 0) rec += ` போக்குவரத்து செலவு ₹${tpk}/கிலோ.`;
      if (savings > 0) rec += ` உங்கள் பட்ஜெட்டை விட ₹${savings.toFixed(2)}/கிலோ சேமிக்கிறீர்கள்!`;
      return rec;
    }
    let rec = `Best match: ${seller.name} from ${seller.city} — ₹${eff}/kg (including transport).`;
    if (savings > 0) rec += ` Saves ₹${savings.toFixed(2)}/kg vs your budget!`;
    return rec;
  }

  if (matchType === "multi") {
    const combo = result.combination as Record<string, unknown>[];
    const wep = result.weighted_effective_price as number;
    const totalQty = combo.reduce((s, c) => s + (c.allocated_qty as number), 0);
    const names = combo.map(c => (c.seller as Record<string, unknown>).name as string).join(", ");
    if (isTa) {
      return `${combo.length} விற்பவர்களை இணைத்து ${totalQty} கிலோ தேவையை பூர்த்தி செய்தோம். சராசரி விலை: ₹${wep}/கிலோ. விற்பவர்கள்: ${names}.`;
    }
    return `Combined ${combo.length} sellers to meet your ${totalQty} kg requirement. Avg price: ₹${wep}/kg. Sellers: ${names}.`;
  }

  if (matchType === "buyers") {
    const buyers = result.buyers as Record<string, unknown>[];
    const top = buyers[0]?.buyer as Record<string, unknown> | undefined;
    if (isTa) {
      return top
        ? `உங்கள் பொருளுக்கு ${buyers.length} வாங்குபவர்கள் கண்டறியப்பட்டனர். சிறந்த பொருத்தம்: ${top.name} (${top.city}).`
        : `வாங்குபவர்கள் இல்லை.`;
    }
    return top
      ? `Found ${buyers.length} interested buyers. Top match: ${top.name} from ${top.city}.`
      : "No buyers found.";
  }

  return isTa ? "பொருத்தம் இல்லை." : "No match found.";
}

// ─── Voice hook ───────────────────────────────────────────────────────────────

// lang: "en" → recognition in "en-IN", "ta" → recognition in "ta-IN"
function useVoice(onResult: (text: string) => void, lang: string) {
  const recRef = useRef<SpeechRecognition | null>(null);
  const [listening, setListening] = useState(false);
  const start = useCallback(() => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const SRClass = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SRClass) return;
    if (recRef.current) recRef.current.stop();
    const rec = new SRClass();
    rec.lang = lang === "ta" ? "ta-IN" : "en-IN";  // ← dynamic based on UI language
    rec.interimResults = false;
    rec.onresult = (e: SpeechRecognitionEvent) => onResult(e.results[0][0].transcript);
    rec.onend = () => setListening(false);
    recRef.current = rec; setListening(true); rec.start();
  }, [onResult, lang]);
  return { listening, start };
}

// ─── Field helpers ────────────────────────────────────────────────────────────

// VoiceBtn reads lang from context — no prop needed at call-sites
function VoiceBtn({ onResult }: { onResult: (v: string) => void }) {
  const { lang } = useI18n();
  const { listening, start } = useVoice(onResult, lang);
  return (
    <button type="button" onClick={start} title={lang === "ta" ? "குரல் உள்ளீடு" : "Voice input"}
      className={`flex-shrink-0 w-9 h-9 rounded-full flex items-center justify-center transition-all ${listening ? "bg-red-500 text-white animate-pulse" : "bg-green-100 text-green-700 hover:bg-green-200"}`}>
      <Mic size={15} />
    </button>
  );
}

function FieldRow({ label, id, type="text", value, onChange, placeholder, required, min, step, children }:
  { label:string; id:string; type?:string; value:string; onChange:(v:string)=>void; placeholder?:string; required?:boolean; min?:string; step?:string; children?:React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1 mb-3">
      <label className="field-label" htmlFor={id}>{label}</label>
      <div className="flex gap-1.5 items-center">
        <input id={id} type={type} value={value} onChange={e=>onChange(e.target.value)} placeholder={placeholder}
          required={required} min={min} step={step} className="field-input flex-1"/>
        {children}
      </div>
    </div>
  );
}

function SelectField({ label, id, value, onChange, required, children }:
  { label:string; id:string; value:string; onChange:(v:string)=>void; required?:boolean; children:React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1 mb-3">
      <label className="field-label" htmlFor={id}>{label}</label>
      <select id={id} value={value} onChange={e=>onChange(e.target.value)} required={required} className="field-input bg-card">
        {children}
      </select>
    </div>
  );
}

function PriceHintBanner({ hint, lang }: { hint:PriceHint|null; lang:string }) {
  if (!hint) return null;
  return (
    <div className="rounded-xl p-3 mb-3 text-sm" style={{background:"linear-gradient(135deg,hsl(122 39% 95%),hsl(207 86% 95%))",border:"1px solid hsl(122 39% 75%)"}}>
      <div className="font-semibold text-green-800 mb-1">{lang==="ta"?"📊 இன்றைய சந்தை விலை":"📊 Today's Market Price"}</div>
      <div className="text-2xl font-bold text-green-700">₹{hint.modal_price}/kg</div>
      <div className="text-muted-foreground text-xs mt-1">{lang==="ta"?"வீச்சு":"Range"}: ₹{hint.min_price}–₹{hint.max_price}/kg {hint.market!=="Benchmark"&&<span>({hint.market})</span>}</div>
      <div className="text-xs text-green-700 mt-0.5">{lang==="ta"?"💡 பரிந்துரை":"💡 Suggested"}: ₹{hint.suggested_min}–₹{hint.suggested_max}/kg</div>
    </div>
  );
}

function Toast({ msg, onClear }: { msg:string|null; onClear:()=>void }) {
  useEffect(() => { if (!msg) return; const t=setTimeout(onClear,4000); return ()=>clearTimeout(t); }, [msg,onClear]);
  if (!msg) return null;
  return (
    <div className="fixed bottom-24 left-1/2 -translate-x-1/2 z-50 max-w-[340px] w-[90%]">
      <div className="bg-green-700 text-white text-sm rounded-xl px-4 py-3 shadow-lg flex items-start gap-2">
        <span className="flex-1">{msg}</span>
        <button onClick={onClear} className="opacity-70"><X size={14}/></button>
      </div>
    </div>
  );
}

function MatchModal({ result, lang, onClose }: { result:Record<string,unknown>|null; lang:string; onClose:()=>void }) {
  if (!result) return null;
  const isSuccess = result.success;
  const matchType = result.match_type as string;
  const rec = buildRec(result, lang);  // bilingual!
  const govtPrice = result.govt_price as number|null;

  return (
    <div className="fixed inset-0 z-50 bg-black/50 flex items-end justify-center" onClick={e=>{if(e.target===e.currentTarget)onClose();}}>
      <div className="bg-card w-full max-w-[420px] rounded-t-2xl p-5 shadow-2xl max-h-[80vh] overflow-y-auto">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-bold text-base">
            {!isSuccess ? (lang==="ta"?"❌ பொருத்தம் இல்லை":"❌ No Match")
             : matchType==="buyers" ? (lang==="ta"?"🎯 வாங்குபவர் கிடைத்தது":"🎯 Buyers Found")
             : (lang==="ta"?"✅ சிறந்த விற்பவர் கிடைத்தது":"✅ Best Seller Found")}
          </h3>
          <button onClick={onClose} className="w-8 h-8 rounded-full bg-border flex items-center justify-center"><X size={14}/></button>
        </div>

        {!isSuccess && <p className="text-muted-foreground text-sm">{rec}</p>}

        {isSuccess && matchType==="single" && (() => {
          const best = result.best_match as Record<string,unknown>;
          const seller = best.seller as Record<string,unknown>;
          const listedPrice = seller.price as number;
          const transport = best.transport_per_kg as number;
          const effective = best.effective_price as number;
          return (
            <div className="space-y-3">
              <div className="rounded-xl p-3 bg-green-50 border border-green-200">
                <div className="font-semibold text-green-800 text-sm">{seller.name as string}</div>
                <div className="text-xs text-muted-foreground">{seller.city as string}, {seller.state as string}</div>

                {/* Full transparent price breakdown */}
                <div className="mt-2 rounded-lg bg-white/70 border border-green-100 p-2 space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="text-muted-foreground">🏷️ {lang==="ta"?"விற்பனை விலை":"Seller's listed price"}</span>
                    <span className="font-medium">₹{listedPrice}/kg</span>
                  </div>
                  {transport > 0 && (
                    <div className="flex justify-between text-xs">
                      <span className="text-muted-foreground">🚚 {lang==="ta"?"போக்குவரத்து":"Transport"} ({best.distance_km as number} km)</span>
                      <span className="font-medium text-amber-700">+ ₹{transport}/kg</span>
                    </div>
                  )}
                  <div className="flex justify-between text-sm font-bold border-t border-green-200 pt-1 mt-1">
                    <span className="text-green-800">{lang==="ta"?"நீங்கள் செலுத்துவது":"You pay (total)"}</span>
                    <span className="text-green-700">₹{effective}/kg</span>
                  </div>
                </div>

                <div className="mt-1 grid grid-cols-2 gap-1 text-xs text-muted-foreground">
                  <span>📦 {seller.quantity as number} kg {lang==="ta"?"கையிருப்பு":"available"}</span>
                  <span>⭐ {best.fairness_score as number}/100 {lang==="ta"?"நியாயம்":"fairness"}</span>
                </div>
                {govtPrice && <div className="text-xs text-green-700 mt-1">📊 {lang==="ta"?"அரசு விலை":"Govt price"}: ₹{govtPrice}/kg</div>}
              </div>
              <p className="text-xs text-muted-foreground bg-muted rounded-xl p-3">{rec}</p>
              <a href={`tel:${seller.phone as string}`} className="btn-primary flex items-center justify-center gap-2 no-underline text-white">
                <Phone size={16}/> {lang==="ta"?"📞 அழைக்கவும்":"📞 Call"}: {seller.phone as string}
              </a>
            </div>
          );
        })()}

        {isSuccess && matchType==="multi" && (() => {
          const combo = result.combination as Record<string,unknown>[];
          return (
            <div className="space-y-3">
              <div className="rounded-xl p-3 bg-blue-50 border border-blue-200">
                <div className="font-semibold text-blue-800 text-sm mb-1">{lang==="ta"?`${combo.length} விற்பவர்கள்`:`${combo.length} Sellers combined`}</div>
                <div className="text-xl font-bold text-blue-700">₹{result.weighted_effective_price as number}/kg avg</div>
              </div>
              {combo.map((c,i) => {
                const s = c.seller as Record<string,unknown>;
                return (
                  <div key={i} className="rounded-xl p-3 bg-card border border-border">
                    <div className="flex justify-between items-start">
                      <div><div className="font-medium text-sm">{s.name as string}</div><div className="text-xs text-muted-foreground">{s.city as string}</div></div>
                      <div className="text-right text-sm"><div className="font-semibold text-green-700">₹{c.effective_price as number}/kg</div><div className="text-xs text-muted-foreground">{c.allocated_qty as number} kg</div></div>
                    </div>
                    <a href={`tel:${s.phone as string}`} className="mt-2 flex items-center gap-1 text-xs text-primary no-underline"><Phone size={12}/> {s.phone as string}</a>
                  </div>
                );
              })}
              <p className="text-xs text-muted-foreground bg-muted rounded-xl p-3">{rec}</p>
            </div>
          );
        })()}

        {isSuccess && matchType==="buyers" && (() => {
          const bbuyers = result.buyers as Record<string,unknown>[];
          // seller_price is now always injected by findBuyers(sid, sellerPrice)
          const sellerListedPrice = result.seller_price as number | undefined;
          return (
            <div className="space-y-3">
              {/* ── Fixed info: shown ONCE at top, not per-buyer ── */}
              {sellerListedPrice != null && (
                <div className="rounded-xl p-3 bg-green-50 border border-green-200">
                  <div className="text-xs text-green-700 font-medium mb-0.5">
                    {lang==="ta" ? "உங்கள் நிர்ணயித்த விலை (அனைத்து வாங்குபவர்களுக்கும் ஒரே விலை)" : "Your fixed listed price — same for all buyers"}
                  </div>
                  <div className="text-2xl font-bold text-green-800">₹{sellerListedPrice}/kg</div>
                  <div className="text-xs text-muted-foreground mt-0.5">
                    {lang==="ta"
                      ? "கீழே உள்ள வாங்குபவர்களுக்கு போக்குவரத்து செலவு மட்டும் மாறுபடும்"
                      : "Transport cost below varies per buyer based on their distance from you"}
                  </div>
                </div>
              )}

              {/* ── Per-buyer cards — shows only what's DIFFERENT per buyer ── */}
              {bbuyers.map((b,i) => {
                const buyer = b.buyer as Record<string,unknown>;
                const buyerBudget = buyer.budget as number;
                const transportEst = b.transport_per_kg as number | undefined;
                // Effective cost buyer pays = your listed price + transport
                const effectiveBuyerCost = transportEst != null && sellerListedPrice != null
                  ? +(sellerListedPrice + transportEst).toFixed(2)
                  : undefined;
                const surplus = sellerListedPrice != null ? +(buyerBudget - sellerListedPrice).toFixed(2) : undefined;
                return (
                  <div key={i} className="rounded-xl p-3 bg-card border border-border">
                    <div className="flex justify-between items-start">
                      <div>
                        <div className="font-medium text-sm">{buyer.name as string}</div>
                        <div className="text-xs text-muted-foreground">{buyer.city as string}, {buyer.state as string}</div>
                        <div className="text-xs mt-0.5 text-muted-foreground">
                          {lang==="ta" ? "தேவை" : "Needs"}: <span className="font-medium text-foreground">{buyer.required_quantity as number} kg</span>
                          {" · "}{lang==="ta" ? "பட்ஜெட்" : "Budget"}: <span className="font-medium text-foreground">₹{buyerBudget}/kg</span>
                        </div>
                      </div>
                      <div className={`text-xs px-2 py-1 rounded-full font-medium ${b.budget_ok?"bg-green-100 text-green-700":"bg-amber-100 text-amber-700"}`}>
                        {b.budget_ok?(lang==="ta"?"✓ ஏற்புடையது":"✓ OK"):(lang==="ta"?"⚠ குறைவு":"⚠ Tight")}
                      </div>
                    </div>

                    {/* Per-buyer unique data only */}
                    <div className="mt-2 rounded-lg bg-muted/50 border border-border p-2 space-y-1">
                      {transportEst != null && (
                        <div className="flex justify-between text-xs">
                          <span className="text-muted-foreground">🚚 {lang==="ta" ? "போக்குவரத்து (தூரம் அடிப்படை)" : "Transport (distance-based)"}</span>
                          <span className="font-medium text-amber-700">₹{transportEst}/kg</span>
                        </div>
                      )}
                      {effectiveBuyerCost != null && (
                        <div className="flex justify-between text-xs font-medium">
                          <span className="text-muted-foreground">🧾 {lang==="ta" ? "வாங்குபவர் செலுத்துவது (₹{sellerListedPrice} + போக்குவரத்து)" : `Buyer pays (₹${sellerListedPrice} + transport)`}</span>
                          <span className="text-blue-700">₹{effectiveBuyerCost}/kg</span>
                        </div>
                      )}
                      {surplus != null && (
                        <div className={`flex justify-between text-xs border-t border-border pt-1 ${surplus >= 0 ? "text-green-700" : "text-red-600"}`}>
                          <span>{surplus >= 0 ? (lang==="ta" ? "💚 பட்ஜெட் உபரி" : "💚 Budget surplus") : (lang==="ta" ? "🔴 பட்ஜெட் பற்றாக்குறை" : "🔴 Budget shortfall")}</span>
                          <span className="font-semibold">{surplus >= 0 ? "+" : ""}₹{surplus}/kg</span>
                        </div>
                      )}
                    </div>

                    <a href={`tel:${buyer.phone as string}`} className="mt-2 flex items-center gap-1 text-xs text-primary no-underline"><Phone size={12}/> {buyer.phone as string}</a>
                  </div>
                );
              })}
              <p className="text-xs text-muted-foreground bg-muted rounded-xl p-3">{rec}</p>
            </div>
          );
        })()}

      </div>
    </div>
  );
}

// ─── SellerCard — shows AI market price hint alongside listed price ───────────
function SellerCard({ s, lang, lang_ta, sellerMatchBusy, findBuyers, t }: {
  s: Seller; lang: string; lang_ta: boolean;
  sellerMatchBusy: number | null;
  findBuyers: (id: number, price: number) => void;
  t: (k: string) => string;
}) {
  const [hint, setHint] = useState<PriceHint | null>(null);

  useEffect(() => {
    if (!s.product) return;
    apiFetch(`/api/price-hint?product=${encodeURIComponent(s.product)}&state=${encodeURIComponent(s.state || "Tamil Nadu")}&district=${encodeURIComponent(s.district || "")}`)
      .then((data: PriceHint) => setHint(data))
      .catch(() => {});
  }, [s.product, s.state, s.district]);

  return (
    <div className="bg-card border border-border rounded-2xl p-3">
      <div className="flex justify-between items-start">
        <div>
          <div className="font-semibold text-sm">{s.name}</div>
          <div className="text-xs text-muted-foreground">{s.city}, {s.state}</div>
          <div className="mt-1 text-xs flex gap-2 flex-wrap">
            <span className="bg-green-100 text-green-800 rounded-full px-2 py-0.5">
              {PRODUCT_EMOJI[s.product] || "🌿"} {lang_ta ? (PRODUCT_TAMIL[s.product] || s.product) : s.product}
            </span>
            <span className="bg-muted rounded-full px-2 py-0.5">{s.quantity} kg</span>
            <span className="bg-blue-100 text-blue-700 rounded-full px-2 py-0.5">₹{s.price}/kg</span>
          </div>
        </div>
        <div className={`text-[10px] px-2 py-1 rounded-full ${s.match_status === "fresh" ? "bg-green-100 text-green-700" : s.match_status === "stale" ? "bg-amber-100 text-amber-700" : "bg-muted text-muted-foreground"}`}>
          {s.match_status === "fresh" ? "✓" : s.match_status === "stale" ? "~" : "?"}
        </div>
      </div>
      {/* AI Market Price Hint */}
      {hint && (
        <div className="mt-2 rounded-lg px-3 py-2 text-xs" style={{ background: "linear-gradient(135deg,hsl(122 39% 95%),hsl(207 86% 95%))", border: "1px solid hsl(122 39% 80%)" }}>
          <span className="font-semibold text-green-800">{lang_ta ? "📊 இன்றைய சந்தை விலை" : "📊 AI Market Price"}: </span>
          <span className="font-bold text-green-700">₹{hint.modal_price}/kg</span>
          <span className="text-muted-foreground ml-1">({lang_ta ? "வீச்சு" : "Range"}: ₹{hint.min_price}–₹{hint.max_price})</span>
        </div>
      )}
      <div className="mt-3 grid grid-cols-2 gap-2">
        <a href={`tel:${s.phone}`} className="flex items-center justify-center gap-1 text-xs border border-border rounded-xl py-2 text-primary no-underline"><Phone size={13} /> {s.phone}</a>
        <button onClick={() => findBuyers(s.id, s.price)} disabled={sellerMatchBusy === s.id} className="flex items-center justify-center gap-1 text-xs bg-primary text-primary-foreground rounded-xl py-2">
          {sellerMatchBusy === s.id ? <span className="animate-spin">⏳</span> : t("btnFindBuyers")}
        </button>
      </div>
    </div>
  );
}

// ─── Main Component ───────────────────────────────────────────────────────────

export default function Marketplace() {
  const navigate = useNavigate();
  const { t, lang } = useI18n();

  const [screen, setScreen] = useState<Screen>("landing");
  const [tab, setTab] = useState<Tab>("register");
  const [stats, setStats] = useState({ sellers:0, buyers:0, matches:0 });
  const [products, setProducts] = useState<string[]>([]);
  const [toast, setToast] = useState<string|null>(null);
  const [matchResult, setMatchResult] = useState<Record<string,unknown>|null>(null);

  const [sNameErr,setSNameErr]=useState(""); const [bNameErr,setBNameErr]=useState("");

  // Seller form
  const [sName,setSName]=useState(""); const [sPhone,setSPhone]=useState("");
  const [sProduct,setSProduct]=useState(""); const [sQty,setSQty]=useState("");
  const [sPrice,setSPrice]=useState(""); const [sState,setSState]=useState("");
  const [sDistrict,setSDistrict]=useState(""); const [sCity,setSCity]=useState("");
  const [sVillage,setSVillage]=useState(""); const [sNote,setSNote]=useState("");
  const [sPriceHint,setSPriceHint]=useState<PriceHint|null>(null);
  const [sLocStatus,setSLocStatus]=useState(""); const [sBusy,setSBusy]=useState(false);
  const [sellers,setSellers]=useState<Seller[]>([]);
  const [sellerSearch,setSellerSearch]=useState("");
  const [sellerLoading,setSellerLoading]=useState(false);
  const [sellerMatchBusy,setSellerMatchBusy]=useState<number|null>(null);

  // Buyer form
  const [bName,setBName]=useState(""); const [bPhone,setBPhone]=useState("");
  const [bProduct,setBProduct]=useState(""); const [bQty,setBQty]=useState("");
  const [bBudget,setBBudget]=useState(""); const [bState,setBState]=useState("");
  const [bDistrict,setBDistrict]=useState(""); const [bCity,setBCity]=useState("");
  const [bVillage,setBVillage]=useState(""); const [bNote,setBNote]=useState("");
  const [bPriceHint,setBPriceHint]=useState<PriceHint|null>(null);
  const [bLocStatus,setBLocStatus]=useState(""); const [bBusy,setBBusy]=useState(false);
  const [buyers,setBuyers]=useState<Buyer[]>([]);
  const [buyerSearch,setBuyerSearch]=useState("");
  const [buyerLoading,setBuyerLoading]=useState(false);
  const [buyerMatchBusy,setBuyerMatchBusy]=useState<number|null>(null);

  useEffect(()=>{ apiFetch("/api/products").then((ps:string[])=>setProducts(ps)).catch(()=>setProducts(Object.keys(PRODUCT_EMOJI))); },[]);

  useEffect(()=>{
    if (screen!=="landing") return;
    Promise.all([apiFetch("/api/sellers"),apiFetch("/api/buyers"),apiFetch("/api/match-history")])
      .then(([s,b,m])=>setStats({sellers:(s as Seller[]).length,buyers:(b as Buyer[]).length,matches:(m as unknown[]).length}))
      .catch(()=>{});
  },[screen]);

  const fetchPriceHint = useCallback(async (prefix:"s"|"b")=>{
    const product=prefix==="s"?sProduct:bProduct;
    const state=prefix==="s"?sState:bState;
    const district=prefix==="s"?sDistrict:bDistrict;
    if (!product) return;
    try {
      const data:PriceHint = await apiFetch(`/api/price-hint?product=${encodeURIComponent(product)}&state=${encodeURIComponent(state||"Tamil Nadu")}&district=${encodeURIComponent(district||"")}`);
      if (prefix==="s") setSPriceHint(data); else setBPriceHint(data);
    } catch { /* ignore */ }
  },[sProduct,bProduct,sState,bState,sDistrict,bDistrict]);

  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(()=>{ fetchPriceHint("s"); },[sProduct,sState,sDistrict]);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(()=>{ fetchPriceHint("b"); },[bProduct,bState,bDistrict]);

  const detectLocation = useCallback((prefix:"s"|"b")=>{
    if (!navigator.geolocation) return;
    const setStatus=prefix==="s"?setSLocStatus:setBLocStatus;
    setStatus(t("locDetecting"));
    navigator.geolocation.getCurrentPosition(async pos=>{
      try {
        const data=await apiFetch(`/api/reverse-geocode?lat=${pos.coords.latitude}&lon=${pos.coords.longitude}&lang=${lang}`);
        if (data.success) {
          if (prefix==="s") {
            if(data.state&&STATES_DISTRICTS[data.state])setSState(data.state);
            setSDistrict(data.district||""); setSCity(data.city||"");
            if(data.neighbourhood)setSVillage(data.neighbourhood);
            setStatus(`✅ ${data.city||""}${data.district?", "+data.district:""}`);
          } else {
            if(data.state&&STATES_DISTRICTS[data.state])setBState(data.state);
            setBDistrict(data.district||""); setBCity(data.city||"");
            if(data.neighbourhood)setBVillage(data.neighbourhood);
            setStatus(`✅ ${data.city||""}${data.district?", "+data.district:""}`);
          }
        } else setStatus(t("locError"));
      } catch { setStatus(t("locError")); }
    }, ()=>{ (prefix==="s"?setSLocStatus:setBLocStatus)(t("locDenied")); }, {enableHighAccuracy:true,timeout:10000});
  },[t, lang]);

  const loadSellers=useCallback(async(langParam?:string)=>{
    setSellerLoading(true);
    try{
      const l=langParam||lang;
      setSellers(await apiFetch(`/api/sellers?lang=${l}`));
    }catch{}
    setSellerLoading(false);
  },[lang]);
  const loadBuyers=useCallback(async()=>{ setBuyerLoading(true); try{setBuyers(await apiFetch("/api/buyers"));}catch{} setBuyerLoading(false); },[]);

  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(()=>{ if(tab==="existing"&&screen==="seller")loadSellers(); },[tab,screen]);
  // Reload sellers when language switches (so lang-filtered list updates)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(()=>{ if(tab==="existing"&&screen==="seller")loadSellers(lang); },[lang]);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(()=>{ if(tab==="existing"&&screen==="buyer")loadBuyers(); },[tab,screen]);

  const goToScreen=(s:Screen)=>{ setScreen(s); setTab("register"); };

  const submitSeller=async(e:React.FormEvent)=>{
    e.preventDefault();
    const nameErr=validateName(sName,lang);
    if(nameErr){setSNameErr(nameErr);return;}
    setSBusy(true);
    try {
      const res=await apiPost("/api/sellers",{name:sName,phone:sPhone,product:sProduct,quantity:parseFloat(sQty),price:parseFloat(sPrice),city:sCity,district:sDistrict,state:sState,village:sVillage||null,seller_language:lang});
      setToast(res.message);
      setSName("");setSPhone("");setSProduct("");setSQty("");setSPrice("");setSState("");setSDistrict("");setSCity("");setSVillage("");setSNote("");setSPriceHint(null);setSNameErr("");
      setTimeout(()=>{ setTab("existing"); loadSellers(); },1500);
    } catch(err){ setToast(`❌ ${(err as Error).message}`); }
    setSBusy(false);
  };

  const submitBuyer=async(e:React.FormEvent)=>{
    e.preventDefault();
    const nameErr=validateName(bName,lang);
    if(nameErr){setBNameErr(nameErr);return;}
    setBBusy(true);
    try {
      const res=await apiPost("/api/buyers",{name:bName,phone:bPhone,product:bProduct,required_quantity:parseFloat(bQty),budget:parseFloat(bBudget),city:bCity,district:bDistrict,state:bState});
      setToast(res.message);
      setBName("");setBPhone("");setBProduct("");setBQty("");setBBudget("");setBState("");setBDistrict("");setBCity("");setBVillage("");setBNote("");setBPriceHint(null);setBNameErr("");
      setTimeout(()=>{ setTab("existing"); loadBuyers(); },1500);
    } catch(err){ setToast(`❌ ${(err as Error).message}`); }
    setBBusy(false);
  };

  const findBuyers=async(sid:number, sellerPrice?:number)=>{
    setSellerMatchBusy(sid);
    try {
      const r=await apiFetch(`/api/sellers/${sid}/match`);
      // Inject seller's own listed price so the modal can show correct "You receive" value
      setMatchResult({...r, match_type:r.success?"buyers":"none", seller_price: sellerPrice});
    }
    catch{ setToast("❌ Match failed."); }
    setSellerMatchBusy(null);
  };

  const findSellers=async(bid:number)=>{
    setBuyerMatchBusy(bid);
    try { setMatchResult(await apiFetch(`/api/buyers/${bid}/match`)); }
    catch{ setToast("❌ Match failed."); }
    setBuyerMatchBusy(null);
  };

  const productLabel=(p:string)=>`${PRODUCT_EMOJI[p]||"🌿"} ${lang==="ta"?(PRODUCT_TAMIL[p]||p):p}`;
  // Helper: display name for a state (Tamil or English)
  const stateLabel=(s:string)=>lang==="ta"?(STATE_NAME_TA[s]||s):s;
  // Helper: display name for a district (Tamil or English)
  const districtLabel_=(d:string)=>lang==="ta"?(DISTRICT_NAME_TA[d]||d):d;
  const sDistricts=STATES_DISTRICTS[sState]||[];
  const bDistricts=STATES_DISTRICTS[bState]||[];
  const filteredSellers=sellers.filter(s=>!sellerSearch||`${s.name} ${s.product} ${s.city}`.toLowerCase().includes(sellerSearch.toLowerCase()));
  const filteredBuyers=buyers.filter(b=>!buyerSearch||`${b.name} ${b.product} ${b.city}`.toLowerCase().includes(buyerSearch.toLowerCase()));

  return (
    <PhoneShell statusDark>
      {/* Header */}
      <header className="app-header">
        <button onClick={()=>screen==="landing"?navigate("/home"):setScreen("landing")} className="flex items-center gap-1 text-primary-foreground/80 hover:text-primary-foreground transition">
          <ChevronLeft size={20}/>
          <span className="text-sm">{screen==="landing"?(lang==="ta"?"முகப்பு":"Home"):(lang==="ta"?"பின்செல்":"Back")}</span>
        </button>
        <div className="flex items-center gap-2">
          <ShoppingCart size={20}/>
          <span className="font-bold text-base">{screen==="seller"?t("sellerPortal"):screen==="buyer"?t("buyerPortal"):t("market")}</span>
        </div>
        {/* spacer balances back button; lang toggle sits in PhoneShell absolutely */}
        <div style={{width:72}}/>
      </header>

      <div className="flex-1 overflow-y-auto">

        {/* ══ LANDING ══ */}
        {screen==="landing" && (
          <div className="flex flex-col">
            {/* Hero — full dark background, clean & minimal */}
            <div
              className="px-6 pt-16 pb-20 text-center"
              style={{background:"#000"}}
            >
              <div className="inline-flex items-center gap-2 bg-white/10 text-white/80 text-xs font-semibold rounded-full px-3 py-1 mb-5">
                {t("mktHeroBadge")}
              </div>
              <h1 className="text-white text-3xl font-extrabold leading-tight tracking-tight">
                {t("mktHeroTitle1")}{" "}
                <span className="text-green-400">{t("mktHeroTitle2")}</span>
              </h1>
              <p className="text-white/50 text-xs mt-3 max-w-[260px] mx-auto leading-relaxed">
                {t("mktHeroSub")}
              </p>
            </div>

            {/* Role cards overlap the dark section */}
            <div className="mx-3 -mt-8 bg-card rounded-2xl shadow-xl p-3 space-y-3">
              <button
                onClick={()=>goToScreen("seller")}
                className="w-full flex items-center gap-4 rounded-2xl p-4 text-left transition-all hover:opacity-90 active:scale-[0.98]"
                style={{background:"linear-gradient(135deg,hsl(123 46% 34%),hsl(123 46% 24%))"}}
              >
                <div className="w-12 h-12 rounded-xl bg-white/15 flex items-center justify-center flex-shrink-0">
                  <Wheat size={24} className="text-white"/>
                </div>
                <div className="flex-1 min-w-0">
                  <div className="font-bold text-base text-white">{t("iAmFarmer")}</div>
                  <div className="text-white/70 text-xs mt-0.5">{t("sellMyCrop")}</div>
                </div>
                <span className="text-white/50 text-2xl">›</span>
              </button>

              <button
                onClick={()=>goToScreen("buyer")}
                className="w-full flex items-center gap-4 rounded-2xl p-4 text-left transition-all hover:opacity-90 active:scale-[0.98]"
                style={{background:"linear-gradient(135deg,hsl(207 86% 45%),hsl(207 86% 28%))"}}
              >
                <div className="w-12 h-12 rounded-xl bg-white/15 flex items-center justify-center flex-shrink-0">
                  <ShoppingCart size={24} className="text-white"/>
                </div>
                <div className="flex-1 min-w-0">
                  <div className="font-bold text-base text-white">{t("iAmBuyer")}</div>
                  <div className="text-white/70 text-xs mt-0.5">{t("wantToBuy")}</div>
                </div>
                <span className="text-white/50 text-2xl">›</span>
              </button>
            </div>
          </div>
        )}

        {/* ══ SELLER ══ */}
        {screen==="seller" && (
          <div className="pb-6">
            <div className="flex border-b border-border sticky top-0 bg-card z-10">
              {(["register","existing"] as Tab[]).map(tb=>(
                <button key={tb} onClick={()=>setTab(tb)} className={`flex-1 py-3 text-sm font-medium transition ${tab===tb?"text-primary border-b-2 border-primary":"text-muted-foreground"}`}>
                  {tb==="register"?`➕ ${t("newReg")}`:`📋 ${t("viewExisting")}`}
                </button>
              ))}
            </div>
            {tab==="register" && (
              <div className="screen-pad pt-4">
                <div className="bg-green-50 border border-green-200 rounded-2xl p-4 mb-4">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-full bg-green-100 flex items-center justify-center text-xl">👨‍🌾</div>
                    <div><div className="font-bold text-sm text-green-800">{t("registerSeller")}</div><div className="text-xs text-muted-foreground">{t("sellerRegSub")}</div></div>
                  </div>
                </div>
                <form onSubmit={submitSeller}>
                  <div className="flex flex-col gap-1 mb-3">
                    <label className="field-label" htmlFor="s_name">{t("lblName")}</label>
                    <div className="flex gap-1.5 items-center">
                      <input
                        id="s_name"
                        type="text"
                        value={sName}
                        onChange={e=>{setSName(e.target.value);if(sNameErr)setSNameErr(validateName(e.target.value,lang));}}
                        onBlur={e=>setSNameErr(validateName(e.target.value,lang))}
                        placeholder={lang==="ta"?"எ.கா. ரவி குமார்":"e.g. Ravi Kumar"}
                        required
                        className={`field-input flex-1${sNameErr?" border-red-400 focus:ring-red-400":""}`}
                      />
                      <VoiceBtn onResult={v=>{setSName(v);setSNameErr(validateName(v,lang));}}/>
                    </div>
                    {sNameErr&&<p className="text-xs text-red-500 mt-0.5">{sNameErr}</p>}
                  </div>
                  <FieldRow label={t("lblPhone")} id="s_phone" type="tel" value={sPhone} onChange={setSPhone} placeholder="9876543210" required><VoiceBtn onResult={setSPhone}/></FieldRow>
                  <SelectField label={t("lblCrop")} id="s_product" value={sProduct} onChange={setSProduct} required>
                    <option value="">{t("selectCrop")}</option>
                    {products.map(p=><option key={p} value={p}>{productLabel(p)}</option>)}
                  </SelectField>
                  <PriceHintBanner hint={sPriceHint} lang={lang}/>
                  <div className="grid grid-cols-2 gap-3">
                    <FieldRow label={t("lblQty")} id="s_qty" type="number" value={sQty} onChange={setSQty} placeholder="500" min="1" required><VoiceBtn onResult={setSQty}/></FieldRow>
                    <FieldRow label={t("lblPrice")} id="s_price" type="number" value={sPrice} onChange={setSPrice} placeholder={lang==="ta"?"₹/கிலோ":"₹/kg"} min="0" step="0.01" required><VoiceBtn onResult={setSPrice}/></FieldRow>
                  </div>
                  <div className="mb-3">
                    <div className="flex items-center justify-between mb-2">
                      <span className="field-label">📍 {lang==="ta"?"இடம்":"Location"}</span>
                      <button type="button" onClick={()=>detectLocation("s")} className="flex items-center gap-1 text-xs text-primary bg-green-50 border border-green-200 rounded-lg px-2 py-1"><MapPin size={11}/> GPS</button>
                    </div>
                    {sLocStatus&&<p className="text-xs text-muted-foreground mb-2">{sLocStatus}</p>}
                    <div className="grid grid-cols-2 gap-3">
                      <SelectField label={t("lblState")} id="s_state" value={sState} onChange={v=>{setSState(v);setSDistrict("");}} required>
                        <option value="">{t("selectState")}</option>
                        {Object.keys(STATES_DISTRICTS).sort().map(s=><option key={s} value={s}>{stateLabel(s)}</option>)}
                      </SelectField>
                      <SelectField label={t("lblDistrict")} id="s_district" value={sDistrict} onChange={setSDistrict} required>
                        <option value="">{sState?t("selectDistrict"):t("selectStatefirst")}</option>
                        {sDistricts.map(d=><option key={d} value={d}>{districtLabel_(d)}</option>)}
                      </SelectField>
                    </div>
                    <div className="grid grid-cols-2 gap-3">
                      <FieldRow label={t("lblCity")} id="s_city" value={sCity} onChange={setSCity} placeholder={lang==="ta"?"நகர்":"City"} required><VoiceBtn onResult={setSCity}/></FieldRow>
                      <FieldRow label={t("lblVillage")} id="s_village" value={sVillage} onChange={setSVillage} placeholder={lang==="ta"?"கிராமம்":"Village"}><VoiceBtn onResult={setSVillage}/></FieldRow>
                    </div>
                    <FieldRow label={t("lblNote")} id="s_note" value={sNote} onChange={setSNote} placeholder={lang==="ta"?"தரம், அறுவடை தேதி...":"Quality, harvest date..."}><VoiceBtn onResult={setSNote}/></FieldRow>
                  </div>
                  <button type="submit" disabled={sBusy} className="btn-primary mt-2">
                    {sBusy?(lang==="ta"?"பதிவு செய்கிறது…":"Registering…"):t("btnRegSeller")}
                  </button>
                </form>
              </div>
            )}
            {tab==="existing" && (
              <div className="screen-pad pt-4">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="font-semibold text-sm">{t("existingSellers")}</h2>
                  <button onClick={loadSellers} className="flex items-center gap-1 text-xs text-primary"><RefreshCw size={13} className={sellerLoading?"animate-spin":""}/> {t("btnRefresh")}</button>
                </div>
                <input type="text" value={sellerSearch} onChange={e=>setSellerSearch(e.target.value)} placeholder={t("searchByName")} className="field-input mb-3"/>
                {sellerLoading ? <div className="text-center py-8 text-muted-foreground text-sm">⏳</div>
                : filteredSellers.length===0 ? <div className="text-center py-10 text-muted-foreground"><div className="text-4xl mb-2">📦</div><p className="text-sm">{t("noSellers")}</p></div>
                : (
                  <div className="space-y-3">
                    {filteredSellers.map(s=>(
                      <SellerCard key={s.id} s={s} lang={lang} lang_ta={lang==="ta"} sellerMatchBusy={sellerMatchBusy} findBuyers={findBuyers} t={t}/>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* ══ BUYER ══ */}
        {screen==="buyer" && (
          <div className="pb-6">
            <div className="flex border-b border-border sticky top-0 bg-card z-10">
              {(["register","existing"] as Tab[]).map(tb=>(
                <button key={tb} onClick={()=>setTab(tb)} className={`flex-1 py-3 text-sm font-medium transition ${tab===tb?"text-blue-600 border-b-2 border-blue-600":"text-muted-foreground"}`}>
                  {tb==="register"?`➕ ${t("newReg")}`:`📋 ${t("viewExisting")}`}
                </button>
              ))}
            </div>
            {tab==="register" && (
              <div className="screen-pad pt-4">
                <div className="bg-blue-50 border border-blue-200 rounded-2xl p-4 mb-4">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-full bg-blue-100 flex items-center justify-center text-xl">🛒</div>
                    <div><div className="font-bold text-sm text-blue-800">{t("registerBuyer")}</div><div className="text-xs text-muted-foreground">{t("buyerRegSub")}</div></div>
                  </div>
                </div>
                <form onSubmit={submitBuyer}>
                  <div className="flex flex-col gap-1 mb-3">
                    <label className="field-label" htmlFor="b_name">{t("lblName")}</label>
                    <div className="flex gap-1.5 items-center">
                      <input
                        id="b_name"
                        type="text"
                        value={bName}
                        onChange={e=>{setBName(e.target.value);if(bNameErr)setBNameErr(validateName(e.target.value,lang));}}
                        onBlur={e=>setBNameErr(validateName(e.target.value,lang))}
                        placeholder={lang==="ta"?"எ.கா. ஆனந்த் ராஜ்":"e.g. Anand Raj"}
                        required
                        className={`field-input flex-1${bNameErr?" border-red-400 focus:ring-red-400":""}`}
                      />
                      <VoiceBtn onResult={v=>{setBName(v);setBNameErr(validateName(v,lang));}}/>
                    </div>
                    {bNameErr&&<p className="text-xs text-red-500 mt-0.5">{bNameErr}</p>}
                  </div>
                  <FieldRow label={t("lblPhone")} id="b_phone" type="tel" value={bPhone} onChange={setBPhone} placeholder="9876543210" required><VoiceBtn onResult={setBPhone}/></FieldRow>
                  <SelectField label={t("lblCropNeed")} id="b_product" value={bProduct} onChange={setBProduct} required>
                    <option value="">{t("selectCrop")}</option>
                    {products.map(p=><option key={p} value={p}>{productLabel(p)}</option>)}
                  </SelectField>
                  <PriceHintBanner hint={bPriceHint} lang={lang}/>
                  <div className="grid grid-cols-2 gap-3">
                    <FieldRow label={t("lblQtyNeed")} id="b_qty" type="number" value={bQty} onChange={setBQty} placeholder="1000" min="1" required><VoiceBtn onResult={setBQty}/></FieldRow>
                    <FieldRow label={t("lblBudget")} id="b_budget" type="number" value={bBudget} onChange={setBBudget} placeholder={lang==="ta"?"₹/கிலோ":"₹/kg"} min="0" step="0.01" required><VoiceBtn onResult={setBBudget}/></FieldRow>
                  </div>
                  <div className="mb-3">
                    <div className="flex items-center justify-between mb-2">
                      <span className="field-label">📍 {lang==="ta"?"இடம்":"Location"}</span>
                      <button type="button" onClick={()=>detectLocation("b")} className="flex items-center gap-1 text-xs text-blue-600 bg-blue-50 border border-blue-200 rounded-lg px-2 py-1"><MapPin size={11}/> GPS</button>
                    </div>
                    {bLocStatus&&<p className="text-xs text-muted-foreground mb-2">{bLocStatus}</p>}
                    <div className="grid grid-cols-2 gap-3">
                      <SelectField label={t("lblState")} id="b_state" value={bState} onChange={v=>{setBState(v);setBDistrict("");}} required>
                        <option value="">{t("selectState")}</option>
                        {Object.keys(STATES_DISTRICTS).sort().map(s=><option key={s} value={s}>{stateLabel(s)}</option>)}
                      </SelectField>
                      <SelectField label={t("lblDistrict")} id="b_district" value={bDistrict} onChange={setBDistrict} required>
                        <option value="">{bState?t("selectDistrict"):t("selectStatefirst")}</option>
                        {bDistricts.map(d=><option key={d} value={d}>{districtLabel_(d)}</option>)}
                      </SelectField>
                    </div>
                    <div className="grid grid-cols-2 gap-3">
                      <FieldRow label={t("lblCity")} id="b_city" value={bCity} onChange={setBCity} placeholder={lang==="ta"?"நகர்":"City"} required><VoiceBtn onResult={setBCity}/></FieldRow>
                      <FieldRow label={t("lblVillage")} id="b_village" value={bVillage} onChange={setBVillage} placeholder={lang==="ta"?"கிராமம்":"Village"}><VoiceBtn onResult={setBVillage}/></FieldRow>
                    </div>
                    <FieldRow label={t("lblNote")} id="b_note" value={bNote} onChange={setBNote} placeholder={lang==="ta"?"விரைவில் தேவை, பண்ணை பயன்...":"Urgent, farm use..."}><VoiceBtn onResult={setBNote}/></FieldRow>
                  </div>
                  <button type="submit" disabled={bBusy} className="btn-primary mt-2" style={{background:"hsl(207 86% 40%)"}}>
                    {bBusy?(lang==="ta"?"பதிவு செய்கிறது…":"Registering…"):t("btnRegBuyer")}
                  </button>
                </form>
              </div>
            )}
            {tab==="existing" && (
              <div className="screen-pad pt-4">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="font-semibold text-sm">{t("existingBuyers")}</h2>
                  <button onClick={loadBuyers} className="flex items-center gap-1 text-xs text-blue-600"><RefreshCw size={13} className={buyerLoading?"animate-spin":""}/> {t("btnRefresh")}</button>
                </div>
                <input type="text" value={buyerSearch} onChange={e=>setBuyerSearch(e.target.value)} placeholder={t("searchByName")} className="field-input mb-3"/>
                {buyerLoading ? <div className="text-center py-8 text-muted-foreground text-sm">⏳</div>
                : filteredBuyers.length===0 ? <div className="text-center py-10 text-muted-foreground"><div className="text-4xl mb-2">🛒</div><p className="text-sm">{t("noBuyers")}</p></div>
                : (
                  <div className="space-y-3">
                    {filteredBuyers.map(b=>(
                      <div key={b.id} className="bg-card border border-border rounded-2xl p-3">
                        <div className="flex justify-between items-start">
                          <div>
                            <div className="font-semibold text-sm">{b.name}</div>
                            <div className="text-xs text-muted-foreground">{b.city}, {b.state}</div>
                            <div className="mt-1 text-xs flex gap-2 flex-wrap">
                              <span className="bg-blue-100 text-blue-800 rounded-full px-2 py-0.5">{PRODUCT_EMOJI[b.product]||"🌿"} {lang==="ta"?(PRODUCT_TAMIL[b.product]||b.product):b.product}</span>
                              <span className="bg-muted rounded-full px-2 py-0.5">{b.required_quantity} kg</span>
                              <span className="bg-amber-100 text-amber-700 rounded-full px-2 py-0.5">₹{b.budget}/kg</span>
                            </div>
                          </div>
                          <div className={`text-[10px] px-2 py-1 rounded-full ${b.match_status==="fresh"?"bg-green-100 text-green-700":b.match_status==="stale"?"bg-amber-100 text-amber-700":"bg-muted text-muted-foreground"}`}>
                            {b.match_status==="fresh"?"✓":b.match_status==="stale"?"~":"?"}
                          </div>
                        </div>
                        <div className="mt-3 grid grid-cols-2 gap-2">
                          <a href={`tel:${b.phone}`} className="flex items-center justify-center gap-1 text-xs border border-border rounded-xl py-2 text-blue-600 no-underline"><Phone size={13}/> {b.phone}</a>
                          <button onClick={()=>findSellers(b.id)} disabled={buyerMatchBusy===b.id} className="flex items-center justify-center gap-1 text-xs rounded-xl py-2 text-white" style={{background:"hsl(207 86% 40%)"}}>
                            {buyerMatchBusy===b.id?<span className="animate-spin">⏳</span>:t("btnFindSellers")}
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      <MatchModal result={matchResult} lang={lang} onClose={()=>setMatchResult(null)}/>
      <Toast msg={toast} onClear={()=>setToast(null)}/>
    </PhoneShell>
  );
}
