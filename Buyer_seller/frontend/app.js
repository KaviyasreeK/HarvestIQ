/* ================================================================
   நிரல் (Niral) – விவசாயி முதல் v4
   Tamil primary, auto-GPS, direct call buttons, fair price UI
   ================================================================ */

const API = '';

// ─────────────────────────────────────────────────────────────
// LANGUAGE SYSTEM — Tamil primary, English toggle
// ─────────────────────────────────────────────────────────────

let _lang = 'ta'; // Tamil default

const T = {
  // Landing
  hero_badge:        { ta: '🌾 AI வேளாண் சந்தை', en: '🌾 AI Agricultural Market' },
  hero_title_1:      { ta: 'இணைக்கவும். வர்த்தகம்.', en: 'Connect. Trade.' },
  hero_title_2:      { ta: 'நியாயமான விலை.', en: 'Fair Price.' },
  hero_subtitle:     { ta: 'தரகர் இல்லாமல் — நேரடி தொடர்பு — அரசு விலை அடிப்படையில் AI கணக்கீடு', en: 'No brokers — Direct contact — AI pricing from Govt market data' },
  card_seller:       { ta: 'நான் விவசாயி', en: "I'm a Farmer" },
  card_seller_desc:  { ta: 'என் பயிரை விற்க', en: 'I have crops to sell' },
  card_buyer:        { ta: 'நான் வாங்குபவர்', en: "I'm a Buyer" },
  card_buyer_desc:   { ta: 'பயிர்கள் வாங்க', en: 'I want to buy crops' },
  stat_sellers:      { ta: 'விற்பவர்', en: 'Sellers' },
  stat_buyers:       { ta: 'வாங்குபவர்', en: 'Buyers' },
  stat_matches:      { ta: 'பொருத்தங்கள்', en: 'Matches' },

  // Navigation
  back:              { ta: 'பின்செல்', en: 'Back' },
  seller_portal:     { ta: 'விற்பவர் பகுதி', en: 'Seller Portal' },
  buyer_portal:      { ta: 'வாங்குபவர் பகுதி', en: 'Buyer Portal' },
  new_reg:           { ta: 'புதிய பதிவு', en: 'New Registration' },
  check_existing:    { ta: 'பதிவுகளை பார்க்க', en: 'View Existing' },

  // Form labels
  seller_reg_title:  { ta: 'விற்பவராக பதிவு', en: 'Register as Seller' },
  seller_reg_sub:    { ta: 'உங்கள் விவரங்களை நிரப்பி சந்தையில் பட்டியலிடுங்கள்', en: 'Fill your details to get listed in the marketplace' },
  buyer_reg_title:   { ta: 'வாங்குபவராக பதிவு', en: 'Register as Buyer' },
  buyer_reg_sub:     { ta: 'என்ன வேண்டும் என்று சொல்லுங்கள், சிறந்த விற்பவரை நாங்கள் கண்டுபிடிப்போம்', en: 'Tell us what you need and we\'ll find the best sellers' },
  lbl_name:          { ta: 'பெயர் *', en: 'Full Name *' },
  lbl_phone:         { ta: 'தொலைபேசி எண் *', en: 'Phone Number *' },
  lbl_product:       { ta: 'பயிர் தேர்வு *', en: 'Select Crop *' },
  lbl_product_tap:   { ta: '(படத்தை தட்டவும்)', en: '(Tap to select)' },
  lbl_product_need:  { ta: 'தேவையான பயிர் *', en: 'Crop Needed *' },
  lbl_qty:           { ta: 'அளவு (கிலோ) *', en: 'Quantity (kg) *' },
  lbl_qty_need:      { ta: 'தேவையான அளவு (கிலோ) *', en: 'Required Quantity (kg) *' },
  lbl_price:         { ta: 'விற்பனை விலை (₹/கிலோ) *', en: 'Selling Price (₹/kg) *' },
  lbl_budget:        { ta: 'பட்ஜெட் (₹/கிலோ) *', en: 'Maximum Budget (₹/kg) *' },
  lbl_location:      { ta: '📍 இடம்', en: '📍 Location' },
  lbl_state:         { ta: 'மாநிலம் *', en: 'State *' },
  lbl_district:      { ta: 'மாவட்டம் *', en: 'District *' },
  lbl_city:          { ta: 'நகரம் / ஊர் *', en: 'City / Town *' },
  lbl_village:       { ta: 'கிராமம் (விருப்பம்)', en: 'Village (optional)' },
  btn_detect_loc:    { ta: '📍 என் இடம் கண்டறி', en: '📍 Detect My Location' },
  btn_register_seller: { ta: '✅ பதிவு செய்', en: '✅ Register as Seller' },
  btn_register_buyer:  { ta: '✅ பதிவு செய்', en: '✅ Register as Buyer' },
  btn_refresh:       { ta: '🔄 புதுப்பி', en: '🔄 Refresh' },
  existing_sellers:  { ta: 'பதிவான விற்பவர்கள்', en: 'Registered Sellers' },
  existing_buyers:   { ta: 'பதிவான வாங்குபவர்கள்', en: 'Registered Buyers' },
  no_sellers:        { ta: 'இன்னும் விற்பவர் இல்லை', en: 'No sellers yet' },
  no_buyers:         { ta: 'இன்னும் வாங்குபவர் இல்லை', en: 'No buyers yet' },
  find_buyers:       { ta: '🔍 வாங்குபவர் தேடு', en: '🔍 Find Buyers' },
  find_sellers:      { ta: '🔍 விற்பவர் தேடு', en: '🔍 Find Sellers' },
  loc_detecting:     { ta: '📍 இடம் கண்டறிகிறது…', en: '📍 Detecting location…' },
  loc_denied:        { ta: '⚠ GPS அனுமதி தேவை — கைமுறையாக நிரப்பவும்', en: '⚠ GPS denied — fill manually' },
  loc_error:         { ta: '⚠ இடம் கண்டறிய முடியவில்லை', en: '⚠ Could not detect location' },

  // Modal
  spinner_title:     { ta: 'AI கணக்கிடுகிறது…', en: 'AI Computing…' },
  spinner_sub:       { ta: 'அரசு விலை, தூரம், நியாயமான விலை கணக்கிடுகிறது', en: 'Fetching govt prices, distances & fair scores' },

  // Match results
  best_match_found:  { ta: '✅ சிறந்த விற்பவர் கிடைத்தது', en: '✅ Best Seller Found' },
  buyers_found:      { ta: '🎯 வாங்குபவர் கிடைத்தது', en: '🎯 Buyers Found' },
  combined_match:    { ta: '🔗 கூட்டு பொருத்தம்', en: '🔗 Combined Match' },
  no_match:          { ta: '❌ பொருத்தம் இல்லை', en: '❌ No Match' },
  final_price:       { ta: '💵 இறுதி விலை', en: '💵 Final Price' },
  per_kg:            { ta: 'ஒரு கிலோ', en: 'per kg' },
  call_now:          { ta: '📞 அழைக்கவும்', en: '📞 Call Now' },
  below_govt:        { ta: '🟢 அரசு விலைக்கு கீழ் — விவசாயிக்கு சாதகம்', en: '🟢 Below Govt Price — Farmer benefits' },
  above_govt:        { ta: 'அரசு விலைக்கு மேல்', en: 'Above Govt Price' },
  base_price:        { ta: 'விவசாயி விற்பனை விலை', en: "Farmer's Selling Price" },
  transport_cost:    { ta: 'போக்குவரத்து செலவு', en: 'Transport Cost' },
  govt_ref_price:    { ta: '📊 அரசு குறிப்பு விலை', en: '📊 Govt Reference Price' },
  ai_recommendation: { ta: '🤖 AI பரிந்துரை', en: '🤖 AI Recommendation' },
  price_hint_title:  { ta: '📊 இன்றைய சந்தை விலை', en: "📊 Today's Market Price" },
  suggested_price:   { ta: '💡 பரிந்துரை விலை', en: '💡 Suggested Range' },
  km_away:           { ta: 'கி.மீ', en: 'km' },
  score:             { ta: 'மதிப்பீடு', en: 'Score' },
  distance:          { ta: 'தூரம்', en: 'Distance' },
  stock:             { ta: 'இருப்பு', en: 'Stock' },
  needs:             { ta: 'தேவை', en: 'Needs' },
  budget:            { ta: 'பட்ஜெட்', en: 'Budget' },
  allocated:         { ta: 'ஒதுக்கீடு', en: 'Allocated' },
  budget_ok:         { ta: '✓ பட்ஜெட்டுக்குள்', en: '✓ Budget OK' },
  budget_tight:      { ta: '⚠ பட்ஜெட் குறைவு', en: '⚠ Budget tight' },
  transport_info:    { ta: 'மினி டிரக்: ₹8/கி.மீ, 1000 கிலோ கொள்ளளவு', en: 'Mini truck: ₹8/km, 1000 kg capacity' },
  // Placeholders & Dropdown defaults
  ph_name:           { ta: 'உதா: ரவி குமார்', en: 'e.g. Ravi Kumar' },
  ph_name_b:         { ta: 'உதா: ஆனந்த் ராஜ்', en: 'e.g. Anand Raj' },
  ph_phone:          { ta: 'உதா: 9876543210', en: 'e.g. 9876543210' },
  ph_qty:            { ta: 'உதா: 500', en: 'e.g. 500' },
  ph_qty_b:          { ta: 'உதா: 1000', en: 'e.g. 1000' },
  ph_price:          { ta: 'அரசு விலையைப் பாருங்கள் ↑', en: 'Check Govt Price ↑' },
  ph_city_s:         { ta: 'உதா: கோயம்புத்தூர்', en: 'e.g. Coimbatore' },
  ph_city_b:         { ta: 'உதா: ஈரோடு', en: 'e.g. Erode' },
  ph_village:        { ta: 'உதா: வடுகபட்டி', en: 'e.g. Vadugapatti' },
  select_state:      { ta: 'மாநிலம் தேர்வு…', en: 'Select State…' },
  select_district:   { ta: 'மாவட்டம் தேர்வு…', en: 'Select District…' },
  select_state_first:{ ta: 'முதலில் மாநிலம் தேர்வு…', en: 'Select State first…' },
  select_crop:       { ta: 'பயிர் தேர்வு…', en: 'Select Crop…' },
  kg:                { ta: 'கிலோ', en: 'kg' },
  ph_search:         { ta: 'பெயர் அல்லது பயிர் மூலம் தேடு...', en: 'Search by name or crop...' },
  lbl_note:          { ta: 'குறிப்பு (விருப்பம்)', en: 'Note (optional)' },
};

