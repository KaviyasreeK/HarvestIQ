import { createContext, useContext, useEffect, useState, ReactNode } from "react";

const dict = {
  en: {
    appName: "HarvestIQ",
    tagline: "Smart Farming Assistant",
    selectLanguage: "Select Language",
    chooseLanguage: "Choose your language",
    tamil: "Tamil",
    english: "English",
    welcome: "Welcome Farmer!",
    helpToday: "How can we help you today?",
    cropRec: "Crop Recommendation",
    cropRecDesc: "Get the best crop suggestions based on your soil and weather conditions.",
    diseaseDet: "Disease Detection",
    diseaseDesc: "Upload a leaf image and detect the disease with solutions.",
    chatbot: "Chatbot Assistant",
    chatbotDesc: "Ask any farming related questions. Get instant help from our AI assistant.",
    location: "Location",
    locationLabel: "Location",
    locationUnavailable: "Location unavailable",
    soilType: "Soil Type",
    landArea: "Land Area",
    monthLabel: "Month",
    unitAcre: "Acre",
    unitCent: "Cent",
    unitHectare: "Hectare",
    detecting: "Analyzing image...",
    recommending: "Generating recommendation...",
    locating: "Getting location...",
    locationSet: "Location detected",
    locationFailed: "Could not get current location",
    allowLocationAccess: "Please allow location access for accurate crop recommendations.",
    takePhoto: "Take Photo",
    uploadFailed: "Could not analyze image",
    weather: "Weather",
    currentWeather: "Current Weather",
    temperature: "Temperature",
    humidity: "Humidity",
    rainfall: "Rainfall",
    phLevel: "pH Level",
    npkValues: "NPK Values",
    recommendedValues: "Recommended Values",
    autoFilledFromSoil: "Auto-filled from selected soil type",
    useCurrentLocation: "Use Location",
    getRecommendation: "Get Recommendation",
    processing: "Processing...",
    apiError: "API Error",
    connectionFailed: "Connection failed",
    home: "Home",
    crop: "Crop",
    disease: "Disease",
    chat: "Chatbot",
    bestRecommended: "Best Recommended Crop",
    confidence: "Confidence",
    profitEstimation: "Profit Estimation",
    revenue: "Revenue",
    cost: "Cost",
    profit: "Profit",
    topCrops: "Top 3 Crop Suggestions",
    profitComparison: "Profit Comparison",
    uploadLeaf: "Upload Leaf Image",
    or: "or",
    chooseGallery: "Choose from Gallery",
    result: "Result",
    solutions: "Solutions",
    typeMessage: "Type your message...",
    listening: "Listening...",
    micUnavailable: "Voice input not supported on this browser",
    clearImage: "Please upload a clearer image",
    noRecommendationYet: "No recommendation yet.",
    submitFormFirst: "Please submit the form first.",
    costBreakdown: "Cost Breakdown (per acre)",
    editCosts: "Edit costs to match your farm",
    recalculateProfit: "Recalculate Profit",
    recalculating: "Recalculating...",
    costUpdated: "Profit updated with your cost changes",
    seedCost: "Seed",
    fertilizerCost: "Fertilizer",
    pesticideCost: "Pesticide",
    labourCost: "Labour",
    irrigationCost: "Irrigation",
    harvestCost: "Harvest",
    transportCost: "Transport",
    otherCost: "Other",
    blackSoil: "Black Soil",
    blackCottonSoil: "Black Cotton Soil",
    redSoil: "Red Soil",
    redLoam: "Red Loam",
    redSandyLoam: "Red Sandy Loam",
    sandySoil: "Sandy Soil",
    coastalSandy: "Coastal Sandy",
    claySoil: "Clay Soil",
    loamySoil: "Loamy Soil",
    siltySoil: "Silty Soil",
    peatySoil: "Peaty Soil",
    peatyForestSoil: "Peaty Forest Soil",
    salineSoil: "Saline Soil",
    alluvialSoil: "Alluvial Soil",
    lateriteSoil: "Laterite Soil",
    deepRedLoam: "Deep Red Loam",
    redCalcareous: "Red Calcareous",
    detectedLocation: "Detected Location",
    district: "District",
    taluk: "Taluk",
    tract: "Tract",
    distanceKm: "Distance",
    autoFilledFromLocation: "Auto-filled from your detected location",
    waterSource: "Water Source",
    january: "January",
    february: "February",
    march: "March",
    april: "April",
    may: "May",
    june: "June",
    july: "July",
    august: "August",
    september: "September",
    october: "October",
    november: "November",
    december: "December",
    // Weather card labels
    temp: "Temp",
    hum: "Humidity",
    rain: "Rain",
    area: "Area",
    // Cost breakdown
    totalCostAcre: "Total Cost/acre",
    // AI badge (disease detection engine)
    geminiAiFallback: "AI Enhanced",
    aiEnhanced: "AI Enhanced",
    // Chat error messages
    rateLimit: "Rate limit",
    rateLimitDesc: "Please wait a moment.",
    aiCreditsExhausted: "AI credits exhausted",
    aiCreditsDesc: "Add credits in Settings → Workspace.",
    failedToReach: "Failed to reach assistant.",
    networkError: "Network error",
    tryAgain: "Try again.",
    errorTitle: "Error",
    recalcFailed: "Recalculation failed",
    emptyResponse: "Empty assistant response.",
    // Ollama / AI status
    ollamaUnavailable: "The AI assistant is currently unavailable. Please ensure the Ollama service is running and try again.",
    aiThinking: "AI is thinking...",
    retrying: "Retrying...",
    // Location picker & farm location strings
    myFarmLocation: "My Farm Location",
    useCurrentGps: "Use Current GPS",
    changeLocation: "Change Location",
    searchLocation: "Search District / Taluk / Village...",
    search: "Search",
    selectedFarm: "Selected Farm",
    village: "Village",
    saveFarmLocation: "Save Farm Location",
    farmLocationSaved: "Farm location saved successfully!",
    gpsRestored: "GPS location restored",
    currentGps: "Current GPS",
    savedFarm: "Saved Farm",
    customSelected: "Custom Selected",
    lat: "Lat",
    lon: "Lon",
    // Confidence bands
    standard: "Standard",
    high: "High",
    excellent: "Excellent",
    // Marketplace
    market: "Marketplace",
    marketDesc: "Connect directly with buyers & sellers. No brokers — fair prices.",
    iAmFarmer: "I'm a Farmer",
    iAmBuyer: "I'm a Buyer",
    sellMyCrop: "I have crops to sell",
    wantToBuy: "I want to buy crops",
    sellerPortal: "Seller Portal",
    buyerPortal: "Buyer Portal",
    newReg: "New Registration",
    viewExisting: "View Existing",
    registerSeller: "Register as Seller",
    registerBuyer: "Register as Buyer",
    sellerRegSub: "Fill your details to list in the marketplace",
    buyerRegSub: "Tell us what you need — we'll find the best sellers",
    lblName: "Full Name *",
    lblPhone: "Phone Number *",
    lblCrop: "Select Crop *",
    lblCropNeed: "Crop Needed *",
    lblQty: "Quantity (kg) *",
    lblQtyNeed: "Required Quantity (kg) *",
    lblPrice: "Selling Price (₹/kg) *",
    lblBudget: "Max Budget (₹/kg) *",
    lblState: "State *",
    lblDistrict: "District *",
    lblCity: "City / Town *",
    lblVillage: "Village (optional)",
    lblNote: "Note (optional)",
    btnDetectLoc: "📍 Detect My Location",
    btnRegSeller: "✅ Register as Seller",
    btnRegBuyer: "✅ Register as Buyer",
    btnRefresh: "🔄 Refresh",
    btnFindBuyers: "🔍 Find Buyers",
    btnFindSellers: "🔍 Find Sellers",
    existingSellers: "Registered Sellers",
    existingBuyers: "Registered Buyers",
    noSellers: "No sellers yet",
    noBuyers: "No buyers yet",
    selectState: "Select State…",
    selectDistrict: "Select District…",
    selectStatefirst: "Select State first…",
    selectCrop: "Select Crop…",
    searchByName: "Search by name or crop...",
    locDetecting: "📍 Detecting location…",
    locDenied: "⚠ GPS denied — fill manually",
    locError: "⚠ Could not detect location",
    aiMatchTitle: "AI Computing Best Match…",
    aiMatchSub: "Fetching govt prices, distances & fair scores",
    bestSellerFound: "✅ Best Seller Found",
    buyersFound: "🎯 Buyers Found",
    noMatch: "❌ No Match Found",
    finalPrice: "💵 Final Price",
    perKg: "per kg",
    callNow: "📞 Call Now",
    govtRefPrice: "📊 Govt Reference Price",
    aiRec: "🤖 AI Recommendation",
    todayPrice: "📊 Today's Market Price",
    suggestedRange: "💡 Suggested Range",
    kmAway: "km away",
    scoreLabel: "Score",
    distLabel: "Distance",
    stockLabel: "Stock",
    needsLabel: "Needs",
    budgetLabel: "Budget",
    budgetOk: "✓ Budget OK",
    budgetTight: "⚠ Budget tight",
    statSellers: "Sellers",
    statBuyers: "Buyers",
    statMatches: "Matches",
    mktHeroBadge: "🌾 AI Agricultural Market",
    mktHeroTitle1: "Connect. Trade.",
    mktHeroTitle2: "Fair Price.",
    mktHeroSub: "No brokers — Direct contact — AI pricing from Govt market data",
  },
  ta: {
    appName: "HarvestIQ",
    tagline: "ஸ்மார்ட் விவசாய உதவியாளர்",
    selectLanguage: "மொழியைத் தேர்வு செய்யவும்",
    chooseLanguage: "உங்கள் மொழியைத் தேர்வு செய்யவும்",
    tamil: "தமிழ்",
    english: "ஆங்கிலம்",
    welcome: "வணக்கம் விவசாயி!",
    helpToday: "இன்று எவ்வாறு உதவலாம்?",
    cropRec: "பயிர் பரிந்துரை",
    cropRecDesc: "உங்கள் மண் மற்றும் வானிலை அடிப்படையில் சிறந்த பயிர் பரிந்துரைகளைப் பெறுங்கள்.",
    diseaseDet: "நோய் கண்டறிதல்",
    diseaseDesc: "இலையின் படத்தைப் பதிவேற்றி நோயையும் தீர்வுகளையும் அறியுங்கள்.",
    chatbot: "உரையாடல் உதவியாளர்",
    chatbotDesc: "விவசாயம் தொடர்பான கேள்விகளை கேளுங்கள். உடனடி உதவி பெறுங்கள்.",
    location: "இடம்",
    locationLabel: "இடம்",
    locationUnavailable: "இடம் கிடைக்கவில்லை",
    soilType: "மண் வகை",
    landArea: "நில அளவு",
    monthLabel: "மாதம்",
    unitAcre: "ஏக்கர்",
    unitCent: "சென்ட்",
    unitHectare: "ஹெக்டேர்",
    detecting: "படத்தை பகுப்பாய்வு செய்கிறேன்...",
    recommending: "பரிந்துரையை உருவாக்குகிறேன்...",
    locating: "இடத்தை கண்டறிகிறேன்...",
    locationSet: "இடம் கண்டறியப்பட்டது",
    locationFailed: "தற்போதைய இடத்தை பெற முடியவில்லை",
    allowLocationAccess: "சரியான பயிர் பரிந்துரைக்க இட அனுமதி வழங்கவும்.",
    takePhoto: "புகைப்படம் எடு",
    uploadFailed: "படத்தை பகுப்பாய்வு செய்ய முடியவில்லை",
    weather: "வானிலை",
    currentWeather: "தற்போதைய வானிலை",
    temperature: "வெப்பநிலை",
    humidity: "ஈரப்பதம்",
    rainfall: "மழைப்பொழிவு",
    phLevel: "pH அளவு",
    npkValues: "NPK மதிப்புகள்",
    recommendedValues: "பரிந்துரைக்கப்பட்ட மதிப்புகள்",
    autoFilledFromSoil: "தேர்ந்தெடுத்த மண் வகையின் அடிப்படையில் தானாக நிரப்பப்பட்டது",
    useCurrentLocation: "இருப்பிடத்தை பயன்படுத்து",
    getRecommendation: "பரிந்துரையை பெறு",
    processing: "செயலாக்கப்படுகிறது...",
    apiError: "சேவை பிழை",
    connectionFailed: "இணைப்பு தோல்வி",
    home: "முகப்பு",
    crop: "பயிர்",
    disease: "நோய்",
    chat: "உரையாடல்",
    bestRecommended: "சிறந்த பரிந்துரைக்கப்பட்ட பயிர்",
    confidence: "நம்பகத்தன்மை",
    profitEstimation: "லாப மதிப்பீடு",
    revenue: "வருமானம்",
    cost: "செலவு",
    profit: "லாபம்",
    topCrops: "முதல் 3 பயிர் பரிந்துரைகள்",
    profitComparison: "லாப ஒப்பீடு",
    uploadLeaf: "இலை படத்தைப் பதிவேற்று",
    or: "அல்லது",
    chooseGallery: "கேலரியில் இருந்து தேர்வு செய்",
    result: "முடிவு",
    solutions: "தீர்வுகள்",
    typeMessage: "உங்கள் செய்தியை தட்டச்சு செய்யவும்...",
    listening: "கேட்கிறேன்...",
    micUnavailable: "இந்த உலாவியில் குரல் உள்ளீடு ஆதரிக்கப்படவில்லை",
    clearImage: "தயவுசெய்து தெளிவான படத்தைப் பதிவேற்றவும்",
    noRecommendationYet: "இன்னும் பரிந்துரை இல்லை.",
    submitFormFirst: "முதலில் படிவத்தை சமர்ப்பிக்கவும்.",
    costBreakdown: "செலவு விவரம் (ஏக்கருக்கு)",
    editCosts: "உங்கள் நிலத்திற்கு ஏற்ப செலவுகளை திருத்தவும்",
    recalculateProfit: "லாபத்தை மீண்டும் கணக்கிடு",
    recalculating: "கணக்கிடப்படுகிறது...",
    costUpdated: "உங்கள் செலவு மாற்றங்களுடன் லாபம் புதுப்பிக்கப்பட்டது",
    seedCost: "விதை",
    fertilizerCost: "உரம்",
    pesticideCost: "பூச்சிக்கொல்லி",
    labourCost: "கூலி",
    irrigationCost: "நீர்பாசனம்",
    harvestCost: "அறுவடை",
    transportCost: "போக்குவரத்து",
    otherCost: "மற்றவை",
    blackSoil: "கருப்பு மண்",
    blackCottonSoil: "கருப்பு பஞ்சு மண்",
    redSoil: "சிவப்பு மண்",
    redLoam: "சிவப்பு வண்டல் மண்",
    redSandyLoam: "சிவப்பு மணல் வண்டல்",
    sandySoil: "மணல் மண்",
    coastalSandy: "கடலோர மணல் மண்",
    claySoil: "களிமண்",
    loamySoil: "வண்டல் மண்",
    siltySoil: "சேற்று மண்",
    peatySoil: "சதுப்பு மண்",
    peatyForestSoil: "சதுப்பு காடு மண்",
    salineSoil: "உப்பு மண்",
    alluvialSoil: "வண்டல் மண்",
    lateriteSoil: "சேற்று மண்",
    deepRedLoam: "ஆழமான சிவப்பு வண்டல்",
    redCalcareous: "சுண்ணாம்பு சிவப்பு மண்",
    detectedLocation: "கண்டறிந்த இடம்",
    district: "மாவட்டம்",
    taluk: "தாலுகா",
    tract: "பகுதி",
    distanceKm: "தூரம்",
    autoFilledFromLocation: "கண்டறிந்த இடத்திலிருந்து தானாக நிரப்பப்பட்டது",
    waterSource: "நீர் ஆதாரம்",
    january: "ஜனவரி",
    february: "பிப்ரவரி",
    march: "மார்ச்",
    april: "ஏப்ரல்",
    may: "மே",
    june: "ஜூன்",
    july: "ஜூலை",
    august: "ஆகஸ்ட்",
    september: "செப்டம்பர்",
    october: "அக்டோபர்",
    november: "நவம்பர்",
    december: "டிசம்பர்",
    // Weather card labels
    temp: "வெப்பம்",
    hum: "ஈரப்பதம்",
    rain: "மழை",
    area: "பகுதி",
    // Cost breakdown
    totalCostAcre: "மொத்த செலவு/ஏக்கர்",
    // AI badge (disease detection engine)
    geminiAiFallback: "AI மேம்படுத்தப்பட்டது",
    aiEnhanced: "AI மேம்படுத்தப்பட்டது",
    // Chat error messages
    rateLimit: "வேண்டும் வேகம் அதிகமாகிவிட்டது",
    rateLimitDesc: "சிறிது நேரம் காத்திருங்கள்.",
    aiCreditsExhausted: "AI கிரெடிட் தீர்ந்துவிட்டது",
    aiCreditsDesc: "அமைப்புகளில் கிரெடிட் சேர்க்கவும்.",
    failedToReach: "உதவியாளரை அடைய முடியவில்லை.",
    networkError: "நெட்வொர்க் பிழை",
    tryAgain: "மீண்டும் முயற்சிக்கவும்.",
    errorTitle: "பிழை",
    recalcFailed: "மறு கணக்கீடு தோல்வி",
    emptyResponse: "உதவியாளர் பதில் இல்லை.",
    // Ollama / AI status
    ollamaUnavailable: "AI உதவியாளர் தற்போது கிடைக்கவில்லை. Ollama சேவை இயங்குகிறதா என்பதை சரிபார்த்து மீண்டும் முயற்சிக்கவும்.",
    aiThinking: "யோசிக்கிறேன்...",
    retrying: "மீண்டும் முயற்சிக்கிறேன்...",
    // Location picker & farm location strings
    myFarmLocation: "எனது பண்ணை இருப்பிடம்",
    useCurrentGps: "தற்போதைய GPS பயன்படுத்து",
    changeLocation: "இருப்பிடம் மாற்று",
    searchLocation: "மாவட்டம் / தாலுகா / கிராமம் தேடவும்...",
    search: "தேடு",
    selectedFarm: "தேர்ந்தெடுக்கப்பட்ட பண்ணை",
    village: "கிராமம்",
    saveFarmLocation: "பண்ணை இருப்பிடத்தை சேமி",
    farmLocationSaved: "பண்ணை இருப்பிடம் வெற்றிகரமாக சேமிக்கப்பட்டது!",
    gpsRestored: "GPS இருப்பிடம் மீட்கப்பட்டது",
    currentGps: "தற்போதைய GPS",
    savedFarm: "சேமிக்கப்பட்ட பண்ணை",
    customSelected: "தேர்ந்தெடுக்கப்பட்ட இடம்",
    lat: "அட்சரேகை",
    lon: "தீர்க்கரேகை",
    // Confidence bands
    standard: "தரமானது",
    high: "உயர்",
    excellent: "மிகச் சிறந்தது",
    // Marketplace
    market: "சந்தை",
    marketDesc: "வாங்குபவர் & விற்பவரை நேரடியாக இணைக்கவும். தரகர் இல்லாமல் — நியாயமான விலை.",
    iAmFarmer: "நான் விவசாயி",
    iAmBuyer: "நான் வாங்குபவர்",
    sellMyCrop: "என் பயிரை விற்க",
    wantToBuy: "பயிர்கள் வாங்க",
    sellerPortal: "விற்பவர் பகுதி",
    buyerPortal: "வாங்குபவர் பகுதி",
    newReg: "புதிய பதிவு",
    viewExisting: "பதிவுகளை பார்க்க",
    registerSeller: "விற்பவராக பதிவு",
    registerBuyer: "வாங்குபவராக பதிவு",
    sellerRegSub: "உங்கள் விவரங்களை நிரப்பி சந்தையில் பட்டியலிடுங்கள்",
    buyerRegSub: "என்ன வேண்டும் என்று சொல்லுங்கள், சிறந்த விற்பவரை நாங்கள் கண்டுபிடிப்போம்",
    lblName: "பெயர் *",
    lblPhone: "தொலைபேசி எண் *",
    lblCrop: "பயிர் தேர்வு *",
    lblCropNeed: "தேவையான பயிர் *",
    lblQty: "அளவு (கிலோ) *",
    lblQtyNeed: "தேவையான அளவு (கிலோ) *",
    lblPrice: "விற்பனை விலை (₹/கிலோ) *",
    lblBudget: "பட்ஜெட் (₹/கிலோ) *",
    lblState: "மாநிலம் *",
    lblDistrict: "மாவட்டம் *",
    lblCity: "நகரம் / ஊர் *",
    lblVillage: "கிராமம் (விருப்பம்)",
    lblNote: "குறிப்பு (விருப்பம்)",
    btnDetectLoc: "📍 என் இடம் கண்டறி",
    btnRegSeller: "✅ பதிவு செய்",
    btnRegBuyer: "✅ பதிவு செய்",
    btnRefresh: "🔄 புதுப்பி",
    btnFindBuyers: "🔍 வாங்குபவர் தேடு",
    btnFindSellers: "🔍 விற்பவர் தேடு",
    existingSellers: "பதிவான விற்பவர்கள்",
    existingBuyers: "பதிவான வாங்குபவர்கள்",
    noSellers: "இன்னும் விற்பவர் இல்லை",
    noBuyers: "இன்னும் வாங்குபவர் இல்லை",
    selectState: "மாநிலம் தேர்வு…",
    selectDistrict: "மாவட்டம் தேர்வு…",
    selectStatefirst: "முதலில் மாநிலம் தேர்வு…",
    selectCrop: "பயிர் தேர்வு…",
    searchByName: "பெயர் அல்லது பயிர் மூலம் தேடு...",
    locDetecting: "📍 இடம் கண்டறிகிறது…",
    locDenied: "⚠ GPS அனுமதி தேவை — கைமுறையாக நிரப்பவும்",
    locError: "⚠ இடம் கண்டறிய முடியவில்லை",
    aiMatchTitle: "AI கணக்கிடுகிறது…",
    aiMatchSub: "அரசு விலை, தூரம், நியாயமான விலை கணக்கிடுகிறது",
    bestSellerFound: "✅ சிறந்த விற்பவர் கிடைத்தது",
    buyersFound: "🎯 வாங்குபவர் கிடைத்தது",
    noMatch: "❌ பொருத்தம் இல்லை",
    finalPrice: "💵 இறுதி விலை",
    perKg: "ஒரு கிலோ",
    callNow: "📞 அழைக்கவும்",
    govtRefPrice: "📊 அரசு குறிப்பு விலை",
    aiRec: "🤖 AI பரிந்துரை",
    todayPrice: "📊 இன்றைய சந்தை விலை",
    suggestedRange: "💡 பரிந்துரை விலை",
    kmAway: "கி.மீ",
    scoreLabel: "மதிப்பீடு",
    distLabel: "தூரம்",
    stockLabel: "இருப்பு",
    needsLabel: "தேவை",
    budgetLabel: "பட்ஜெட்",
    budgetOk: "✓ பட்ஜெட்டுக்குள்",
    budgetTight: "⚠ பட்ஜெட் குறைவு",
    statSellers: "விற்பவர்",
    statBuyers: "வாங்குபவர்",
    statMatches: "பொருத்தங்கள்",
    mktHeroBadge: "🌾 AI வேளாண் சந்தை",
    mktHeroTitle1: "இணைக்கவும். வர்த்தகம்.",
    mktHeroTitle2: "நியாயமான விலை.",
    mktHeroSub: "தரகர் இல்லாமல் — நேரடி தொடர்பு — அரசு விலை அடிப்படையில் AI கணக்கீடு",
  },
} as const;