function t(key) {
  const entry = T[key];
  if (!entry) return key;
  return entry[_lang] || entry['en'] || key;
}

function setLanguage(lang) {
  _lang = lang;
  
  // Highlight active option
  const optTa = document.getElementById('langOptTa');
  const optEn = document.getElementById('langOptEn');
  if (optTa) optTa.classList.toggle('active', _lang === 'ta');
  if (optEn) optEn.classList.toggle('active', _lang === 'en');
  
  document.documentElement.lang = _lang;
  document.body.classList.toggle('lang-en', _lang === 'en');

  // 1. Text translations
  document.querySelectorAll('[data-t]').forEach(el => {
    const key = el.getAttribute('data-t');
    const translated = t(key);
    if (translated) el.textContent = translated;
  });

  // 2. Placeholder translations
  document.querySelectorAll('[data-t-ph]').forEach(el => {
    const key = el.getAttribute('data-t-ph');
    const translated = t(key);
    if (translated) el.setAttribute('placeholder', translated);
  });

  // 3. Re-populate dropdowns & crop tiles
  populateStates();
  updateDistricts('s');
  updateDistricts('b');
  populateProducts();

  // 4. Re-render existing seller/buyer card lists if active
  const sellerPane = document.getElementById('sellerPane-existing');
  const buyerPane = document.getElementById('buyerPane-existing');
  if (sellerPane && sellerPane.style.display !== 'none') loadSellers();
  if (buyerPane && buyerPane.style.display !== 'none') loadBuyers();
}

function toggleLanguage() {
  setLanguage(_lang === 'ta' ? 'en' : 'ta');
}

// ─────────────────────────────────────────────────────────────
// Product Emoji Map
// ─────────────────────────────────────────────────────────────
const PRODUCT_EMOJI = {
  "Paddy (Common)": "🌾", "Paddy (Basmati)": "🌾", "Wheat": "🌿",
  "Maize": "🌽", "Jowar (Sorghum)": "🌿", "Bajra (Pearl Millet)": "🌿",
  "Ragi (Finger Millet)": "🌿", "Onion": "🧅", "Potato": "🥔",
  "Tomato": "🍅", "Green Chilli": "🌶️", "Red Chilli": "🌶️",
  "Brinjal": "🍆", "Cabbage": "🥬", "Cauliflower": "🥦",
  "Sugarcane": "🎋", "Cotton": "🏵️", "Groundnut": "🥜",
  "Soyabean": "🫘", "Banana": "🍌", "Mango": "🥭",
  "Coconut": "🥥", "Turmeric": "🟡", "Black Gram (Urad)": "🫘",
  "Green Gram (Moong)": "🫛", "Red Gram (Arhar/Tur)": "🫘", "Mustard": "🌻",
  "Lemon": "🍋", "Capsicum": "🫑", "Garlic": "🧄",
  "Ginger (Fresh)": "🫚", "Carrot": "🥕", "Bitter Gourd": "🥒",
  "Drumstick": "🥢", "Apple": "🍎", "Guava": "🍐",
  "Papaya": "🍈", "Pomegranate": "🍑", "Grapes": "🍇",
  "Pineapple": "🍍", "Orange": "🍊", "Sweet Potato": "🍠",
  "Pumpkin": "🎃", "Bottle Gourd": "🥒", "Ridge Gourd": "🥒",
  "Snake Gourd": "🥒", "Ash Gourd": "🍈", "Cucumber": "🥒",
  "Coriander Leaves": "🌿", "Mint Leaves": "🌿", "Curry Leaves": "🌿",
  "Spinach": "🥬", "Amaranthus": "🥬", "Sesame (Gingelly)": "🧆",
  "Castor Seed": "🧆", "Coriander Seed": "🧆", "Cumin Seed": "🧆",
  "Fenugreek": "🧆", "Arecanut": "🌰", "Cashewnut": "🥜",
  "Cardamom": "🫘", "Clove": "🫘", "Black Pepper": "🧆",
  "Tea": "🍵", "Coffee": "☕", "Rubber": "🌳",
  "Tapioca": "🥔", "Jackfruit": "🍈", "Watermelon": "🍉",
};