export type Lang = keyof typeof dict;
export type TKey = keyof typeof dict["en"];

type Ctx = {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: (k: TKey) => string;
};

const I18nContext = createContext<Ctx | null>(null);
const STORAGE_KEY = "agri-ai-lang";

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => {
    if (typeof window === "undefined") return "en";
    return (localStorage.getItem(STORAGE_KEY) as Lang) || "en";
  });

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, lang);
    document.documentElement.lang = lang;
  }, [lang]);

  const setLang = (l: Lang) => setLangState(l);
  const t = (k: TKey) => dict[lang][k] ?? dict.en[k] ?? k;

  return <I18nContext.Provider value={{ lang, setLang, t }}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used within I18nProvider");
  return ctx;
}

// ── Crop Recommendation Reason Localization Map ──────────────────────────────
// Maps known English reason strings (output by the recommendation engine)
// to their Tamil equivalents. Used by CropResult.tsx for frontend-only localization.
// Do NOT modify the recommendation engine to produce these strings differently.

export const REASON_MAP_EN_TO_TA: Record<string, string> = {
  // Climate & soil fit
  "has a standard climate fit under the current conditions.": "தற்போதைய வானிலை நிலைகளில் நிலையான காலநிலை பொருத்தம் உள்ளது.",
  "has a strong climate fit under the current conditions.": "தற்போதைய வானிலை நிலைகளில் சிறந்த காலநிலை பொருத்தம் உள்ளது.",
  "has an excellent climate fit under the current conditions.": "தற்போதைய வானிலை நிலைகளில் மிகச் சிறந்த காலநிலை பொருத்தம் உள்ளது.",
  // Soil type matching
  "matches the detected soil context of Red Sandy Loam.": "கண்டறியப்பட்ட சிவப்பு மணல் வண்டல் மண்ணுக்கு பொருத்தமானது.",
  "matches the detected soil context of Black Soil.": "கண்டறியப்பட்ட கருப்பு மண்ணுக்கு பொருத்தமானது.",
  "matches the detected soil context of Red Soil.": "கண்டறியப்பட்ட சிவப்பு மண்ணுக்கு பொருத்தமானது.",
  "matches the detected soil context of Loamy Soil.": "கண்டறியப்பட்ட வண்டல் மண்ணுக்கு பொருத்தமானது.",
  "matches the detected soil context of Clay Soil.": "கண்டறியப்பட்ட களிமண்ணுக்கு பொருத்தமானது.",
  "matches the detected soil context of Sandy Soil.": "கண்டறியப்பட்ட மணல் மண்ணுக்கு பொருத்தமானது.",
  "matches the detected soil context of Alluvial Soil.": "கண்டறியப்பட்ட வண்டல் மண்ணுக்கு பொருத்தமானது.",
  "matches the detected soil context of Laterite Soil.": "கண்டறியப்பட்ட சேற்று மண்ணுக்கு பொருத்தமானது.",
  "matches the detected soil context of Red Loam.": "கண்டறியப்பட்ட சிவப்பு வண்டல் மண்ணுக்கு பொருத்தமானது.",
  // Rainfall / irrigation
  "Effective rainfall includes irrigation compensation from Borewell / Open Well infrastructure.": "குழாய் கிணறு / திறந்த கிணறு உள்கட்டமைப்பிலிருந்து பாசன இழப்பீடு உட்பட பயனுள்ள மழைப்பொழிவு கணக்கிடப்பட்டுள்ளது.",
  "Effective rainfall includes irrigation compensation from Canal infrastructure.": "கால்வாய் பாசன இழப்பீடு உட்பட பயனுள்ள மழைப்பொழிவு கணக்கிடப்பட்டுள்ளது.",
  "Effective rainfall includes irrigation compensation from Tank infrastructure.": "ஏரி பாசன இழப்பீடு உட்பட பயனுள்ள மழைப்பொழிவு கணக்கிடப்பட்டுள்ளது.",
  "Effective rainfall includes irrigation compensation from River infrastructure.": "ஆற்று பாசன இழப்பீடு உட்பட பயனுள்ள மழைப்பொழிவு கணக்கிடப்பட்டுள்ளது.",
  "Effective rainfall includes irrigation compensation from Drip infrastructure.": "சொட்டு நீர்பாசன இழப்பீடு உட்பட பயனுள்ள மழைப்பொழிவு கணக்கிடப்பட்டுள்ளது.",
  // Water compatibility score lines intentionally removed — not shown in UI
  // Historical commonality
  "This crop is historically common in Coimbatore dryland systems.": "இந்தப் பயிர் கோயம்புத்தூர் வறண்ட நில விவசாய முறைகளில் பாரம்பரியமாக சாகுபடி செய்யப்படுகிறது.",
  "This crop is historically common in this region.": "இந்தப் பயிர் இந்த பகுதியில் பாரம்பரியமாக சாகுபடி செய்யப்படுகிறது.",
  "This crop is commonly grown in this district.": "இந்தப் பயிர் இந்த மாவட்டத்தில் பொதுவாக சாகுபடி செய்யப்படுகிறது.",
  // Season suitability
  "This crop is well suited for the current season.": "இந்தப் பயிர் தற்போதைய பருவத்திற்கு மிகவும் ஏற்றது.",
  "This crop is moderately suited for the current season.": "இந்தப் பயிர் தற்போதைய பருவத்திற்கு மிதமாக ஏற்றது.",
  "This crop can be grown during this season with proper irrigation.": "சரியான பாசனத்துடன் இந்தப் பருவத்தில் இந்தப் பயிரை சாகுபடி செய்யலாம்.",
  // Profitability
  "High profit potential based on current market prices.": "தற்போதைய சந்தை விலை அடிப்படையில் அதிக லாப வாய்ப்பு உள்ளது.",
  "Good profit potential based on local market prices.": "உள்ளூர் சந்தை விலை அடிப்படையில் நல்ல லாப வாய்ப்பு உள்ளது.",
  "Moderate profit expected based on current conditions.": "தற்போதைய நிலையில் மிதமான லாபம் எதிர்பார்க்கலாம்.",
  // NPK / soil nutrients
  "Soil nitrogen levels are suitable for this crop.": "மண்ணில் தழைச்சத்து அளவு இந்தப் பயிருக்கு ஏற்றதாக உள்ளது.",
  "Soil phosphorus levels support healthy growth.": "மண்ணில் மணிச்சத்து அளவு ஆரோக்கியமான வளர்ச்சியை ஆதரிக்கிறது.",
  "Soil potassium is within optimal range.": "மண்ணில் சாம்பல்சத்து உகந்த அளவில் உள்ளது.",
  // Generic positives
  "Suitable for dryland farming.": "வறண்ட நில விவசாயத்திற்கு ஏற்றது.",
  "Suitable for irrigated farming.": "நீர்ப்பாசன விவசாயத்திற்கு ஏற்றது.",
  "Low water requirement crop.": "குறைந்த நீர் தேவை கொண்ட பயிர்.",
  "Medium water requirement crop.": "மிதமான நீர் தேவை கொண்ட பயிர்.",
  "High market demand in this region.": "இந்த பகுதியில் அதிக சந்தை தேவை உள்ளது.",
  "Good yield potential in this soil type.": "இந்த மண் வகையில் நல்ல மகசூல் வாய்ப்பு உள்ளது.",
};

// ── Global Crop Name Localization Map ────────────────────────────────────────
export const CROP_NAME_MAP: Record<string, { en: string; ta: string }> = {
  groundnut:    { en: "Groundnut",   ta: "நிலக்கடலை" },
  "ground nut": { en: "Groundnut",   ta: "நிலக்கடலை" },
  sorghum:      { en: "Sorghum",     ta: "சோளம்" },
  "black gram": { en: "Black Gram",  ta: "உளுந்து" },
  blackgram:    { en: "Black Gram",  ta: "உளுந்து" },
  maize:        { en: "Maize",       ta: "மக்காச்சோளம்" },
  corn:         { en: "Maize",       ta: "மக்காச்சோளம்" },
  paddy:        { en: "Paddy",       ta: "நெல்" },
  rice:         { en: "Paddy",       ta: "நெல்" },
  cotton:       { en: "Cotton",      ta: "பருத்தி" },
  sugarcane:    { en: "Sugarcane",   ta: "கரும்பு" },
  banana:       { en: "Banana",      ta: "வாழை" },
  coconut:      { en: "Coconut",     ta: "தென்னை" },
  chilli:       { en: "Chilli",      ta: "மிளகாய்" },
  chili:        { en: "Chilli",      ta: "மிளகாய்" },
  tomato:       { en: "Tomato",      ta: "தக்காளி" },
  brinjal:      { en: "Brinjal",     ta: "கத்தரிக்காய்" },
  eggplant:     { en: "Brinjal",     ta: "கத்தரிக்காய்" },
  radish:       { en: "Radish",      ta: "முள்ளங்கி" },
  cauliflower:  { en: "Cauliflower", ta: "காலிபிளவர்" },
  cabbage:      { en: "Cabbage",     ta: "முட்டைக்கோஸ்" },
  potato:       { en: "Potato",      ta: "உருளைக்கிழங்கு" },
  apple:        { en: "Apple",       ta: "ஆப்பிள்" },
  citrus:       { en: "Citrus",      ta: "எலுமிச்சை" },
  jasmine:      { en: "Jasmine",     ta: "மல்லிகை" },
  moringa:      { en: "Moringa",     ta: "முருங்கை" },
  mango:        { en: "Mango",       ta: "மாம்பழம்" },
  turmeric:     { en: "Turmeric",    ta: "மஞ்சள்" },
  onion:        { en: "Onion",       ta: "வெங்காயம்" },
  coriander:    { en: "Coriander",   ta: "கொத்தமல்லி" },
  safflower:    { en: "Safflower",   ta: "குசும்பை" },
  sunflower:    { en: "Sunflower",   ta: "சூரியகாந்தி" },
  bhendi:       { en: "Bhendi",      ta: "வெண்டைக்காய்" },
  okra:         { en: "Bhendi",      ta: "வெண்டைக்காய்" },
  greengram:    { en: "Green Gram",  ta: "பாசிப்பயறு" },
  "green gram": { en: "Green Gram",  ta: "பாசிப்பயறு" },
  redgram:      { en: "Red Gram",    ta: "துவரை" },
  "red gram":   { en: "Red Gram",    ta: "துவரை" },
  cowpea:       { en: "Cowpea",      ta: "தட்டப்பயறு" },
  horsegram:    { en: "Horse Gram",  ta: "கொள்ளு" },
  tapioca:      { en: "Tapioca",     ta: "மரவள்ளிக்கிழங்கு" },
  ragi:         { en: "Ragi",        ta: "கேழ்வரகு (ராகி)" },
  cumbu:        { en: "Cumbu",       ta: "கம்பு" },
  bajra:        { en: "Bajra",       ta: "கம்பு" },
  wheat:        { en: "Wheat",       ta: "கோதுமை" }
};