const PRODUCT_TAMIL = {
  "Paddy (Common)": "நெல்", "Paddy (Basmati)": "பாஸ்மதி நெல்", "Wheat": "கோதுமை",
  "Maize": "மக்காச்சோளம்", "Jowar (Sorghum)": "சோளம்", "Bajra (Pearl Millet)": "கம்பு",
  "Ragi (Finger Millet)": "கேழ்வரகு", "Onion": "வெங்காயம்", "Potato": "உருளைக்கிழங்கு",
  "Tomato": "தக்காளி", "Green Chilli": "பச்சை மிளகாய்", "Red Chilli": "காய்ந்த மிளகாய்",
  "Brinjal": "கத்திரிக்காய்", "Cabbage": "முட்டைகோஸ்", "Cauliflower": "காலிபிளவர்",
  "Sugarcane": "கரும்பு", "Cotton": "பருத்தி", "Groundnut": "நிலக்கடலை",
  "Soyabean": "சோயாபீன்", "Banana": "வாழைப்பழம்", "Mango": "மாம்பழம்",
  "Coconut": "தேங்காய்", "Turmeric": "மஞ்சள்", "Black Gram (Urad)": "உளுந்து",
  "Green Gram (Moong)": "பாசிப்பயிறு", "Red Gram (Arhar/Tur)": "துவரம்பருப்பு", "Mustard": "கடுகு",
  "Lemon": "எலுமிச்சை", "Capsicum": "குடைமிளகாய்", "Garlic": "பூண்டு",
  "Ginger (Fresh)": "இஞ்சி", "Carrot": "கேரட்", "Bitter Gourd": "பாகற்காய்",
  "Drumstick": "முருங்கைக்காய்", "Apple": "ஆப்பிள்", "Guava": "கொய்யா",
  "Papaya": "பப்பாளி", "Pomegranate": "மாதுளை", "Grapes": "திராட்சை",
  "Pineapple": "அன்னாசி", "Orange": "ஆரஞ்சு", "Sweet Potato": "சர்க்கரைவள்ளிக்கிழங்கு",
  "Pumpkin": "பூசணிக்காய்", "Bottle Gourd": "சுரைக்காய்", "Ridge Gourd": "பீர்கங்காய்",
  "Snake Gourd": "புடலங்காய்", "Ash Gourd": "சாம்பல் பூசணி", "Cucumber": "வெள்ளரிக்காய்",
  "Coriander Leaves": "கொத்தமல்லி இலை", "Mint Leaves": "புதினா", "Curry Leaves": "கறிவேப்பிலை",
  "Spinach": "பசலைக்கீரை", "Amaranthus": "முளைக்கீரை", "Sesame (Gingelly)": "எள்",
  "Castor Seed": "ஆமணக்கு", "Coriander Seed": "கொத்தமல்லி விதை", "Cumin Seed": "சீரகம்",
  "Fenugreek": "வெந்தயம்", "Arecanut": "பாக்கு", "Cashewnut": "முந்திரி",
  "Cardamom": "ஏலக்காய்", "Clove": "கிராம்பு", "Black Pepper": "மிளகு",
  "Tea": "தேயிலை", "Coffee": "காபி", "Rubber": "ரப்பர்",
  "Tapioca": "மரவள்ளிக்கிழங்கு", "Jackfruit": "பலாப்பழம்", "Watermelon": "தர்பூசணி",
};

// ─────────────────────────────────────────────────────────────
// Indian States + Districts
// ─────────────────────────────────────────────────────────────
const STATES_DISTRICTS = {
  "Andhra Pradesh":    ["Visakhapatnam","Vijayawada","Guntur","Nellore","Kurnool","Tirupati","Kadapa","Anantapur","Krishna","East Godavari","West Godavari","Srikakulam","Vizianagaram","Prakasam","Chittoor"],
  "Assam":             ["Guwahati","Dibrugarh","Jorhat","Silchar","Nagaon","Tezpur","Dhubri","Karimganj"],
  "Bihar":             ["Patna","Gaya","Muzaffarpur","Bhagalpur","Darbhanga","Arrah","Begusarai","Samastipur","Purnia","Katihar"],
  "Chhattisgarh":      ["Raipur","Bilaspur","Durg","Bhilai","Korba","Raigarh","Rajnandgaon"],
  "Gujarat":           ["Ahmedabad","Surat","Vadodara","Rajkot","Bhavnagar","Jamnagar","Gandhinagar","Anand","Mehsana","Patan","Banaskantha","Junagadh","Amreli"],
  "Haryana":           ["Gurugram","Faridabad","Hisar","Rohtak","Panipat","Ambala","Karnal","Sonipat","Yamunanagar","Bhiwani","Sirsa"],
  "Himachal Pradesh":  ["Shimla","Mandi","Solan","Kangra","Kullu","Hamirpur","Una","Bilaspur"],
  "Jharkhand":         ["Ranchi","Jamshedpur","Dhanbad","Bokaro","Hazaribagh","Deoghar","Giridih"],
  "Karnataka":         ["Bengaluru","Mysuru","Hubballi","Mangaluru","Belagavi","Davanagere","Vijayapura","Shivamogga","Tumkur","Kalaburagi","Raichur","Ballari","Dharwad","Hassan","Kodagu","Chikkamagaluru","Chitradurga"],
  "Kerala":            ["Thiruvananthapuram","Kochi","Kozhikode","Thrissur","Kollam","Palakkad","Alappuzha","Kannur","Malappuram","Kottayam","Ernakulam","Kasaragod","Wayanad","Idukki","Pathanamthitta"],
  "Madhya Pradesh":    ["Bhopal","Indore","Jabalpur","Gwalior","Ujjain","Rewa","Sagar","Satna","Dewas","Ratlam","Chhindwara","Vidisha"],
  "Maharashtra":       ["Mumbai","Pune","Nagpur","Nashik","Aurangabad","Solapur","Kolhapur","Amravati","Nanded","Latur","Jalgaon","Akola","Satara","Sangli","Ratnagiri","Sindhudurg"],
  "Odisha":            ["Bhubaneswar","Cuttack","Rourkela","Sambalpur","Puri","Berhampur","Balasore","Koraput","Kalahandi"],
  "Punjab":            ["Ludhiana","Amritsar","Jalandhar","Patiala","Bathinda","Mohali","Hoshiarpur","Gurdaspur","Ferozepur","Fatehgarh Sahib"],
  "Rajasthan":         ["Jaipur","Jodhpur","Udaipur","Kota","Bikaner","Ajmer","Sikar","Alwar","Bharatpur","Ganganagar","Churu","Nagaur","Barmer","Jaisalmer"],
  "Tamil Nadu":        ["Chennai","Coimbatore","Madurai","Tiruchirappalli","Salem","Tirunelveli","Erode","Vellore","Tiruppur","Dindigul","Thanjavur","Kancheepuram","Cuddalore","Villupuram","Namakkal","Karur","Perambalur","Pudukkottai","Sivaganga","Virudhunagar","Thoothukudi","Ramanathapuram","The Nilgiris"],
  "Telangana":         ["Hyderabad","Warangal","Nizamabad","Khammam","Karimnagar","Nalgonda","Mahabubnagar","Rangareddy","Medak","Adilabad"],
  "Uttar Pradesh":     ["Lucknow","Kanpur","Agra","Varanasi","Allahabad","Ghaziabad","Meerut","Noida","Bareilly","Aligarh","Moradabad","Saharanpur","Gorakhpur","Jhansi","Mathura","Firozabad","Muzaffarnagar","Shahjahanpur","Rampur","Hardoi"],
  "Uttarakhand":       ["Dehradun","Haridwar","Haldwani","Nainital","Roorkee","Rishikesh","Almora","Mussoorie"],
  "West Bengal":       ["Kolkata","Howrah","Durgapur","Asansol","Siliguri","Bardhaman","Malda","Murshidabad","Nadia","Cooch Behar","Jalpaiguri"],
};

// ─────────────────────────────────────────────────────────────
// Populate States & Districts
// ─────────────────────────────────────────────────────────────
function populateStates() {
  ['s_state', 'b_state'].forEach(id => {
    const sel = document.getElementById(id);
    if (!sel) return;
    const curVal = sel.value;
    sel.innerHTML = `<option value="">${t('select_state')}</option>`;
    Object.keys(STATES_DISTRICTS).sort().forEach(state => {
      const opt = document.createElement('option');
      opt.value = state; opt.textContent = state;
      sel.appendChild(opt);
    });
    if (curVal) sel.value = curVal;
  });
}

function updateDistricts(prefix) {
  const state   = document.getElementById(`${prefix}_state`).value;
  const distSel = document.getElementById(`${prefix}_district`);
  const placeholderText = state ? t('select_district') : t('select_state_first');
  distSel.innerHTML = `<option value="">${placeholderText}</option>`;
  (STATES_DISTRICTS[state] || []).forEach(d => {
    const opt = document.createElement('option');
    opt.value = d; opt.textContent = d;
    distSel.appendChild(opt);
  });
  // Re-fetch price hint if product is selected
  const productId = `${prefix}_product`;
  if (document.getElementById(productId).value) {
    fetchPriceHint(prefix);
  }
}

// ─────────────────────────────────────────────────────────────
// Product Dropdown
// ─────────────────────────────────────────────────────────────
async function populateProducts() {
  const FALLBACK = Object.keys(PRODUCT_EMOJI);
  let products = FALLBACK;
  try { products = await apiFetch('/api/products'); } catch {}

  ['s_product', 'b_product'].forEach(selId => {
    const sel = document.getElementById(selId);
    if (!sel) return;
    const curVal = sel.value;
    sel.innerHTML = `<option value="">${t('select_crop')}</option>`;
    
    products.forEach(p => {
      const emoji = PRODUCT_EMOJI[p] || '🌿';
      const tamilName = PRODUCT_TAMIL[p] || p;
      const displayName = _lang === 'ta' ? tamilName : p;
      
      const opt = document.createElement('option');
      opt.value = p;
      opt.textContent = `${emoji} ${displayName}`;
      sel.appendChild(opt);
    });
    if (curVal) sel.value = curVal;
  });
}

// ─────────────────────────────────────────────────────────────
// Price Hint (Live govt price on product selection)
// ─────────────────────────────────────────────────────────────
async function fetchPriceHint(prefix) {
  const product = document.getElementById(`${prefix}_product`).value;
  if (!product) return;

  const state = document.getElementById(`${prefix}_state`).value || 'Tamil Nadu';
  const district = document.getElementById(`${prefix}_district`).value || '';

  const hintDiv = document.getElementById(`${prefix}_priceHint`);
  hintDiv.style.display = 'block';
  hintDiv.innerHTML = `<div style="text-align:center;color:var(--text-muted);padding:8px;">⏳ ${t('price_hint_title')}...</div>`;

  try {
    const data = await apiFetch(`/api/price-hint?product=${encodeURIComponent(product)}&state=${encodeURIComponent(state)}&district=${encodeURIComponent(district)}`);
    const tamilName = PRODUCT_TAMIL[product] || product;
    const displayName = _lang === 'ta' ? tamilName : product;

    hintDiv.innerHTML = `
      <div class="price-hint-title">${t('price_hint_title')} — ${displayName}</div>
      <div class="price-hint-price">₹${data.modal_price}/kg</div>
      <div class="price-hint-range">
        ${_lang === 'ta' ? 'வீச்சு' : 'Range'}: ₹${data.min_price} – ₹${data.max_price}/kg
        ${data.market !== 'Benchmark' ? `(${data.market})` : ''}
      </div>
      <div class="price-hint-suggest">
        ${t('suggested_price')}: ₹${data.suggested_min} – ₹${data.suggested_max}/kg
      </div>
    `;
  } catch {
    hintDiv.innerHTML = `<div style="color:var(--text-muted);font-size:0.85rem;padding:4px;">⚠ ${_lang === 'ta' ? 'விலை தகவல் கிடைக்கவில்லை' : 'Price info unavailable'}</div>`;
  }
}