export const DISTRICT_MAP: Record<string, { en: string; ta: string }> = {
  "coimbatore": { en: "Coimbatore", ta: "கோயம்புத்தூர்" },
  "ariyalur": { en: "Ariyalur", ta: "அரியலூர்" },
  "chengalpattu": { en: "Chengalpattu", ta: "செங்கல்பட்டு" },
  "chennai": { en: "Chennai", ta: "சென்னை" },
  "cuddalore": { en: "Cuddalore", ta: "கடலூர்" },
  "dharmapuri": { en: "Dharmapuri", ta: "தருமபுரி" },
  "dindigul": { en: "Dindigul", ta: "திண்டுக்கல்" },
  "erode": { en: "Erode", ta: "ஈரோடு" },
  "kallakurichi": { en: "Kallakurichi", ta: "கள்ளக்குறிச்சி" },
  "kanchipuram": { en: "Kanchipuram", ta: "காஞ்சிபுரம்" },
  "kanyakumari": { en: "Kanyakumari", ta: "கன்னியாகுமரி" },
  "karur": { en: "Karur", ta: "கரூர்" },
  "krishnagiri": { en: "Krishnagiri", ta: "கிருஷ்ணகிரி" },
  "madurai": { en: "Madurai", ta: "மதுரை" },
  "mayiladuthurai": { en: "Mayiladuthurai", ta: "மயிலாடுதுறை" },
  "nagapattinam": { en: "Nagapattinam", ta: "நாகப்பட்டினம்" },
  "namakkal": { en: "Namakkal", ta: "நாமக்கல்" },
  "perambalur": { en: "Perambalur", ta: "பெரம்பலூர்" },
  "pudukkottai": { en: "Pudukkottai", ta: "புதுக்கோட்டை" },
  "ramanathapuram": { en: "Ramanathapuram", ta: "இராமநாதபுரம்" },
  "salem": { en: "Salem", ta: "சேலம்" },
  "ranipet": { en: "Ranipet", ta: "இராணிப்பேட்டை" },
  "sivaganga": { en: "Sivaganga", ta: "சிவகங்கை" },
  "sivagangai": { en: "Sivaganga", ta: "சிவகங்கை" },
  "tenkasi": { en: "Tenkasi", ta: "தென்காசி" },
  "thanjavur": { en: "Thanjavur", ta: "தஞ்சாவூர்" },
  "theni": { en: "Theni", ta: "தேனி" },
  "the nilgiris": { en: "The Nilgiris", ta: "நீலகிரி" },
  "nilgiris": { en: "The Nilgiris", ta: "நீலகிரி" },
  "thoothukudi": { en: "Thoothukudi", ta: "தூத்துக்குடி" },
  "tiruchirappalli": { en: "Tiruchirappalli", ta: "திருச்சிராப்பள்ளி" },
  "tirunelveli": { en: "Tirunelveli", ta: "திருநெல்வேலி" },
  "tirupathur": { en: "Tirupathur", ta: "திருப்பத்தூர்" },
  "tiruppur": { en: "Tiruppur", ta: "திருப்பூர்" },
  "tiruvallur": { en: "Tiruvallur", ta: "திருவள்ளூர்" },
  "tiruvannamalai": { en: "Tiruvannamalai", ta: "திருவண்ணாமலை" },
  "tiruvarur": { en: "Tiruvarur", ta: "திருவாரூர்" },
  "vellore": { en: "Vellore", ta: "வேலூர்" },
  "viluppuram": { en: "Viluppuram", ta: "விழுப்புரம்" },
  "virudhunagar": { en: "Virudhunagar", ta: "விருதுநகர்" }
};