// ─────────────────────────────────────────────────────────────
// Geolocation
// ─────────────────────────────────────────────────────────────
function detectLocation(prefix) {
  const btn = document.getElementById(`${prefix}_gpsBtn`);
  const status = document.getElementById(`${prefix}_locationStatus`);

  if (!navigator.geolocation) {
    status.className = 'location-status error';
    status.textContent = _lang === 'ta' ? '⚠ GPS இந்த சாதனத்தில் கிடைக்கவில்லை' : '⚠ GPS not available on this device';
    return;
  }

  btn.disabled = true;
  btn.textContent = _lang === 'ta' ? '📍 தேடுகிறது…' : '📍 Detecting…';
  status.className = 'location-status loading';
  status.textContent = t('loc_detecting');

  navigator.geolocation.getCurrentPosition(
    async (pos) => {
      await _fillLocation(prefix, pos.coords.latitude, pos.coords.longitude);
      btn.disabled = false;
      btn.textContent = t('btn_detect_loc');
    },
    () => {
      status.className = 'location-status error';
      status.textContent = t('loc_denied');
      btn.disabled = false;
      btn.textContent = t('btn_detect_loc');
    },
    { enableHighAccuracy: true, timeout: 10000 }
  );
}

// Auto-detect silently when page opens (no button needed)
function autoDetectLocation(prefix) {
  if (!navigator.geolocation) return;
  const status = document.getElementById(`${prefix}_locationStatus`);
  if (!status) return;
  status.className = 'location-status loading';
  status.textContent = t('loc_detecting');
  navigator.geolocation.getCurrentPosition(
    async (pos) => { await _fillLocation(prefix, pos.coords.latitude, pos.coords.longitude); },
    () => { status.textContent = ''; status.className = 'location-status'; },
    { enableHighAccuracy: true, timeout: 8000 }
  );
}

async function _fillLocation(prefix, lat, lon) {
  const status = document.getElementById(`${prefix}_locationStatus`);
  try {
    const data = await apiFetch(`/api/reverse-geocode?lat=${lat}&lon=${lon}`);
    if (data.success) {
      const stateSelect = document.getElementById(`${prefix}_state`);
      let matchedState = data.state;
      if (data.state && !STATES_DISTRICTS[data.state]) {
        matchedState = Object.keys(STATES_DISTRICTS).find(s => s.toLowerCase() === data.state.toLowerCase() || data.state.toLowerCase().includes(s.toLowerCase()) || s.toLowerCase().includes(data.state.toLowerCase()));
      }
      if (matchedState && STATES_DISTRICTS[matchedState]) {
        stateSelect.value = matchedState;
        updateDistricts(prefix);
      }
      if (data.district || data.city || data.label) {
        const distSelect = document.getElementById(`${prefix}_district`);
        for (let i = 0; i < distSelect.options.length; i++) {
          const optVal = distSelect.options[i].value.toLowerCase();
          if (!optVal) continue;
          
          if (
              (data.district && (optVal.includes(data.district.toLowerCase()) || data.district.toLowerCase().includes(optVal))) ||
              (data.city && (optVal.includes(data.city.toLowerCase()) || data.city.toLowerCase().includes(optVal))) ||
              (data.label && data.label.toLowerCase().includes(optVal))
             ) {
            distSelect.selectedIndex = i;
            break;
          }
        }
      }
      if (data.city) document.getElementById(`${prefix}_city`).value = data.city;
      // Autofill village from neighbourhood / suburb field if available
      const villageEl = document.getElementById(`${prefix}_village`);
      if (villageEl && data.neighbourhood) villageEl.value = data.neighbourhood;
      status.className = 'location-status success';
      status.textContent = `✅ ${data.label || data.city + ', ' + data.state}`;
    } else {
      status.className = 'location-status error';
      status.textContent = t('loc_error');
    }
  } catch {
    status.className = 'location-status error';
    status.textContent = t('loc_error');
  }
}

// ─────────────────────────────────────────────────────────────
// Navigation
// ─────────────────────────────────────────────────────────────
let _pageHistory = ['landing'];

function showPage(name) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  const pg = document.getElementById(`page-${name}`);
  if (pg) pg.classList.add('active');
  document.body.classList.toggle('on-subpage', name !== 'landing');
  window.scrollTo(0, 0);
}

function goToSection(section) {
  _pageHistory.push(section);
  showPage(section);
  switchTab(section, 'register');
  // Auto-detect location when entering a section
  setTimeout(() => autoDetectLocation(section === 'seller' ? 's' : 'b'), 600);
}

function goBack() {
  _pageHistory.pop();
  const prev = _pageHistory[_pageHistory.length - 1] || 'landing';
  showPage(prev);
  if (prev === 'landing') loadStats();
}

function switchTab(section, tab) {
  document.querySelectorAll(`#${section}Tabs .tab-btn`).forEach(b => b.classList.remove('active'));
  document.querySelectorAll(`[id^="${section}Pane-"]`).forEach(p => { p.style.display = 'none'; });
  const btn  = document.getElementById(`${section}Tab-${tab}`);
  const pane = document.getElementById(`${section}Pane-${tab}`);
  if (btn)  btn.classList.add('active');
  if (pane) pane.style.display = 'block';
  if (tab === 'existing') {
    if (section === 'seller') loadSellers();
    if (section === 'buyer')  loadBuyers();
  }
}

// ─────────────────────────────────────────────────────────────
// Toast
// ─────────────────────────────────────────────────────────────
function showToast(msg, type = 'success') {
  const toast = document.getElementById('toast');
  const icons = { success: '✅', danger: '❌', warning: '⚠️', info: 'ℹ️' };
  toast.innerHTML = `<div class="alert alert-${type}">${icons[type] || ''} ${msg}</div>`;
  toast.classList.add('show');
  setTimeout(() => toast.classList.remove('show'), 4000);
}

function showAlert(containerId, msg, type = 'success') {
  const el = document.getElementById(containerId);
  if (el) el.innerHTML = `<div class="alert alert-${type}">${msg}</div>`;
}

// ─────────────────────────────────────────────────────────────
// API helpers
// ─────────────────────────────────────────────────────────────
async function apiFetch(path, opts = {}) {
  const res  = await fetch(API + path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || JSON.stringify(data));
  return data;
}

async function apiPost(path, body) {
  return apiFetch(path, {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify(body),
  });
}

// ─────────────────────────────────────────────────────────────
// Landing Stats
// ─────────────────────────────────────────────────────────────
async function loadStats() {
  try {
    const [sellers, buyers, history] = await Promise.all([
      apiFetch('/api/sellers'),
      apiFetch('/api/buyers'),
      apiFetch('/api/match-history'),
    ]);
    animateCount('hStatSellers', sellers.length);
    animateCount('hStatBuyers',  buyers.length);
    animateCount('hStatMatches', history.length);
  } catch (e) {
    console.warn('Stats load failed:', e);
  }
}

function animateCount(id, target) {
  const el = document.getElementById(id);
  if (!el) return;
  let current = 0;
  const step  = Math.max(1, Math.floor(target / 30));
  const timer = setInterval(() => {
    current = Math.min(current + step, target);
    el.textContent = current;
    if (current >= target) clearInterval(timer);
  }, 30);
}