export const TALUK_MAP: Record<string, { en: string; ta: string }> = {
  "perur": { en: "Perur", ta: "பேரூர்" },
  "coimbatore north": { en: "Coimbatore North", ta: "வடக்கு கோயம்புத்தூர்" },
  "coimbatore south": { en: "Coimbatore South", ta: "தெற்கு கோயம்புத்தூர்" },
  "mettupalayam": { en: "Mettupalayam", ta: "மேட்டுப்பாளையம்" },
  "pollachi": { en: "Pollachi", ta: "பொள்ளாச்சி" },
  "sulur": { en: "Sulur", ta: "சூலூர்" },
  "valparai": { en: "Valparai", ta: "வால்பாறை" },
  "kinathukadavu": { en: "Kinathukadavu", ta: "கிணத்துக்கடவு" },
  "annur": { en: "Annur", ta: "அன்னூர்" },
  "madukkarai": { en: "Madukkarai", ta: "மதுக்கரை" },
};

export function localizeCropName(crop: string, lang: Lang): string {
  if (!crop) return "";
  const key = crop.toLowerCase().trim();
  const found = CROP_NAME_MAP[key];
  if (found) {
    return lang === "ta" ? found.ta : found.en;
  }
  return crop;
}

export function localizeTract(tract: string, lang: Lang): string {
  if (!tract) return "";
  if (lang !== "ta") return tract;

  const parts = tract.split("-").map(p => p.trim());
  if (parts.length < 2) return tract;

  const talukPart = parts[0];
  const typePart = parts[1];

  const locTaluk = TALUK_MAP[talukPart.toLowerCase()]?.ta || talukPart;

  let locType = typePart;
  let zoneStr = "";
  const zoneMatch = typePart.match(/\(Zone\s+(\d+)\)/i);
  if (zoneMatch) {
    zoneStr = ` (மண்டலம் ${zoneMatch[1]})`;
    locType = typePart.replace(zoneMatch[0], "").trim();
  }

  const typeLower = locType.toLowerCase().trim();
  let locTypeName = locType;
  if (typeLower.includes("dryland / semi-arid")) {
    locTypeName = "வானாவாரி / வறண்ட நிலப் பகுதி";
  } else if (typeLower.includes("dryland / rainfed")) {
    locTypeName = "வானாவாரி / மழையூட்டப்பட்ட நிலப் பகுதி";
  } else if (typeLower.includes("black soil")) {
    locTypeName = "கரிசல் மண் பகுதி";
  } else if (typeLower.includes("garden land / well irrigated")) {
    locTypeName = "தோட்ட மண் / கிணற்றுப் பாசனப் பகுதி";
  } else if (typeLower.includes("wetland / lowland")) {
    locTypeName = "நன்செய் / தாழ்நிலப் பகுதி";
  }

  return `${locTaluk} - ${locTypeName}${zoneStr}`;
}

export function localizePlace(place: string, lang: Lang): string {
  if (!place) return "";
  if (lang !== "ta") return place;

  const key = place.toLowerCase().trim();
  if (DISTRICT_MAP[key]) return DISTRICT_MAP[key].ta;
  if (TALUK_MAP[key]) return TALUK_MAP[key].ta;

  const parts = place.split(",").map(p => {
    const pk = p.trim().toLowerCase();
    if (DISTRICT_MAP[pk]) return DISTRICT_MAP[pk].ta;
    if (TALUK_MAP[pk]) return TALUK_MAP[pk].ta;
    if (pk.includes("zone")) return localizeTract(p.trim(), lang);
    return p.trim();
  });
  return parts.join(", ");
}

export function localizeDiseaseName(disease: string, lang: Lang): string {
  if (!disease) return "";
  if (lang !== "ta") return disease;
  const key = disease.toLowerCase().trim();
  const maps: Record<string, string> = {
    "black leaf spot": "கருப்பு இலைப்புள்ளி நோய்",
    "yellow sigatoka": "மஞ்சள் சிகடோகா நோய்",
    "panama wilt": "பனாமா வாடல் நோய்",
    "bunchy top": "முடிச்சு நுனி நோய்",
    "anthracnose": "ஆந்த்ராக்னஸ் (கருகல் நோய்)",
    "late blight": "பின்தங்கிய கருகல் நோய்",
    "early blight": "முன்னோடி கருகல் நோய்",
    "leaf spot": "இலைப்புள்ளி நோய்",
    "powdery mildew": "சாம்பல் நோய்",
    "rust": "துரு நோய்",
    "yellow leaf curl": "மஞ்சள் இலை சுருள் நோய்",
    "mosaic": "மொசைக் வைரஸ் நோய்",
    "healthy": "ஆரோக்கியமானது",
    "blast": "குலை நோய்",
    "sheath blight": "உறை கருகல் நோய்",
    "brown spot": "பழுப்பு புள்ளி நோய்",
    "stem rot": "தண்டு அழுகல் நோய்",
    "damping off": "நாற்று அழுகல் நோய்",
    "bud rot": "குருத்து அழுகல் நோய்",
    "root rot": "வேர் அழுகல் நோய்",
  };
  
  if (maps[key]) return maps[key];
  for (const [k, v] of Object.entries(maps)) {
    if (key.includes(k)) return v;
  }
  return disease;
}