function createParticles() {
  const container = document.getElementById('heroParticles');
  if (!container) return;
  for (let i = 0; i < 20; i++) {
    const dot = document.createElement('div');
    dot.className = 'hero-particle';
    dot.style.left = Math.random() * 100 + '%';
    dot.style.animationDuration = (8 + Math.random() * 12) + 's';
    dot.style.animationDelay = (Math.random() * 10) + 's';
    dot.style.width = (2 + Math.random() * 3) + 'px';
    dot.style.height = dot.style.width;
    dot.style.opacity = (0.2 + Math.random() * 0.5).toString();
    dot.style.background = Math.random() > 0.5 ? 'rgba(34,197,94,0.7)' : 'rgba(59,130,246,0.7)';
    container.appendChild(dot);
  }
}

// ─────────────────────────────────────────────────────────────
// SELLER: Register
// ─────────────────────────────────────────────────────────────
async function submitSeller(e) {
  e.preventDefault();
  const btn = document.getElementById('sellerSubmitBtn');
  btn.disabled = true;
  btn.innerHTML = `<span class="btn-spinner"></span> ${_lang === 'ta' ? 'பதிவு செய்கிறது…' : 'Registering…'}`;

  try {
    const data = {
      name:     v('s_name'),
      phone:    v('s_phone'),
      product:  v('s_product'),
      quantity: +v('s_quantity'),
      price:    +v('s_price'),
      city:     v('s_city'),
      district: v('s_district'),
      state:    v('s_state'),
      village:  v('s_village') || null,
    };
    const res = await apiPost('/api/sellers', data);
    showAlert('sellerAlert', `✅ ${res.message}`, 'success');
    document.getElementById('sellerForm').reset();
    // Clear product selection
    document.querySelectorAll('#s_productGrid .product-tile').forEach(t => t.classList.remove('selected'));
    document.getElementById('s_priceHint').style.display = 'none';

    showToast(_lang === 'ta' ? 'பதிவு வெற்றி! வாங்குபவர் தேட "பதிவுகளை பார்க்க" செல்லவும்' : 'Registered! Go to "View Existing" to find buyers.', 'success');
    setTimeout(() => { switchTab('seller', 'existing'); loadSellers(); }, 1800);
  } catch (err) {
    showAlert('sellerAlert', '❌ ' + err.message, 'danger');
  } finally {
    btn.disabled = false;
    btn.innerHTML = `<span>✅</span> ${t('btn_register_seller')}`;
  }
}

// ─────────────────────────────────────────────────────────────
// SELLER: Load existing (Card List)
// ─────────────────────────────────────────────────────────────
async function loadSellers() {
  const container = document.getElementById('sellersCardList');
  container.innerHTML = `<div class="empty-state"><div class="empty-icon">⏳</div><p>${_lang === 'ta' ? 'ஏற்றுகிறது…' : 'Loading…'}</p></div>`;

  try {
    const sellers = await apiFetch('/api/sellers');
    if (!sellers.length) {
      container.innerHTML = `<div class="empty-state"><div class="empty-icon">📦</div><p>${t('no_sellers')}</p></div>`;
      return;
    }

    container.innerHTML = sellers.map(s => {
      const tamilName = PRODUCT_TAMIL[s.product] || s.product;
      const emoji = PRODUCT_EMOJI[s.product] || '🌿';
      return `
        <div class="person-card">
          <div class="person-card-header">
            <div class="person-card-name">${escHtml(s.name)}</div>
            <div class="person-card-product">${emoji} ${_lang === 'ta' ? tamilName : s.product}</div>
          </div>
          <div class="person-card-details">
            <span>📦 <strong>${s.quantity} ${t('kg')}</strong></span>
            <span>💰 <strong>₹${s.price}/${t('kg')}</strong></span>
            <span>📍 ${escHtml(s.city)}, ${escHtml(s.state)}</span>
          </div>
          <div class="person-card-actions" style="justify-content: flex-end;">
            <button class="btn btn-match btn-sm" onclick="checkBuyersForSeller(${s.id}, '${escJs(s.name)}', '${escJs(s.product)}')">
              ${t('find_buyers')}
            </button>
          </div>
        </div>`;
    }).join('');
  } catch (e) {
    container.innerHTML = `<div class="empty-state"><div class="empty-icon">❌</div><p>${escHtml(e.message)}</p></div>`;
  }
}

// ─────────────────────────────────────────────────────────────
// BUYER: Register
// ─────────────────────────────────────────────────────────────
async function submitBuyer(e) {
  e.preventDefault();
  const btn = document.getElementById('buyerSubmitBtn');
  btn.disabled = true;
  btn.innerHTML = `<span class="btn-spinner"></span> ${_lang === 'ta' ? 'பதிவு செய்கிறது…' : 'Registering…'}`;

  try {
    const data = {
      name:              v('b_name'),
      phone:             v('b_phone'),
      product:           v('b_product'),
      required_quantity: +v('b_qty'),
      budget:            +v('b_budget'),
      city:              v('b_city'),
      district:          v('b_district'),
      state:             v('b_state'),
    };
    const res = await apiPost('/api/buyers', data);
    showAlert('buyerAlert', `✅ ${res.message}`, 'success');
    document.getElementById('buyerForm').reset();
    document.querySelectorAll('#b_productGrid .product-tile').forEach(t => t.classList.remove('selected'));
    document.getElementById('b_priceHint').style.display = 'none';

    showToast(_lang === 'ta' ? 'பதிவு வெற்றி! விற்பவர் தேட "பதிவுகளை பார்க்க" செல்லவும்' : 'Registered! Go to "View Existing" to find sellers.', 'success');
    setTimeout(() => { switchTab('buyer', 'existing'); loadBuyers(); }, 1800);
  } catch (err) {
    showAlert('buyerAlert', '❌ ' + err.message, 'danger');
  } finally {
    btn.disabled = false;
    btn.innerHTML = `<span>✅</span> ${t('btn_register_buyer')}`;
  }
}

// ─────────────────────────────────────────────────────────────
// BUYER: Load existing (Card List)
// ─────────────────────────────────────────────────────────────
async function loadBuyers() {
  const container = document.getElementById('buyersCardList');
  container.innerHTML = `<div class="empty-state"><div class="empty-icon">⏳</div><p>${_lang === 'ta' ? 'ஏற்றுகிறது…' : 'Loading…'}</p></div>`;

  try {
    const buyers = await apiFetch('/api/buyers');
    if (!buyers.length) {
      container.innerHTML = `<div class="empty-state"><div class="empty-icon">🛒</div><p>${t('no_buyers')}</p></div>`;
      return;
    }

    container.innerHTML = buyers.map(b => {
      const tamilName = PRODUCT_TAMIL[b.product] || b.product;
      const emoji = PRODUCT_EMOJI[b.product] || '🌿';
      return `
        <div class="person-card">
          <div class="person-card-header">
            <div class="person-card-name">${escHtml(b.name)}</div>
            <div class="person-card-product">${emoji} ${_lang === 'ta' ? tamilName : b.product}</div>
          </div>
          <div class="person-card-details">
            <span>📦 ${t('needs')}: <strong>${b.required_quantity} ${t('kg')}</strong></span>
            <span>💰 ${t('budget')}: <strong>₹${b.budget}/${t('kg')}</strong></span>
            <span>📍 ${escHtml(b.city)}, ${escHtml(b.state)}</span>
          </div>
          <div class="person-card-actions" style="justify-content: flex-end;">
            <button class="btn btn-match btn-sm" onclick="checkSellersForBuyer(${b.id}, '${escJs(b.name)}', '${escJs(b.product)}')">
              ${t('find_sellers')}
            </button>
          </div>
        </div>`;
    }).join('');
  } catch (e) {
    container.innerHTML = `<div class="empty-state"><div class="empty-icon">❌</div><p>${escHtml(e.message)}</p></div>`;
  }
}

// ─────────────────────────────────────────────────────────────
// MATCH MODAL
// ─────────────────────────────────────────────────────────────
function openMatchModal() {
  document.getElementById('matchModal').classList.add('open');
  document.body.style.overflow = 'hidden';
}

function closeMatchModal() {
  document.getElementById('matchModal').classList.remove('open');
  document.body.style.overflow = '';
}

function closeModal(e) {
  if (e.target === document.getElementById('matchModal')) closeMatchModal();
}

document.addEventListener('keydown', e => { if (e.key === 'Escape') closeMatchModal(); });

function showModalSpinner() {
  document.getElementById('modalSpinner').style.display = 'flex';
  document.getElementById('modalResult').style.display  = 'none';
}

function showModalResult(html) {
  document.getElementById('modalSpinner').style.display = 'none';
  const res = document.getElementById('modalResult');
  res.style.display = 'block';
  res.innerHTML = html;
}

async function checkBuyersForSeller(sellerId, sellerName, product) {
  openMatchModal();
  showModalSpinner();
  try {
    const data = await apiFetch(`/api/sellers/${sellerId}/match`);
    showModalResult(renderSellerMatchResult(data, sellerName, product));
  } catch (e) {
    showModalResult(renderModalError(e.message));
  }
}

async function checkSellersForBuyer(buyerId, buyerName, product) {
  openMatchModal();
  showModalSpinner();
  try {
    const data = await apiFetch(`/api/buyers/${buyerId}/match`);
    showModalResult(renderBuyerMatchResult(data, buyerName, product));
  } catch (e) {
    showModalResult(renderModalError(e.message));
  }
}

// ─────────────────────────────────────────────────────────────
// RENDER: Seller → Buyers
// ─────────────────────────────────────────────────────────────
function renderSellerMatchResult(data, sellerName, product) {
  if (!data.success) return renderModalError(data.error);

  const alloc = data.buyer_allocations || [];
  const total = data.total_allocated || 0;
  const tamilProduct = PRODUCT_TAMIL[product] || product;
  const displayProduct = _lang === 'ta' ? tamilProduct : product;

  const buyerCards = alloc.map((entry, i) => {
    const b = entry.buyer;
    const medals = ['🥇','🥈','🥉'];
    return `
      <div class="contact-card buyer-match">
        <div class="contact-top">
          <div class="contact-name">${medals[i] || '👤'} ${escHtml(b.name)}</div>
          <span class="badge ${entry.budget_ok ? 'badge-green' : 'badge-yellow'}">${entry.budget_ok ? t('budget_ok') : t('budget_tight')}</span>
        </div>
        <div class="contact-meta">
          <span>📦 ${b.required_quantity} கிலோ</span>
          <span>💰 ₹${b.budget}/கிலோ</span>
          <span>🚛 ${entry.distance_km} ${t('km_away')}</span>
        </div>
        <div class="calc-row">
          <span>₹${data.seller?.price||'—'} + ₹${entry.transport_per_kg} ${_lang==='ta'?'போக்குவரத்து':'transport'}</span>
          <strong style="color:#16a34a">₹${entry.effective_price}/கிலோ</strong>
        </div>
        <a href="tel:${escHtml(b.phone)}" class="btn-call-big">
          <span class="call-icon">📞</span>
          <span class="call-text">${escHtml(b.phone)}</span>
        </a>
      </div>`;
  }).join('');

  return `
    <div class="match-result-header">
      <div class="match-result-badge badge-success-fill">${t('buyers_found')}</div>
      <div class="match-result-title">${escHtml(sellerName)} — ${displayProduct}</div>
      <div class="match-result-sub">${alloc.length} ${_lang==='ta'?'வாங்குபவர்':'buyer(s)'} · ${total} கிலோ</div>
    </div>
    <div class="match-stats-row">
      <div class="match-stat-box"><div class="match-stat-val">${alloc.length}</div><div class="match-stat-lbl">${_lang==='ta'?'வாங்குபவர்':'Buyers'}</div></div>
      <div class="match-stat-box"><div class="match-stat-val">${total} கிலோ</div><div class="match-stat-lbl">${t('allocated')}</div></div>
      <div class="match-stat-box"><div class="match-stat-val">${data.govt_price?'₹'+data.govt_price:'—'}</div><div class="match-stat-lbl">${_lang==='ta'?'அரசு விலை':'Govt Price'}</div></div>
    </div>
    ${buyerCards}
    <div class="rec-box"><div class="rec-box-title">${t('ai_recommendation')}</div>${escHtml(data.recommendation)}</div>`;
}

// ─────────────────────────────────────────────────────────────
// RENDER: Buyer → Sellers
// ─────────────────────────────────────────────────────────────
function renderBuyerMatchResult(data, buyerName, product) {
  if (!data.success) return renderModalError(data.error);
  if (data.match_type === 'single') return renderSingleMatch(data, buyerName, product);
  return renderMultiMatch(data, buyerName, product);
}