export function localizeWeatherStatus(status: string, lang: Lang): string {
  if (!status) return "";
  if (lang !== "ta") return status;
  const key = status.toLowerCase().trim();
  const maps: Record<string, string> = {
    "clear": "தெளிவான வானம்",
    "rainy": "மழை",
    "cloudy": "மேகமூட்டம்",
    "sunny": "வெயில்",
    "windy": "காற்று",
    "humid": "ஈரப்பதம்",
    "overcast": "மந்தமான வானம்",
    "mist": "பனிமூட்டம்",
    "fog": "அடர்ந்த பனிமூட்டம்"
  };
  return maps[key] ?? status;
}

export function localizeMessageContent(content: string, lang: Lang): string {
  if (!content || lang !== "ta") return content;

  let result = content;

  const HEADING_MAP_EN_TO_TA: Record<string, string> = {
    "Natural/Organic Control:": "இயற்கை கட்டுப்பாடு:",
    "Natural/Organic:": "இயற்கை கட்டுப்பாடு:",
    "Natural Control:": "இயற்கை கட்டுப்பாடு:",
    "Organic Solution:": "இயற்கை தீர்வு:",
    "Chemical Control:": "இரசாயன கட்டுப்பாடு:",
    "Chemical Treatment:": "இரசாயன சிகிச்சை:",
    "Chemical Solution:": "இரசாயன தீர்வு:",
    "Prevention Methods:": "தடுப்பு முறைகள்:",
    "Prevention:": "தடுப்பு முறைகள்:",
    "Symptoms:": "அறிகுறிகள்:",
    "Cause:": "காரணம்:",
    "Detected Disease/Pest:": "கண்டறியப்பட்ட நோய்/பூச்சி:",
    "Detected Disease:": "கண்டறியப்பட்ட நோய்:",
    "Detected Pest:": "கண்டறியப்பட்ட பூச்சி:",
  };
  for (const [key, taVal] of Object.entries(HEADING_MAP_EN_TO_TA)) {
    const regex = new RegExp(key.replace(/[-\/\\^$*+?.()|[\]{}]/g, '\\$&'), 'gi');
    result = result.replace(regex, taVal);
  }

  const DISEASE_NAME_MAP_EN_TO_TA: Record<string, string> = {
    "hornworms": "கொம்பு புழு",
    "caterpillar": "இலைத்தின்னும் புழு / கம்பளிப்புழு",
    "catterpillar": "இலைத்தின்னும் புழு / கம்பளிப்புழு",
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
    "yellow leaf curl virus": "மஞ்சள் இலை சுருள் வைரஸ்",
    "yellow leaf curl": "மஞ்சள் இலை சுருள் நோய்",
    "mosaic virus": "தேமல் வைரஸ்",
    "citrus canker": "எலுமிச்சை கேங்கர் நோய்",
    "stink bugs": "வண்டு பூச்சி",
    "beetle": "வண்டு",
    "moth": "அந்துப்பூச்சி",
    "healthy": "ஆரோக்கியமானது",
    "shot hole": "துளை விழுதல் நோய்",
    "black leaf spot": "கருப்பு இலைப்புள்ளி நோய்",
    "yellow sigatoka": "மஞ்சள் சிகடோகா நோய்",
    "anthracnose": "ஆந்த்ராக்னஸ் (கருகல் நோய்)",
    "late blight": "பின்தங்கிய கருகல் நோய்",
    "early blight": "முன்னோடி கருகல் நோய்",
    "leaf spot": "இலைப்புள்ளி நோய்",
    "rust": "துரு நோய்"
  };
  for (const [key, taVal] of Object.entries(DISEASE_NAME_MAP_EN_TO_TA)) {
    const regex = new RegExp(`\\b${key.replace(/[-\/\\^$*+?.()|[\]{}]/g, '\\$&')}\\b`, 'gi');
    result = result.replace(regex, taVal);
  }

  for (const [key, map] of Object.entries(CROP_NAME_MAP)) {
    const regex = new RegExp(`\\b${key.replace(/[-\/\\^$*+?.()|[\]{}]/g, '\\$&')}\\b`, 'gi');
    result = result.replace(regex, map.ta);
  }

  for (const [key, map] of Object.entries(DISTRICT_MAP)) {
    const regex = new RegExp(`\\b${key.replace(/[-\/\\^$*+?.()|[\]{}]/g, '\\$&')}\\b`, 'gi');
    result = result.replace(regex, map.ta);
  }

  for (const [key, map] of Object.entries(TALUK_MAP)) {
    const regex = new RegExp(`\\b${key.replace(/[-\/\\^$*+?.()|[\]{}]/g, '\\$&')}\\b`, 'gi');
    result = result.replace(regex, map.ta);
  }

  const SOIL_MAP_EN_TO_TA: Record<string, string> = {
    "deep red loam": "ஆழமான சிவப்பு வண்டல் மண்",
    "red sandy loam": "செம்மண் கலந்த மணற்பாங்கான மண்",
    "black cotton soil": "கரிசல் மண்",
    "red calcareous": "சுண்ணாம்பு சிவப்பு மண்",
    "peaty forest soil": "சதுப்பு காடு மண்",
    "laterite soil": "சரளை மண்",
    "alluvial soil": "வண்டல் மண்",
    "coastal sandy": "கடலோர மணல் மண்",
    "sandy soil": "மணல் மண்",
    "loamy soil": "வண்டல் மண்",
    "silty soil": "சேற்று மண்",
    "peaty soil": "சதுப்பு மண்",
    "saline soil": "உப்பு மண்",
    "black soil": "கரிசல் மண்",
    "red loam": "சிவப்பு வண்டல் மண்",
    "clay soil": "களிமண்"
  };
  for (const [key, taVal] of Object.entries(SOIL_MAP_EN_TO_TA)) {
    const regex = new RegExp(`\\b${key.replace(/[-\/\\^$*+?.()|[\]{}]/g, '\\$&')}\\b`, 'gi');
    result = result.replace(regex, taVal);
  }

  return result;
}

/**
 * Translate a crop recommendation reason string to Tamil.
 * Uses substring/partial matching so that crop-prefixed reasons also match.
 * Falls back to the original English string if no match is found.
 */
// Sentences that should never be displayed in any language
const SUPPRESSED_REASON_PATTERNS = [
  /Water compatibility score is \d+\.\d+\./i,
];

export function localizeReason(reason: string, lang: Lang): string {
  // Suppress specific sentences regardless of language
  if (SUPPRESSED_REASON_PATTERNS.some(p => p.test(reason))) return "";

  if (lang !== "ta") return reason;

  let result = reason;

  // 1. Try mapping the English reason suffixes (REASON_MAP_EN_TO_TA)
  let matched = false;
  for (const [en, ta] of Object.entries(REASON_MAP_EN_TO_TA)) {
    if (reason.includes(en)) {
      const idx = reason.indexOf(en);
      const rawPrefix = reason.slice(0, idx).trim();
      const locPrefix = rawPrefix ? localizeCropName(rawPrefix, lang) : "";
      result = locPrefix ? `${locPrefix} ${ta}` : ta;
      matched = true;
      break;
    }
  }

  // 2. Fallback prefix/word replacement
  if (!matched) {
    const words = result.split(" ");
    if (words.length > 0 && CROP_NAME_MAP[words[0].toLowerCase()]) {
      words[0] = localizeCropName(words[0], lang);
      result = words.join(" ");
    }
  }

  // 3. Dynamic sub-dictionary for residual English terms
  const INFRA_MAP: Record<string, string> = {
    "Rainfed / Village Tank": "மழையூட்டப்பட்ட / கிராமத்துக் குளம்",
    "Borewell": "குழாய் கிணறு",
    "Canal": "கால்வாய்",
    "Open Well": "திறந்த கிணறு",
    "Tank": "குளம்/ஏரி",
    "River": "ஆறு",
    "Drip": "சொட்டு நீர்",
    "infrastructure": "உள்கட்டமைப்பு",
    "Effective rainfall includes irrigation compensation from": "பாசன இழப்பீடு உட்பட பயனுள்ள மழைப்பொழிவு",
    "matches the detected soil context of": "கண்டறியப்பட்ட மண்ணுக்கு பொருத்தமானது",
  };
  for (const [en, ta] of Object.entries(INFRA_MAP)) {
    const regex = new RegExp(en.replace(/[-\/\\^$*+?.()|[\]{}]/g, '\\$&'), "gi");
    result = result.replace(regex, ta);
  }

  // 4. Translate any leftover crops, districts, and soils
  result = localizeMessageContent(result, lang);

  return result;
}