function renderSingleMatch(data, buyerName, product) {
  const best = data.best_match;
  const s = best.seller;
  const eff = best.effective_price;
  const govtP = data.govt_price;
  const savings = govtP ? (govtP - eff).toFixed(2) : null;
  const dp = _lang === 'ta' ? (PRODUCT_TAMIL[product] || product) : product;

  return `
    <div class="match-result-header">
      <div class="match-result-badge badge-success-fill">${t('best_match_found')}</div>
      <div class="match-result-title">${escHtml(buyerName)} — ${dp}</div>
    </div>

    <div class="big-price-box">
      <div class="big-price-label">${t('final_price')} (${t('per_kg')})</div>
      <div class="big-price-value">₹${eff}</div>
      ${savings !== null ? `<div class="big-price-sub">${parseFloat(savings) >= 0
        ? t('below_govt')
        : '🔴 ₹'+Math.abs(savings)+' '+t('above_govt')}</div>` : ''}
    </div>

    <div class="contact-card">
      <div class="contact-top">
        <div class="contact-name">🥇 ${escHtml(s.name)}</div>
        <span class="badge badge-green">${best.fairness_score}/100 ⭐</span>
      </div>
      <div class="contact-meta">
        <span>📍 ${escHtml(s.city)}, ${escHtml(s.state)}</span>
        <span>📦 ${s.quantity} கிலோ</span>
        <span>🚛 ${best.distance_km} ${t('km_away')}</span>
      </div>
      <div class="calc-row">
        <span>₹${s.price} ${_lang==='ta'?'விற்பனை':'base'} + ₹${best.transport_per_kg} ${_lang==='ta'?'போக்குவரத்து':'transport'} (${best.distance_km}${t('km_away')} × ₹8 ÷ 1000kg)</span>
        <strong style="color:#16a34a">₹${eff}/கிலோ</strong>
      </div>
      ${govtP ? `<div class="govt-note">📊 ${t('govt_ref_price')}: ₹${govtP}/கிலோ · ${t('transport_info')}</div>` : ''}
      <a href="tel:${escHtml(s.phone)}" class="btn-call-big">
        <span class="call-icon">📞</span>
        <span class="call-text">${escHtml(s.phone)}</span>
      </a>
    </div>

    <div class="rec-box"><div class="rec-box-title">${t('ai_recommendation')}</div>${escHtml(data.recommendation)}</div>`;
}

function renderMultiMatch(data, buyerName, product) {
  const combo = data.combination;
  const dp = _lang === 'ta' ? (PRODUCT_TAMIL[product] || product) : product;

  const cards = combo.map((c, i) => {
    const s = c.seller;
    const medals = ['🥇','🥈','🥉'];
    return `
      <div class="contact-card">
        <div class="contact-top">
          <div class="contact-name">${medals[i] || '🔗'} ${escHtml(s.name)}</div>
          <span class="badge badge-blue">${c.fairness_score}/100 ⭐</span>
        </div>
        <div class="contact-meta">
          <span>📍 ${escHtml(s.city)}</span>
          <span>📦 ${c.allocated_qty} கிலோ</span>
          <span>🚛 ${c.distance_km} ${t('km_away')}</span>
          <span class="price-chip">₹${c.effective_price}/கிலோ</span>
        </div>
        <div class="calc-row">
          <span>₹${s.price} + ₹${c.transport_per_kg} ${_lang==='ta'?'போக்குவரத்து':'transport'}</span>
          <strong style="color:#16a34a">₹${c.effective_price}/கிலோ</strong>
        </div>
        <a href="tel:${escHtml(s.phone)}" class="btn-call-big">
          <span class="call-icon">📞</span>
          <span class="call-text">${escHtml(s.phone)}</span>
        </a>
      </div>`;
  }).join('');

  return `
    <div class="match-result-header">
      <div class="match-result-badge badge-multi-fill">${t('combined_match')}</div>
      <div class="match-result-title">${escHtml(buyerName)} — ${dp}</div>
      <div class="match-result-sub">${combo.length} ${_lang === 'ta' ? 'விற்பவர்கள்' : 'sellers'} · ${data.total_quantity} கிலோ</div>
    </div>
    <div class="big-price-box">
      <div class="big-price-label">${_lang === 'ta' ? 'சராசரி இறுதி விலை' : 'Avg Final Price'} (${t('per_kg')})</div>
      <div class="big-price-value">₹${data.weighted_effective_price}</div>
    </div>
    ${cards}
    <div class="rec-box"><div class="rec-box-title">${t('ai_recommendation')}</div>${escHtml(data.recommendation)}</div>`;
}

function renderModalError(msg) {
  return `
    <div style="padding:24px 8px;text-align:center;">
      <div class="match-result-badge badge-error-fill">${t('no_match')}</div>
      <div class="match-result-title" style="margin-top:8px">${_lang === 'ta' ? 'பொருத்தம் கிடைக்கவில்லை' : 'Match Not Found'}</div>
      <div style="margin-top:12px;color:var(--text-muted);font-size:0.9rem;">${escHtml(msg)}</div>
      <div style="margin-top:20px;padding:14px;background:#fef9c3;border-radius:10px;font-size:0.85rem;color:#854d0e;">
        💡 ${_lang === 'ta' ? 'குறிப்பு: அதே பயிருக்கு குறைந்தது ஒரு விற்பவர்/வாங்குபவர் பதிவு செய்ய வேண்டும்.' : 'Tip: At least one seller/buyer must be registered for the same product.'}
      </div>
    </div>`;
}

// ─────────────────────────────────────────────────────────────
// Helpers
// ─────────────────────────────────────────────────────────────
function filterList(listId, query) {
  query = query.toLowerCase();
  const list = document.getElementById(listId);
  if (!list) return;
  const cards = list.querySelectorAll('.person-card');
  cards.forEach(card => {
    const text = card.textContent.toLowerCase();
    card.style.display = text.includes(query) ? 'block' : 'none';
  });
}

function v(id) { return document.getElementById(id)?.value.trim() || ''; }

// ─────────────────────────────────────────────────────────────
// Voice Input (Web Speech API)
// ─────────────────────────────────────────────────────────────
function startVoice(targetId) {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    showToast(_lang === 'ta' ? 'உங்கள் மொபைல் குரல் திறனை ஆதரிக்கவில்லை' : 'Voice not supported on this browser', 'error');
    return;
  }
  const btn = event.target;
  const rec = new SpeechRecognition();
  rec.lang = _lang === 'ta' ? 'ta-IN' : 'en-IN';
  rec.interimResults = false;
  rec.maxAlternatives = 1;

  btn.textContent = '🔴'; // recording indicator
  btn.disabled = true;

  rec.onresult = (e) => {
    const transcript = e.results[0][0].transcript;
    const el = document.getElementById(targetId);
    if (el) el.value = transcript;
    btn.textContent = '🎤';
    btn.disabled = false;
  };
  rec.onerror = () => { btn.textContent = '🎤'; btn.disabled = false; };
  rec.onend   = () => { btn.textContent = '🎤'; btn.disabled = false; };
  rec.start();
}

function escHtml(str) {
  if (str === null || str === undefined) return '';
  return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/\n/g, '<br>');
}

function escJs(str) {
  return String(str).replace(/'/g, "\\'").replace(/"/g, '\\"');
}

function scoreColor(score) {
  if (!score && score !== 0) return 'var(--text-muted)';
  if (score >= 75) return 'var(--seller-color)';
  if (score >= 50) return 'var(--accent)';
  return 'var(--danger)';
}

// ─────────────────────────────────────────────────────────────
// Init
// ─────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  populateStates();
  populateProducts();
  createParticles();
  loadStats();
  showPage('landing');
});
