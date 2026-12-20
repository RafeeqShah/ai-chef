# AI CHEF v5 - Streamlit app (hackathon): step by step OR all on one page
import os, re, io, json, html, base64, hashlib, copy, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import requests
import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI
from PIL import Image

# ======================= SETTINGS =======================
# Change model names HERE only. Check your Groq / Gemini consoles for exact names.
GROQ_VISION_MODEL = "qwen/qwen3.8-27b"        # reads photos
GROQ_TEXT_MODEL = "openai/gpt-oss-120b"       # writes recipes
GROQ_STT_MODEL = "whisper-large-v3-turbo"     # voice -> text
GEMINI_MODEL = "gemini-3.5-flash-lite"        # cross-checker
GROQ_URL = "https://api.groq.com/openai/v1"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"

st.set_page_config(page_title="AI Chef", page_icon="🍳", initial_sidebar_state="collapsed")

# ======================= KEYS AND CLIENTS =======================
def get_key(name):
    mine = st.session_state.get("user_keys", {}).get(name)   # key typed by the visitor (this session only)
    if mine:
        return mine
    if os.environ.get(name):                  # Colab or your own PC
        return os.environ[name]
    try:
        return st.secrets[name]               # Streamlit Cloud secrets
    except Exception:
        return None

def make_client(provider):
    if provider == "groq":
        key, url = get_key("GROQ_API_KEY"), GROQ_URL
    else:
        key, url = get_key("GEMINI_API_KEY"), GEMINI_URL
    if not key:
        return None
    return OpenAI(api_key=key, base_url=url)

def chat(provider, model, messages):
    client = make_client(provider)
    if client is None:
        raise RuntimeError(f"No {provider} key found")
    r = client.chat.completions.create(model=model, messages=messages, temperature=0.4)
    return r.choices[0].message.content or ""

def ask(task, messages):
    # The "switch": each task has a first choice and a backup
    routes = {
        "vision": [("groq", GROQ_VISION_MODEL), ("gemini", GEMINI_MODEL)],
        "text": [("groq", GROQ_TEXT_MODEL), ("gemini", GEMINI_MODEL)],
        "check": [("gemini", GEMINI_MODEL), ("groq", GROQ_TEXT_MODEL)],
    }
    order = routes[task]
    mode = st.session_state.get("mode", "Auto")
    if mode == "Groq only":
        order = [r for r in order if r[0] == "groq"]
    elif mode == "Gemini only":
        order = [("gemini", GEMINI_MODEL)]
    errors = []
    for provider, model in order:
        try:
            return chat(provider, model, messages), f"{provider}: {model}"
        except Exception as e:
            errors.append(f"{provider}: {str(e)[:120]}")
    raise RuntimeError(" | ".join(errors))

def parse_json(text):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = re.sub(r"```(?:json)?", "", text).strip()
    starts = [i for i in (text.find("{"), text.find("[")) if i != -1]
    end = max(text.rfind("}"), text.rfind("]"))
    if not starts or end == -1:
        raise ValueError("No JSON found in answer")
    return json.loads(text[min(starts):end + 1])

def ask_json(task, messages):
    # Ask the AI and read the JSON. If it is broken, ask ONE time for a clean copy.
    text, used = ask(task, messages)
    try:
        return parse_json(text), used
    except Exception:
        fix = messages + [
            {"role": "assistant", "content": text[:12000]},
            {"role": "user", "content": "Your last answer was not valid JSON. Return the SAME content as valid JSON only, "
                                        "no extra text. Do not use double quote characters inside text values, use single quotes."}]
        text2, used = ask(task, fix)
        return parse_json(text2), used

# ======================= LOGIC (plain Python, no AI) =======================
# --- LOGIC START ---
COLOR_WORDS = {"red", "green", "yellow", "orange", "fresh", "raw", "sliced",
               "chopped", "cut", "ripe", "small", "large", "whole", "baby"}
SYNONYMS = {
    "bell pepper": "capsicum", "pepper": "capsicum",
    "leafy green": "lettuce", "leafy greens": "lettuce",
    "okra": "bhindi", "lady finger": "bhindi", "ladyfinger": "bhindi",
    "bitter gourd": "karela", "bitter melon": "karela", "apple gourd": "tinda",
    "colocasia": "arvi", "taro": "arvi", "bottle gourd": "lauki",
    "aubergine": "baingan", "eggplant": "baingan", "brinjal": "baingan",
    "ground meat": "qeema", "minced meat": "qeema", "mince": "qeema",
    "minced beef": "qeema", "beef mince": "qeema", "lamb": "mutton", "goat": "mutton",
    "rice": "chawal", "chickpea": "chana", "lentil": "daal", "pea": "matar",
    "chili pepper": "mirch", "chilli": "mirch", "chili": "mirch", "chily": "mirch", "chilly": "mirch",
    "spinach": "palak", "cauliflower": "gobi", "yogurt": "dahi", "curd": "dahi",
    "garlic": "lehsan", "ginger": "adrak", "coriander": "dhania", "cilantro": "dhania",
    "potato": "aloo", "tomato": "tamatar", "onion": "pyaz",
}
WORD_SYNONYMS = {"potato": "aloo", "tomato": "tamatar", "onion": "pyaz", "garlic": "lehsan",
                 "ginger": "adrak", "spinach": "palak", "chilli": "mirch", "chili": "mirch",
                 "coriander": "dhania", "yogurt": "dahi", "rice": "chawal"}
NO_SINGULAR = {"hummus", "asparagus", "couscous", "citrus", "molasses"}
PANTRY_WORDS = {"salt", "namak", "water", "pani", "haldi", "turmeric", "masala",
                "zeera", "cumin", "powder"}

def singular(word):
    if word in NO_SINGULAR:
        return word
    if word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith("oes"):
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word

def normalize(name):
    name = re.sub(r"[^a-z ]", "", str(name).lower()).strip()
    words = name.split()
    kept = [w for w in words if w not in COLOR_WORDS]
    words = kept if kept else words          # never remove the only word
    full = " ".join(words)
    if full in SYNONYMS:
        return SYNONYMS[full]
    words = [singular(w) for w in words]
    full = " ".join(words)
    if full in SYNONYMS:
        return SYNONYMS[full]
    return " ".join(WORD_SYNONYMS.get(w, w) for w in words)

def clean_names(items):
    seen, out = set(), []
    for x in items:
        if isinstance(x, dict):
            x = x.get("name", "")
        n = normalize(x)
        if n and n not in seen:
            seen.add(n)
            out.append(n)
    return out

def split_text(text):
    parts = re.split(r",|\n|،|\band\b|\baur\b", text.lower())
    return [p.strip() for p in parts if p.strip()]

def same_item(a, b):
    if not a or not b:
        return False
    if a == b or a in b.split() or b in a.split():
        return True
    return (" " in a and a in b) or (" " in b and b in a)

def price_lookup(name, prices):
    words = name.split()
    for key, p in prices.items():
        if key == name or key in words or (" " in key and key in name):
            return p
    return None

def to_float(x, default=0.0):
    try:
        return float(x)
    except Exception:
        return default

def analyze(recipe, have, prices):
    # What must be bought and how much will it cost? (Python does the math, AI does not guess)
    have_n = [normalize(h) for h in have]
    subs = recipe.get("missing", []) or []
    shopping, total = [], 0.0
    for ing in recipe.get("ingredients", []) or []:
        if not isinstance(ing, dict):
            continue
        name = normalize(ing.get("name", ""))
        if not name or set(name.split()) & PANTRY_WORDS:
            continue
        if any(same_item(name, h) for h in have_n):
            continue
        qty = to_float(ing.get("qty_kg"))
        price = price_lookup(name, prices)
        cost = qty * price if (price and qty > 0) else None
        sub = None
        for m in subs:
            if isinstance(m, dict) and same_item(normalize(m.get("name", "")), name):
                sub = m.get("substitute")
        shopping.append({"name": ing.get("name"), "amount": ing.get("amount"), "cost": cost, "sub": sub})
        if cost:
            total += cost
    return shopping, total

def get_steps(recipe):
    # Timer only for "cook" steps that have minutes. Prep steps (cutting, mixing) get none.
    out = []
    for s in recipe.get("steps", []) or []:
        if isinstance(s, str):
            s = {"text": s}
        if not isinstance(s, dict):
            continue
        icon = s.get("icon") or "👩‍🍳"
        if len(str(icon)) > 6:
            icon = "👩‍🍳"
        mins = to_float(s.get("minutes"))
        is_cook = str(s.get("type", "")).lower() == "cook" and mins > 0
        out.append({"icon": icon, "title": s.get("title") or "", "text": s.get("text") or "",
                    "minutes": min(mins, 180) if is_cook else None})
    return out

# approx values per 100 g raw: (kcal, protein g, carbs g, fat g). USDA-style numbers typed by hand:
# the team must check them against USDA FoodData Central before the demo.
NUTRITION = {
    "daal chana": (364, 20, 61, 6), "daal masoor": (353, 26, 60, 1.1), "daal moong": (347, 24, 63, 1.2),
    "daal mash": (341, 25, 59, 1.6), "aloo": (77, 2.0, 17.5, 0.1), "pyaz": (40, 1.1, 9.3, 0.1),
    "tamatar": (18, 0.9, 3.9, 0.2), "chicken": (165, 20, 0, 9), "beef": (200, 19, 0, 14),
    "mutton": (230, 17, 0, 18), "qeema": (220, 18, 0, 16), "fish": (120, 20, 0, 4),
    "egg": (143, 12.6, 0.7, 9.5), "chawal": (360, 6.6, 79, 0.6), "atta": (340, 12, 72, 2),
    "chana": (364, 19, 61, 6), "lobia": (336, 24, 60, 1.3), "oil": (884, 0, 0, 100),
    "ghee": (876, 0.3, 0, 99.5), "dahi": (61, 3.5, 4.7, 3.3), "milk": (61, 3.2, 4.8, 3.3),
    "palak": (23, 2.9, 3.6, 0.4), "bhindi": (33, 1.9, 7.5, 0.2), "karela": (17, 1, 3.7, 0.2),
    "gobi": (25, 1.9, 5, 0.3), "matar": (81, 5.4, 14.5, 0.4), "lauki": (14, 0.6, 3.4, 0.0),
    "baingan": (25, 1, 6, 0.2), "carrot": (41, 0.9, 9.6, 0.2), "cucumber": (15, 0.7, 3.6, 0.1),
    "capsicum": (20, 0.9, 4.6, 0.2), "lehsan": (149, 6.4, 33, 0.5), "adrak": (80, 1.8, 18, 0.8),
    "mirch": (40, 2, 9, 0.2), "arvi": (112, 1.5, 26.5, 0.2), "lemon": (29, 1.1, 9.3, 0.3),
    "dhania": (23, 2.1, 3.7, 0.5), "sugar": (387, 0, 100, 0),
}

def nutr_lookup(name):
    words = name.split()
    for key, v in NUTRITION.items():
        if key == name or key in words or (" " in key and key in name):
            return v
    return None

def calc_nutrition(recipe):
    # Calories and macros per serving, calculated in Python from the table above
    tot, counted, n = [0.0, 0.0, 0.0, 0.0], 0, 0
    for ing in recipe.get("ingredients", []) or []:
        if not isinstance(ing, dict):
            continue
        name = normalize(ing.get("name", ""))
        qty = to_float(ing.get("qty_kg"))
        if not name or qty <= 0:
            continue
        n += 1
        v = nutr_lookup(name)
        if v:
            counted += 1
            for k in range(4):
                tot[k] += v[k] * qty * 10        # qty kg -> g -> per 100 g
    serves = max(1, int(to_float(recipe.get("serves"), 4)))
    return {"kcal": tot[0] / serves, "protein": tot[1] / serves, "carbs": tot[2] / serves,
            "fat": tot[3] / serves, "counted": counted, "total": n}

def goal_feedback(diet, nut):
    # Compare nutrition with the food goal. Simple rules (the team can change the numbers).
    if not nut or nut["counted"] < max(2, nut["total"] // 2):
        return ""
    if "Healthy version" in diet and nut["kcal"] > 600:
        return (f"Healthy goal: about {nut['kcal']:.0f} kcal per serving (calculated by Python). "
                "Make it lighter: less oil or ghee, no deep frying, more vegetables.")
    if "Low calorie" in diet and nut["kcal"] > 500:
        return (f"Low calorie goal: about {nut['kcal']:.0f} kcal per serving (calculated by Python). "
                "Use less oil or ghee and lighter ingredients to get under 500.")
    if "High protein" in diet and nut["protein"] < 25:
        return (f"High protein goal: only about {nut['protein']:.0f} g protein per serving. "
                "Add more protein (chicken, egg, daal) to reach 25 g or more.")
    if "Keto" in diet and nut["carbs"] > 20:
        return (f"Keto goal: about {nut['carbs']:.0f} g carbs per serving. "
                "Remove rice, potato and flour to get under 20 g.")
    return ""

def verify_label(res):
    # Honest labels: only another AI checked it, no recipe book yet
    c, r = res.get("check"), res["recipe"]
    if not c:
        return "fix", "🤷 Not checked (Gemini unavailable)"
    if c.get("real_pakistani_dish") is False or str(c.get("confidence", "")).lower() == "low":
        return "bad", "⚠️ Needs further verification"
    if "adapt" in str(r.get("authenticity", "")).lower():
        return "fix", "🧪 AI-generated variation"
    return "ok", "✅ Plausible traditional variation"
# --- LOGIC END ---

# ======================= DATA FOR BUTTONS =======================
GROUP_TITLES = {"veg": "🥬 Vegetables", "meat": "🍗 Meat and eggs",
                "daal": "🫘 Daal and grains", "basic": "🧂 Basics", "other": "➕ Other (from photo / typed)"}
GROUPS = {
    "veg": ["aloo", "pyaz", "tamatar", "bhindi", "karela", "tinda", "arvi", "baingan", "palak",
            "lauki", "gobi", "matar", "carrot", "cucumber", "capsicum"],
    "meat": ["chicken", "beef", "mutton", "qeema", "fish", "egg"],
    "daal": ["daal chana", "daal masoor", "daal moong", "daal mash", "chana", "lobia", "chawal", "atta"],
    "basic": ["oil", "ghee", "dahi", "adrak", "lehsan", "mirch", "dhania", "lemon", "milk"],
}
UNIT_OPTS = {"oil": ["litre", "kg", "ml"], "ghee": ["kg", "litre", "ml"], "milk": ["litre", "kg", "ml"],
             "dahi": ["kg", "litre", "pao"], "egg": ["pieces", "dozen"],
             "lemon": ["pieces", "kg"], "capsicum": ["pieces", "kg", "pao"]}
EMOJI = {"aloo": "🥔", "pyaz": "🧅", "tamatar": "🍅", "bhindi": "🌿", "karela": "🥒", "tinda": "🟢",
         "arvi": "🟤", "baingan": "🍆", "palak": "🥬", "lauki": "🥒", "gobi": "🥦", "matar": "🟢",
         "carrot": "🥕", "cucumber": "🥒", "capsicum": "🫑", "chicken": "🍗", "beef": "🥩",
         "mutton": "🍖", "qeema": "🥩", "fish": "🐟", "egg": "🥚", "chawal": "🍚", "atta": "🌾",
         "oil": "🫒", "ghee": "🧈", "dahi": "🥛", "milk": "🥛", "adrak": "🫚", "lehsan": "🧄",
         "mirch": "🌶️", "dhania": "🌿", "lemon": "🍋"}
# Short taste lines for the region cards (team: please check these with someone who cooks them)
REGION_INFO = {
    "Punjabi": {"emoji": "🌾", "color": "#e0a030", "taste": "Rich and buttery, big flavours: karahi, saag, lassi."},
    "Peshawari": {"emoji": "🔥", "color": "#c0503a", "taste": "Meat-forward with simple spices: chapli kabab, charsi karahi."},
    "Sindhi": {"emoji": "🌶️", "color": "#d9663a", "taste": "Spicy and tangy: Sindhi biryani, sai bhaji."},
    "Karachi": {"emoji": "🌊", "color": "#3a8fb0", "taste": "Bold masala and street-food energy: biryani, nihari."},
    "Balochi": {"emoji": "🏜️", "color": "#a07a3a", "taste": "Slow-cooked or fire-roasted meat with light spice: sajji."},
    "Kashmiri": {"emoji": "🏔️", "color": "#5a8f6a", "taste": "Aromatic and gentle: yakhni, noon chai."},
}
DISHES = ["Chicken karahi", "Biryani", "Daal chawal", "Aloo gosht", "Nihari", "Haleem",
          "Chapli kabab", "Sarson ka saag", "Qeema", "Bhindi masala", "Palak gosht", "Aloo anday"]
VARIANTS = {"biryani": ["Sindhi", "Karachi", "Hyderabadi", "Saudi-style", "Standard"],
            "karahi": ["Peshawari (charsi)", "Lahori", "Namkeen", "Standard"]}
MEALS = ["Breakfast", "Lunch", "Dinner", "Snack", "Dessert", "Tea time", "Cold and sweet"]
MOODS = ["Light", "Spicy", "Comfort food", "Quick (under 20 min)", "Something new"]
BUDGETS = ["Rs. 500", "Rs. 1000", "Rs. 1500", "Rs. 2000", "Rs. 3000"]
# SAMPLE prices only (not live). The user edits them to match their own market.
DEFAULT_PRICES = [("aloo", 120), ("pyaz", 150), ("tamatar", 200), ("bhindi", 250), ("karela", 200),
                  ("tinda", 250), ("arvi", 300), ("palak", 100), ("lauki", 120), ("gobi", 150),
                  ("matar", 250), ("adrak", 400), ("lehsan", 600), ("mirch", 300), ("chicken", 600),
                  ("beef", 1200), ("mutton", 2200), ("qeema", 1300), ("egg", 320), ("daal chana", 280),
                  ("daal masoor", 300), ("daal moong", 300), ("chawal", 300), ("atta", 130),
                  ("oil", 550), ("ghee", 1000), ("dahi", 220)]
QUICK_EDITS = ["Less spicy", "Cheaper", "No onions", "Healthier (less oil)", "Faster", "Vegetarian"]

# A saved recipe for demo mode (used when internet or API limits fail)
DEMO_RECIPE = {
    "dish": "Chicken Karahi (home style)", "dish_english_for_photo": "Karahi", "region_label": "Punjabi",
    "authenticity": "common home-style", "intro": "A quick, tomatoey karahi that most Pakistani homes know.",
    "time_minutes": 60, "prep_minutes": 15, "cook_minutes": 45, "difficulty": "Easy", "serves": 4,
    "ingredients": [
        {"name": "Chicken", "amount": "1 kg", "qty_kg": 1.0},
        {"name": "Tomatoes", "amount": "half kg", "qty_kg": 0.5},
        {"name": "Cooking oil", "amount": "half cup", "qty_kg": 0.1},
        {"name": "Ginger garlic paste", "amount": "2 chamach", "qty_kg": 0.03},
        {"name": "Green chillies", "amount": "4", "qty_kg": 0.03},
        {"name": "Salt, red chilli powder, zeera, garam masala", "amount": "to taste", "qty_kg": 0}],
    "missing": [{"name": "Ginger garlic paste", "substitute": "crush fresh adrak and lehsan"}],
    "steps": [
        {"icon": "💧", "title": "Wash", "text": "Wash the chicken and drain it well.", "type": "prep", "minutes": None},
        {"icon": "🔥", "title": "Heat oil", "text": "Heat half a cup of oil in a karahi.", "type": "cook", "minutes": 2},
        {"icon": "🍗", "title": "Fry chicken", "text": "Add the chicken and fry on high heat until the colour changes.", "type": "cook", "minutes": 8},
        {"icon": "🧄", "title": "Add paste", "text": "Add ginger garlic paste and fry until the smell is gone.", "type": "cook", "minutes": 2},
        {"icon": "🍅", "title": "Add tomatoes", "text": "Add chopped tomatoes, salt and red chilli. Cook until they break down.", "type": "cook", "minutes": 12},
        {"icon": "🍲", "title": "Cover and cook", "text": "Cover and cook on low heat until the chicken is tender.", "type": "cook", "minutes": 15},
        {"icon": "🥄", "title": "Stir the masala", "text": "Add green chillies and zeera, stir on high heat until the oil separates.", "type": "cook", "minutes": 5},
        {"icon": "🍽️", "title": "Serve", "text": "Garnish with ginger slices and coriander. Serve hot with naan.", "type": "prep", "minutes": None}],
    "tip": "Do not add water. The tomatoes make their own gravy."}

def label(x):
    return f"{EMOJI.get(x, '🍽️')} {str(x).title()}"

def group_of(name):
    for g, lst in GROUPS.items():
        if name in lst:
            return g
    return "other"

# ======================= AGENT 1: INGREDIENTS (photo) =======================
DETECT_PROMPT = """You are looking at a photo of a fridge, kitchen counter or vegetables.
List only RAW cooking ingredients you can clearly see (vegetables, fruit, meat, eggs, dairy, daal, spices, flour).
Do NOT list cooked dishes, drinks, jars, bottles or containers. Do NOT guess what you cannot see.
Use common Pakistani names where suitable (karela, tinda, arvi, bhindi, aloo, pyaz, tamatar).
Reply with JSON only: a list of short names, like ["aloo", "tamatar"]."""

def image_to_data_url(file):
    img = Image.open(file).convert("RGB")
    img.thumbnail((1024, 1024))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

def detect_ingredients(file, double_check):
    url = image_to_data_url(file)
    msgs = [{"role": "user", "content": [
        {"type": "text", "text": DETECT_PROMPT},
        {"type": "image_url", "image_url": {"url": url}}]}]
    text, used = ask("vision", msgs)
    items = parse_json(text)
    if double_check and get_key("GEMINI_API_KEY"):
        try:
            items += parse_json(chat("gemini", GEMINI_MODEL, msgs))
            used += " + gemini check"
        except Exception:
            pass
    return clean_names(items), used

# ======================= VOICE =======================
def transcribe(audio_bytes):
    client = make_client("groq")
    if client is None:
        raise RuntimeError("No Groq key")
    lang = {"Urdu": "ur", "English": "en"}.get(D.get("w_speak", "Urdu"))     # "Auto" = let Whisper guess
    extra = {}
    if lang:
        extra["language"] = lang
    if lang == "ur":
        extra["prompt"] = "یہ اردو میں ہے۔ کھانا، سبزیاں، گوشت، دال، چاول۔"      # hint: this is Urdu, about food
    try:
        r = client.audio.transcriptions.create(model=GROQ_STT_MODEL, file=("voice.wav", audio_bytes), **extra)
    except Exception:
        r = client.audio.transcriptions.create(model=GROQ_STT_MODEL, file=("voice.wav", audio_bytes))
    return r.text

def voice_box(label_text, key):
    audio = st.audio_input(label_text, key=key)
    if audio is None:
        return None, False
    data = audio.getvalue()
    h = hashlib.md5(data).hexdigest()
    fresh = h not in st.session_state.voice_cache
    if fresh:
        try:
            with st.spinner("Listening..."):
                st.session_state.voice_cache[h] = transcribe(data)
        except Exception as e:
            st.error("Could not understand the voice. Please try again. " + str(e)[:100])
            return None, False
    return st.session_state.voice_cache.get(h), fresh

# ======================= AGENTS: CHEF, IDEAS, CHECKER =======================
CHEF_SYSTEM = """You are a friendly Pakistani home chef who cooks ONLY real Pakistani dishes.
Rules:
- Choose a dish that really exists in Pakistani cuisine (traditional, or very common in Pakistani homes). NEVER invent a dish name or a regional claim.
- If the user's ingredients do not fit the requested region, choose the closest REAL Pakistani dish and say so honestly in "intro".
- All meat is halal. Never use pork or alcohol.
- Use the measure style the user asks for. Use local ingredient names.
- Mainly use what the user has. Anything else goes in "missing" with a cheap local substitute.
- Keep steps short and simple: one action per step. Do NOT give calories.
- Salt, water and basic spices (haldi, lal mirch, garam masala, zeera) are always at home: give them qty_kg 0.
- qty_kg = approximate weight in kg of the whole amount used (1 egg = 0.06 kg, 1 litre oil or dahi = 0.9 kg).
- Each step "icon" is ONE emoji that fits the action.
- Step "type" is "cook" ONLY for steps that need heat and waiting time (heating oil, frying, boiling, simmering, dum, cooking the masala). Give every cook step "minutes" (a number). Prep steps (washing, cutting, mixing, marinating) have type "prep" and minutes null.
- "difficulty" is Easy, Medium or Hard.
- Never use double quote characters inside text values. Use single quotes instead.
Reply with JSON only, in exactly this format:
{"dish": "...", "dish_english_for_photo": "...", "region_label": "Punjabi",
 "authenticity": "traditional or common home-style or simple adaptation",
 "intro": "one friendly sentence", "time_minutes": 60, "prep_minutes": 15, "cook_minutes": 45,
 "difficulty": "Easy", "serves": 4,
 "ingredients": [{"name": "...", "amount": "1 pao", "qty_kg": 0.25}],
 "missing": [{"name": "...", "substitute": "..."}],
 "steps": [{"icon": "🔪", "title": "Chop", "text": "...", "type": "prep", "minutes": null},
           {"icon": "🔥", "title": "Fry", "text": "...", "type": "cook", "minutes": 8}],
 "tip": "..."}"""

LANG_RULES = {
    "English": "Write in simple English.",
    "Roman Urdu": "Write all text in simple Roman Urdu (Urdu using English letters).",
    "Urdu": "Write all text in Urdu script.",
}

def build_request(have_text, wish, region, diet, people, spice, language, meal="Any", mood="",
                  units="", budget=None, prices_text="", feedback="", health="Normal", **_ignored):
    text = (f"Ingredients I have: {have_text or 'nothing picked, surprise me with a popular Pakistani dish'}\n"
            f"Dish I want: {wish or 'you choose the best real dish'}\n"
            f"Meal: {meal}\nMood: {mood or 'any'}\n"
            f"Regional style: {region}\nDiet goal: {diet}\n"
            f"People eating: {people}\nSpice level: {spice}\nMeasures: {units or 'pao, kg, katori, chamach'}\n")
    if health == "Healthy":
        text += ("Cooking style: make a HEALTHIER version of the real dish (bake, air-fry or shallow-cook instead of "
                 "deep-frying, less oil and ghee, more vegetables, whole-wheat flour where it fits). In 'intro' say "
                 "honestly how the taste changes. Do not make medical claims.\n")
    else:
        text += "Cooking style: normal, traditional taste.\n"
    if meal == "Cold and sweet":
        text += "Meal 'Cold and sweet' means Pakistani cold or sweet treats such as kulfi, falooda, lassi, phirni or shakes.\n"
    if budget:
        text += (f"Budget for things I must buy: Rs. {budget}. Keep the shopping list inside this budget.\n"
                 f"Market prices (Rs per kg): {prices_text}\n")
    text += (f"{LANG_RULES[language]} Keep JSON keys in English. "
             f"'dish_english_for_photo' must always be the dish name in English.\n")
    if feedback:
        text += f"\nProblems found in your last recipe. Fix them:\n{feedback}\n"
    return [{"role": "system", "content": CHEF_SYSTEM}, {"role": "user", "content": text}]

SUGGEST_SYSTEM = """You are a Pakistani home chef. Suggest 4 different REAL Pakistani dishes the user can cook now.
Prefer dishes that use the ingredients the user has. Never invent a dish name.
Reply with JSON only: a list like
[{"dish": "...", "taste": "short taste description, max 10 words", "time_minutes": 40,
  "difficulty": "Easy", "main_ingredients": ["short simple names, max 8"], "need_to_buy": ["..."]}]
If the user chose a Healthy style, suggest lighter versions and say so in "taste"."""

def suggest_dishes(prefs, budget, prices_text, exclude=None):
    req = build_request(**prefs, budget=budget, prices_text=prices_text)
    user = req[1]["content"]
    if exclude:
        user += "\nDo NOT suggest these again: " + ", ".join(exclude)
    msgs = [{"role": "system", "content": SUGGEST_SYSTEM}, {"role": "user", "content": user}]
    ideas, used = ask_json("text", msgs)
    if isinstance(ideas, dict):
        ideas = ideas.get("dishes") or ideas.get("suggestions") or [ideas]
    return [i for i in ideas if isinstance(i, dict) and i.get("dish")][:4]

CHECK_SYSTEM = """You are a strict checker of Pakistani recipes. Compare the recipe with the user's request.
Check:
1. Is "dish" a REAL dish in Pakistani cuisine? Is the regional label (for example Peshawari) really correct for it? If the dish or the region claim looks invented, say so.
2. Are there ingredients the user does not have that are NOT in "missing"?
3. Does it break the diet goal, an allergy, or halal rules?
4. Are there unsafe or impossible steps, strange amounts, or a wrong cooking order?
If you are not sure, say confidence "low". Do NOT invent facts.
Reply with JSON only:
{"ok": true or false, "real_pakistani_dish": true or false, "confidence": "high or medium or low",
 "problems": ["..."], "fix_instructions": "short instruction for the chef"}"""

def check_recipe(recipe, prefs, budget):
    msgs = [{"role": "system", "content": CHECK_SYSTEM},
            {"role": "user", "content": "User request:\n" + json.dumps(dict(prefs, budget=budget), ensure_ascii=False)
             + "\n\nRecipe:\n" + json.dumps(recipe, ensure_ascii=False)}]
    try:
        result, used = ask_json("check", msgs)
        if isinstance(result, dict):
            result["by"] = used
            return result
    except Exception:
        pass
    return None

def cook(prefs, budget, prices):
    # Chef writes -> Gemini checks -> Python checks budget + nutrition goal -> ONE retry if needed
    prices_text = ", ".join(f"{k} {v:.0f}" for k, v in prices.items())
    recipe, used = ask_json("text", build_request(**prefs, budget=budget, prices_text=prices_text))
    check, feedback = None, []
    if st.session_state.get("do_check", True):
        check = check_recipe(recipe, prefs, budget)
        if check and (not check.get("ok", True) or check.get("real_pakistani_dish") is False):
            feedback.append("; ".join(check.get("problems", [])) + " " + str(check.get("fix_instructions", "")))
    shopping, total = analyze(recipe, prefs["have"], prices)
    if budget and total > budget:
        feedback.append(f"The shopping list costs about Rs. {total:.0f} but the budget is Rs. {budget}. "
                        "Buy fewer or cheaper items, or use smaller amounts. Keep it a real Pakistani dish.")
    goal_note = goal_feedback(prefs["diet"], calc_nutrition(recipe))
    if goal_note:
        feedback.append(goal_note)
    fixed = False
    if feedback:
        recipe, used = ask_json("text", build_request(**prefs, budget=budget, prices_text=prices_text,
                                                      feedback=" ".join(feedback)))
        shopping, total = analyze(recipe, prefs["have"], prices)
        fixed = True
    return {"recipe": recipe, "check": check, "fixed": fixed, "problems": feedback,
            "shopping": shopping, "total": total, "budget": budget, "used": used,
            "nutrition": calc_nutrition(recipe), "prefs": prefs, "prices": prices}

def modify_recipe(res, instruction):
    # Follow-up chat: change the CURRENT recipe (less spicy, serve 6, I don't have onions...)
    msgs = [{"role": "system", "content": CHEF_SYSTEM},
            {"role": "user", "content": "Here is the current recipe (JSON):\n"
             + json.dumps(res["recipe"], ensure_ascii=False)
             + f"\n\nChange it like this: {instruction}\n"
             "Keep it a real Pakistani dish, keep the same language and the same JSON format. Return the full new recipe."}]
    recipe, used = ask_json("text", msgs)
    new = dict(res)
    new["recipe"] = recipe
    new["shopping"], new["total"] = analyze(recipe, res["prefs"]["have"], res["prices"])
    new["nutrition"] = calc_nutrition(recipe)
    new["check"] = check_recipe(recipe, res["prefs"], res["budget"]) if st.session_state.get("do_check", True) else None
    new["fixed"], new["problems"], new["used"] = False, [], used
    return new

# ======================= DISH PHOTO (free, real photos) =======================
def find_photo(dish):
    # Wikipedia gives real photos. LLMs invent fake image links, so we do not ask them.
    for query in (dish, dish + " Pakistani food"):
        try:
            r = requests.get("https://en.wikipedia.org/w/api.php", timeout=8,
                             headers={"User-Agent": "AIChefHackathon/1.0"},
                             params={"action": "query", "generator": "search", "gsrsearch": query,
                                     "gsrlimit": 5, "prop": "pageimages", "piprop": "thumbnail",
                                     "pithumbsize": 700, "format": "json"})
            pages = r.json().get("query", {}).get("pages", {}).values()
            for p in sorted(pages, key=lambda p: p.get("index", 99)):
                if "thumbnail" in p:
                    return p["thumbnail"]["source"]
        except Exception:
            pass
    return None

# ======================= LOOK AND FEEL (soft dark, phone + PC) =======================
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Pacifico&family=Poppins:wght@400;600&display=swap');
.stApp, .stMarkdown p { font-family:'Poppins',sans-serif; }
.block-container { max-width:820px; padding:1rem 1rem 4rem 1rem; }
.hero { background:linear-gradient(135deg,#6b4423,#b4533b); color:#fff7ea; border-radius:24px;
  padding:16px 16px 20px 16px; text-align:center; box-shadow:0 6px 0 #3a2412; margin-bottom:14px; }
.hero h1 { font-family:'Pacifico',cursive; font-size:2.6rem; margin:0; color:#fff7ea; }
.hero p { margin:4px 0 0 0; font-size:1rem; }
.logo { position:relative; width:96px; height:84px; margin:0 auto; }
.pot { position:absolute; bottom:0; left:50%; font-size:3.4rem; transform:translateX(-50%);
  animation:wobble 1.6s ease-in-out infinite; }
.puff { position:absolute; bottom:46px; width:14px; height:14px; border-radius:50%;
  background:rgba(255,255,255,.75); opacity:0; animation:rise 2.4s ease-in infinite; }
.p1 { left:32px; animation-delay:0s; } .p2 { left:48px; animation-delay:.8s; } .p3 { left:62px; animation-delay:1.6s; }
@keyframes rise { 0% { transform:translateY(0) scale(.6); opacity:0; } 30% { opacity:.85; }
  100% { transform:translateY(-40px) scale(1.5); opacity:0; } }
@keyframes wobble { 0%,100% { transform:translateX(-50%) rotate(-5deg); } 50% { transform:translateX(-50%) rotate(5deg); } }
.cooking { text-align:center; background:#31241e; border:2px dashed #e07a5f; border-radius:20px;
  padding:18px; margin:12px 0; color:#f5e9d8; font-size:1.1rem; }
.title { font-family:'Pacifico',cursive; font-size:1.6rem; color:#f2b84b; margin:22px 0 6px 0; }
.card { background:#31241e; border:2px dashed #e07a5f; border-radius:20px; padding:14px 18px;
  margin:10px 0; font-size:1.05rem; color:#f5e9d8; }
.card h2 { margin:0 0 4px 0; color:#fff7ea; }
.rcard { background:#31241e; border:3px solid #e07a5f; border-radius:18px; padding:12px 16px;
  margin:8px 0; color:#f5e9d8; }
.chip { display:inline-block; background:#4a3328; color:#ffe3b3; border-radius:20px;
  padding:4px 14px; margin:4px 6px 4px 0; font-size:.95rem; }
.step { display:flex; gap:14px; align-items:flex-start; background:#31241e; border-left:6px solid #e07a5f;
  border-radius:16px; padding:14px; margin:10px 0 2px 0; color:#f5e9d8; }
.step.cur { border-left-color:#f2b84b; background:#3d2c22; }
.icon { font-size:2.1rem; line-height:1; }
.stitle { font-weight:600; color:#f2b84b; font-size:1.1rem; }
.stxt { font-size:1.05rem; line-height:1.55; }
.bigstep { text-align:center; background:#31241e; border:3px solid #e07a5f; border-radius:24px;
  padding:26px 16px; margin:10px 0; color:#f5e9d8; }
.bigicon { font-size:4rem; }
.bigtitle { font-family:'Pacifico',cursive; font-size:1.8rem; color:#f2b84b; margin:6px 0; }
.bigtxt { font-size:1.35rem; line-height:1.6; }
.barline { font-weight:600; color:#f2b84b; font-size:1.05rem; }
.barsub { font-size:.95rem; color:#f5e9d8; margin-bottom:4px; }
.ok, .fix, .bad { border-radius:14px; padding:10px 14px; margin:8px 0; color:#f5e9d8; }
.ok { background:#23402a; border:1px solid #3f8f4a; }
.fix { background:#4b3b1c; border:1px solid #d9a441; }
.bad { background:#4f2626; border:1px solid #c05050; }
div.stButton > button, [data-testid="stDownloadButton"] button, [data-testid="stLinkButton"] a {
  background:#e07a5f; color:#fff; border:none; border-radius:16px; font-size:1.1rem;
  min-height:2.8rem; width:100%; box-shadow:0 4px 0 #b4533b; }
div.stButton > button:hover { background:#d1634a; color:#fff; }
[data-testid="stBaseButton-pills"], [data-testid="stBaseButton-pillsActive"] { font-size:1rem; padding:.45rem .9rem; }
/* keep amount rows side by side on phones */
.st-key-qty [data-testid="stHorizontalBlock"], .st-key-prices [data-testid="stHorizontalBlock"],
.st-key-stepbar [data-testid="stHorizontalBlock"] { flex-wrap:nowrap !important; gap:.4rem; }
.st-key-qty [data-testid="stColumn"], .st-key-prices [data-testid="stColumn"],
.st-key-stepbar [data-testid="stColumn"] { min-width:0 !important; }
/* the step bar stays on top while scrolling */
.st-key-stepbar { position:sticky; top:2.9rem; z-index:999; background:#231a16; border:2px solid #e07a5f;
  border-radius:16px; padding:8px 12px; box-shadow:0 8px 16px rgba(0,0,0,.55); }
.st-key-stepbar button { min-height:2.3rem !important; font-size:1rem !important; box-shadow:none !important; }
/* bigger microphone */
[data-testid="stAudioInput"] { zoom:1.3; }
/* big flashcard buttons */
.st-key-cards button { min-height:5rem; font-size:1.3rem; border-radius:24px; background:#31241e; color:#fff7ea;
  border:3px solid #e07a5f; box-shadow:0 6px 0 #b4533b; }
.st-key-cards button:hover { background:#432f26; color:#fff7ea; }
@media (max-width:640px) {
  .hero h1 { font-size:2rem; } .bigtxt { font-size:1.2rem; } .title { font-size:1.4rem; }
  .block-container { padding:.6rem .6rem 4rem .6rem; }
}
</style>
"""

POT_HTML = ('<div class="logo"><span class="puff p1"></span><span class="puff p2"></span>'
            '<span class="puff p3"></span><span class="pot">🍲</span></div>')
HERO_HTML = ('<div class="hero">' + POT_HTML + '<h1>AI Chef</h1>'
             '<p>Your Ingredients. Your Budget. Your Taste. Your Personal Chef.</p></div>')
COOKING_HTML = ('<div class="cooking">' + POT_HTML + '<div style="margin-top:8px">'
                'The chef is cooking... 🔥 This takes a few seconds.</div></div>')

TIMER_HTML = """
<div style="font-family:sans-serif;display:flex;align-items:center;gap:10px;color:#f5e9d8;
  background:#31241e;border-radius:12px;padding:6px 10px">
 <div id="t" style="font-size:30px;font-weight:700;min-width:90px">00:00</div>
 <button id="go" style="font-size:16px;padding:8px 12px;border:none;border-radius:10px;background:#e07a5f;color:#fff">▶ Start timer</button>
 <button id="rs" style="font-size:16px;padding:8px 12px;border:none;border-radius:10px;background:#4a3328;color:#fff">↺</button>
</div>
<script>
let total = __SECS__, left = total, timer = null, ctx = null;
const t = document.getElementById('t'), go = document.getElementById('go'), rs = document.getElementById('rs');
function show() { const m = Math.floor(left / 60), s = left % 60;
  t.textContent = String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0'); }
function beep() {
  try { let n = 0; const iv = setInterval(() => { const o = ctx.createOscillator(), g = ctx.createGain();
    o.connect(g); g.connect(ctx.destination); o.frequency.value = 880; g.gain.value = 0.3;
    o.start(); o.stop(ctx.currentTime + 0.35); if (++n >= 8) clearInterval(iv); }, 500); } catch (e) {}
  if (navigator.vibrate) navigator.vibrate([400, 200, 400, 200, 400]);
}
go.onclick = () => {
  if (!ctx) { try { ctx = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) {} }
  if (timer) { clearInterval(timer); timer = null; go.textContent = '▶ Resume'; return; }
  if (left <= 0) left = total;
  go.textContent = '⏸ Pause';
  timer = setInterval(() => { left--; show();
    if (left <= 0) { clearInterval(timer); timer = null; go.textContent = '▶ Start timer';
      t.textContent = "⏰ TIME'S UP!"; t.style.color = '#ff8080'; beep(); } }, 1000);
};
rs.onclick = () => { clearInterval(timer); timer = null; left = total; t.style.color = '#f5e9d8';
  go.textContent = '▶ Start timer'; show(); };
show();
</script>
"""

def esc(x):
    return html.escape(str(x if x is not None else ""))

def step_card(s, current=False):
    mins = f'<span class="chip">🔥 timer {s["minutes"]:g} min</span>' if s.get("minutes") else ""
    title = f'<div class="stitle">{esc(s["title"])}</div>' if s["title"] else ""
    cls = "step cur" if current else "step"
    return (f'<div class="{cls}"><div class="icon">{esc(s["icon"])}</div>'
            f'<div dir="auto">{title}<div class="stxt">{esc(s["text"])}</div>{mins}</div></div>')

def recipe_to_text(res):
    r = res["recipe"]
    lines = [r.get("dish", "Recipe"), r.get("intro", ""), "", "INGREDIENTS"]
    lines += [f"- {i.get('name')}: {i.get('amount')}" for i in r.get("ingredients", []) if isinstance(i, dict)]
    lines += ["", "SHOPPING LIST"]
    for it in res["shopping"]:
        cost = f" - Rs. {it['cost']:.0f}" if it["cost"] else ""
        lines.append(f"- {it['name']} ({it['amount']}){cost}")
    if res["shopping"] and res["total"]:
        lines.append(f"Total about Rs. {res['total']:.0f}")
    lines += ["", "STEPS"]
    lines += [f"{n}. {s['title']} {s['text']}" for n, s in enumerate(get_steps(r), 1)]
    return "\n".join(lines)

# ======================= RESULT SCREEN =======================
def show_step_bar(steps):
    # Pinned bar: current step + timer (cook steps only) + Back / Next / Hide
    i = min(max(st.session_state.step_i, 0), len(steps) - 1)
    s = steps[i]
    with st.container(key="stepbar"):
        if st.session_state.bar_hidden:
            if st.button("👨‍🍳 Show step bar", key="bar_show"):
                st.session_state.bar_hidden = False
                st.rerun()
            return
        st.markdown(f'<div class="barline" dir="auto">Step {i + 1}/{len(steps)} · {esc(s["icon"])} '
                    f'{esc(s["title"])}</div><div class="barsub" dir="auto">{esc(s["text"][:110])}</div>',
                    unsafe_allow_html=True)
        if s["minutes"]:
            components.html(TIMER_HTML.replace("__SECS__", str(int(s["minutes"] * 60))), height=64)
        c1, c2, c3 = st.columns(3)
        if c1.button("⬅️ Back", key="bar_back", disabled=(i == 0)):
            st.session_state.step_i = i - 1
            st.rerun()
        if c2.button("Next ➡️", key="bar_next", disabled=(i == len(steps) - 1)):
            st.session_state.step_i = i + 1
            st.rerun()
        if c3.button("🙈 Hide", key="bar_hide"):
            st.session_state.bar_hidden = True
            st.rerun()

def change_recipe(res, instruction):
    ph = st.empty()
    ph.markdown(COOKING_HTML, unsafe_allow_html=True)
    try:
        st.session_state.result = modify_recipe(res, instruction)
        st.session_state.step_i = 0
        ph.empty()
        st.rerun()
    except Exception as e:
        ph.empty()
        st.error("Could not change the recipe. Try again. " + str(e)[:150])

def show_result(res):
    r, check, shopping, budget = res["recipe"], res["check"], res["shopping"], res["budget"]
    st.markdown('<div class="title">Your recipe 🍽️</div>', unsafe_allow_html=True)
    if res.get("photo"):
        st.image(res["photo"], caption=r.get("dish", ""))
    diff = str(r.get("difficulty", "")).title()
    diff_chip = {"Easy": "🟢 Easy", "Medium": "🟡 Medium", "Hard": "🔴 Hard"}.get(diff, "")
    chips = "".join(f'<span class="chip">{esc(x)}</span>' for x in (
        r.get("region_label"), diff_chip,
        f"🔪 Prep {r['prep_minutes']} min" if r.get("prep_minutes") else "",
        f"🔥 Cook {r['cook_minutes']} min" if r.get("cook_minutes") else "",
        f"⏱️ Total {r.get('time_minutes', '?')} min", f"👨‍👩‍👧 {r.get('serves', '?')} people") if x)
    st.markdown(f'<div class="card" dir="auto"><h2>{esc(r.get("dish"))}</h2>'
                f'<p>{esc(r.get("intro"))}</p>{chips}</div>', unsafe_allow_html=True)

    cls, text = verify_label(res)
    st.markdown(f'<div class="{cls}">{text}<br><small>AI check only. Not yet verified against recipe books.</small></div>',
                unsafe_allow_html=True)
    if res["fixed"]:
        st.markdown(f'<div class="fix">🔧 The chef fixed these points: {esc(" ".join(res["problems"]))}</div>',
                    unsafe_allow_html=True)
    if budget:
        if res["total"] <= budget:
            st.markdown(f'<div class="ok">💰 Shopping about Rs. {res["total"]:.0f} of Rs. {budget}. Within budget!</div>',
                        unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="bad">💰 Shopping about Rs. {res["total"]:.0f}, over your Rs. {budget} budget.</div>',
                        unsafe_allow_html=True)

    ing = "".join(f"<li>{esc(i.get('name'))} — {esc(i.get('amount'))}</li>"
                  for i in r.get("ingredients", []) if isinstance(i, dict))
    st.markdown(f'<div class="card" dir="auto"><b>🥕 Ingredients</b><ul>{ing}</ul></div>', unsafe_allow_html=True)
    if shopping:
        rows = ""
        for it in shopping:
            price = f"Rs. {it['cost']:.0f}" if it["cost"] else ("price ?" if budget else "")
            sub = f" <i>(or: {esc(it['sub'])})</i>" if it["sub"] else ""
            rows += f"<li>{esc(it['name'])} — {esc(it['amount'])}{sub} <b>{price}</b></li>"
        st.markdown(f'<div class="card" dir="auto"><b>🛒 Shopping list</b><ul>{rows}</ul></div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="ok">🎉 You already have everything!</div>', unsafe_allow_html=True)

    # ---- steps ----
    st.markdown('<div class="title">Steps 👩‍🍳</div>', unsafe_allow_html=True)
    steps = get_steps(r)
    if steps:
        show_step_bar(steps)
        i = min(max(st.session_state.step_i, 0), len(steps) - 1)
        if st.toggle("🔍 Big step view", key="big_view"):
            s = steps[i]
            st.markdown(f'<div class="bigstep" dir="auto"><div class="bigicon">{esc(s["icon"])}</div>'
                        f'<div class="bigtitle">{esc(s["title"])}</div><div class="bigtxt">{esc(s["text"])}</div></div>',
                        unsafe_allow_html=True)
            if i == len(steps) - 1:
                st.success("🎉 Done! Enjoy your meal.")
        else:
            for n, s in enumerate(steps):
                st.markdown(step_card(s, current=(n == i)), unsafe_allow_html=True)
                if n != i and st.button("📍 Go to this step", key=f"goto_{n}"):
                    st.session_state.step_i = n
                    st.rerun()
    if r.get("tip"):
        st.markdown(f'<div class="card" dir="auto">💡 <b>Tip:</b> {esc(r["tip"])}</div>', unsafe_allow_html=True)

    # ---- nutrition (calculated in Python) ----
    nut = res.get("nutrition")
    if nut and nut["counted"]:
        st.markdown(f'<div class="card"><b>🥗 Per serving (estimate)</b><br>'
                    f'<span class="chip">🔥 {nut["kcal"]:.0f} kcal</span><span class="chip">💪 {nut["protein"]:.0f} g protein</span>'
                    f'<span class="chip">🍞 {nut["carbs"]:.0f} g carbs</span><span class="chip">🧈 {nut["fat"]:.0f} g fat</span><br>'
                    f'<small>Calculated in Python from a small built-in table. {nut["counted"]} of {nut["total"]} '
                    f'ingredients counted. Not medical advice.</small></div>', unsafe_allow_html=True)

    # ---- follow-up changes ----
    with st.expander("✏️ Change this recipe"):
        quick = st.pills("Quick changes", QUICK_EDITS, key="mod_pick")
        custom = st.text_input("Or write your own change", key="mod_text", placeholder="e.g. make it less oily")
        if st.button("✅ Apply change", key="mod_apply"):
            ins = custom.strip() or quick
            if ins:
                change_recipe(res, ins)
            else:
                st.info("Pick a quick change or write one.")
        serve = st.pills("👨‍👩‍👧 Serve how many people?", [2, 4, 6, 8, 10], key="serve_pick")
        if st.button("↔️ Rescale amounts", key="serve_apply") and serve:
            change_recipe(res, f"Change it to serve {serve} people. Scale all amounts and qty_kg.")
        names = [i.get("name") for i in r.get("ingredients", []) if isinstance(i, dict) and i.get("name")]
        miss_key = "miss_" + hashlib.md5("|".join(names).encode()).hexdigest()[:8]   # new key when the list changes
        miss = st.pills("🔄 I don't have...", names, key=miss_key)
        if st.button("🔄 Swap it", key="miss_apply") and miss:
            change_recipe(res, f"I do not have {miss}. Replace it with a common, cheap Pakistani alternative.")

    text = recipe_to_text(res)
    st.download_button("⬇️ Save recipe", text, file_name="recipe.txt")
    st.link_button("💬 Share on WhatsApp", "https://wa.me/?text=" + urllib.parse.quote(text[:1500]))
    st.caption("Made with: " + res["used"])

# ======================= PAGE (v4: flashcards, one question at a time) =======================
st.markdown(CSS, unsafe_allow_html=True)

DEFAULT_UNITS = ["kg", "pao", "pieces"]
PEOPLE = [1, 2, 4, 6, 8, 10]
# which screens each path goes through (used for "Step 2 of 4")
FLOWS = {"suggest": ["meal", "health", "ideas", "need", "result"],
         "have": ["have", "health", "ideas", "result"],
         "dish": ["dish", "health", "have", "result"]}
MEAL_CARDS = [("🍳", "Breakfast"), ("🍛", "Lunch"), ("🍲", "Dinner"), ("🫖", "Tea time"),
              ("🥪", "Snack"), ("🍨", "Dessert"), ("🥤", "Cold and sweet")]
# D = everything the user chose. It lives in a plain dictionary, so it survives screen changes.
DEFAULTS = {"screen": "home", "hist": [], "path": "", "wish": "", "meal": "", "mood": [], "ideas": [],
            "seen": [], "photo_cache": {}, "extra": [], "need_options": [], "need_pick": [],
            "free_text": "", "dish_pick": None, "_last_pick": None, "show_ideas": False,
            "layout": "Step by step", "w_auto": True, "w_speak": "Urdu",
            "w_language": "English", "w_people": 4, "w_spice": "Medium", "w_region": "Any region",
            "w_units": "Pao, kg, katori, chamach", "w_goal": "None", "w_health": "Normal",
            "w_budget_pick": None, "w_budget_custom": 0, "w_allergy": "", "w_edit_prices": False}
LAYOUTS = ["Step by step", "All on one page"]
for k, v in {"result": None, "voice_cache": {}, "step_i": 0, "bar_hidden": False}.items():
    if k not in st.session_state:
        st.session_state[k] = v
if "D" not in st.session_state:
    st.session_state.D = copy.deepcopy(DEFAULTS)
D = st.session_state.D
for k, v in DEFAULTS.items():
    D.setdefault(k, copy.deepcopy(v))

# ---------- small helpers: widgets that remember their value in D ----------
def w_pills(label_text, options, key, multi=False, fmt=str, **kw):
    cur = D.get(key)
    if multi:
        val = st.pills(label_text, options, selection_mode="multi", format_func=fmt,
                       default=[v for v in (cur or []) if v in options], **kw)
        D[key] = list(val or [])
    else:
        val = st.pills(label_text, options, format_func=fmt, default=cur if cur in options else None, **kw)
        D[key] = val
    return D[key]

def w_select(label_text, options, key, fmt=str):
    cur = D.get(key)
    val = st.selectbox(label_text, options, index=options.index(cur) if cur in options else 0, format_func=fmt)
    D[key] = val
    return val

def w_text(label_text, key, **kw):
    D[key] = st.text_input(label_text, value=D.get(key) or "", **kw)
    return D[key]

def go(screen):
    D["hist"].append(D["screen"])
    D["screen"] = screen
    st.rerun()

def back():
    D["screen"] = D["hist"].pop() if D["hist"] else "home"
    st.rerun()

def reset_all():
    lang = D["w_language"]
    st.session_state.D = copy.deepcopy(DEFAULTS)
    st.session_state.D["w_language"] = lang
    st.session_state.result = None
    st.session_state.step_i = 0
    st.rerun()

def add_items(names):
    # put items into the right drawer (unknown ones go to "Other")
    for n in clean_names(names):
        g = group_of(n)
        if g == "other" and n not in D["extra"]:
            D["extra"] = D["extra"] + [n]
        cur = D.get(f"pick_{g}") or []
        if n not in cur:
            D[f"pick_{g}"] = cur + [n]
        if n in D["need_options"] and n not in D["need_pick"]:
            D["need_pick"] = D["need_pick"] + [n]

def collect_have():
    items = []
    for g in GROUP_TITLES:
        for name in D.get(f"pick_{g}") or []:
            items.append({"name": name, "amount": D.get(f"amt_{name}", 1.0),
                          "unit": D.get(f"unit_{name}") or UNIT_OPTS.get(name, DEFAULT_UNITS)[0]})
    for name in D.get("need_pick") or []:           # items ticked on the "need" screen
        if not any(i["name"] == name for i in items):
            items.append({"name": name, "amount": None, "unit": ""})
    return items

def get_budget():
    if D.get("w_budget_custom"):
        return int(D["w_budget_custom"])
    p = D.get("w_budget_pick")
    return int(re.sub(r"\D", "", p)) if p else None

def get_prices():
    prices = {}
    for name, default in DEFAULT_PRICES:
        p, u = D.get(f"pp_{name}", default), D.get(f"pu_{name}", "kg")
        if p and p > 0:
            prices[normalize(name)] = p * (4 if u == "pao" else 1)
    return prices

def prices_text():
    return ", ".join(f"{k} {v:.0f}" for k, v in get_prices().items())

def make_prefs(wish, have_items):
    reg = D["w_region"]
    goal = D["w_goal"]
    diet = ("Healthy version. " if D["w_health"] == "Healthy" else "") + (goal if goal != "None" else "Normal")
    if D["w_allergy"].strip():
        diet += f". Allergy: {D['w_allergy'].strip()}"
    have_text = ", ".join(f"{i['name']} {i['amount']:g} {i['unit']}" if i["amount"] else i["name"] for i in have_items)
    return dict(have=[i["name"] for i in have_items], have_text=have_text, wish=wish,
                region="Home style (any region)" if reg == "Any region" else reg, diet=diet,
                people=int(D["w_people"] or 4), spice=D["w_spice"] or "Medium",
                language=D["w_language"] or "English", meal=D["meal"] or "Any", mood=", ".join(D["mood"]),
                units=D["w_units"] or "Pao, kg, katori, chamach", health=D["w_health"])

# ---------- logo: AI CHEF (A wears a chef hat, I is a spoon) ----------
LOGO_HTML = """<html><head>
<link href="https://fonts.googleapis.com/css2?family=Lilita+One&family=Poppins:wght@400;600&display=swap" rel="stylesheet">
<style>
body { margin:0; height:__H__px; background:linear-gradient(135deg,#6b4423,#b4533b); border-radius:24px;
  display:flex; flex-direction:column; align-items:center; justify-content:center; color:#fff7ea;
  font-family:'Poppins',sans-serif; overflow:hidden; }
.row { display:flex; align-items:flex-end; gap:__GAP__px; font-family:'Lilita One',Impact,sans-serif;
  font-size:__FS__px; line-height:1; letter-spacing:3px; margin-top:__MT__px; }
.A { position:relative; display:inline-block; }
.hat { position:absolute; top:-__HT__px; left:50%; transform:translateX(-50%) rotate(-8deg); animation:bob 2.4s ease-in-out infinite; }
.spoon { transform-origin:50% 90%; animation:stir 2s ease-in-out infinite; }
@keyframes bob { 0%,100% { transform:translateX(-50%) rotate(-8deg); } 50% { transform:translateX(-50%) rotate(-3deg) translateY(-3px); } }
@keyframes stir { 0%,100% { transform:rotate(-7deg); } 50% { transform:rotate(7deg); } }
.tag { font-size:15px; font-weight:600; margin-top:10px; text-align:center; display:__TAG__; padding:0 10px; }
.tag2 { font-size:12px; opacity:.85; margin-top:3px; text-align:center; display:__TAG__; padding:0 10px; }
</style></head><body>
<div class="row">
 <span class="A"><svg class="hat" width="__HW__" height="__HH__" viewBox="0 0 64 44">
  <circle cx="18" cy="20" r="14" fill="#fff"/><circle cx="32" cy="14" r="16" fill="#fff"/><circle cx="46" cy="20" r="14" fill="#fff"/>
  <rect x="14" y="26" width="36" height="14" rx="3" fill="#fff" stroke="#e8d9c4"/></svg>A</span>
 <svg class="spoon" width="__SW__" height="__SH__" viewBox="0 0 30 80">
  <ellipse cx="15" cy="15" rx="12" ry="15" fill="#fff7ea"/><rect x="12" y="28" width="6" height="50" rx="3" fill="#fff7ea"/></svg>
 <span style="width:__GAP2__px"></span><span>CHEF</span>
</div>
<div class="tag">Show me your kitchen or fridge, and I will cook something for you!</div>
<div class="tag2">Your Ingredients. Your Budget. Your Taste. Your Personal Chef.</div>
</body></html>"""

def logo(small=False):
    p = ({"H": 96, "FS": 42, "GAP": 3, "MT": 22, "HT": 20, "HW": 38, "HH": 26, "SW": 14, "SH": 38, "GAP2": 14, "TAG": "none"}
         if small else
         {"H": 196, "FS": 68, "GAP": 4, "MT": 34, "HT": 32, "HW": 60, "HH": 41, "SW": 22, "SH": 60, "GAP2": 22, "TAG": "block"})
    page = LOGO_HTML
    for k, v in p.items():
        page = page.replace(f"__{k}__", str(v))
    components.html(page, height=p["H"] + 6)

# ---------- understand free text (Urdu, Roman Urdu, Hindi script or English) ----------
UNDERSTAND_SYSTEM = """The user talks about cooking in Urdu script, Roman Urdu, Hindi script or English. Treat Hindi script as Urdu. Understand what they want.
Reply with JSON only, in exactly this format (use null or empty when the user did not say it):
{"ingredients": [{"name": "name in English letters, desi name if common (aloo, pyaz, chicken)", "amount": 1.5, "unit": "kg or pao or pieces or litre or dozen or null"}],
 "dish": "dish name or empty",
 "meal": "Breakfast or Lunch or Dinner or Snack or Dessert or Tea time or Cold and sweet or empty",
 "health": "Healthy or Normal or empty",
 "mood": ["Light", "Spicy", "Comfort food", "Quick (under 20 min)", "Something new"],
 "budget_rs": null, "people": null, "allergy": ""}
"mood" lists only the moods that apply (spicy -> Spicy, low calorie or light -> Light).
Only fill what the user really said. Do not invent. Never use double quote characters inside text values."""

def parse_text(text):
    info, used = ask_json("text", [{"role": "system", "content": UNDERSTAND_SYSTEM}, {"role": "user", "content": text}])
    if not isinstance(info, dict):
        raise ValueError("not understood")
    return info

def add_ingredients_from_info(info):
    for it in info.get("ingredients") or []:
        if isinstance(it, dict) and it.get("name"):
            n = normalize(it["name"])
            add_items([it["name"]])
            if it.get("unit") in UNIT_OPTS.get(n, DEFAULT_UNITS):
                D[f"unit_{n}"] = it["unit"]
            if to_float(it.get("amount")) > 0:
                D[f"amt_{n}"] = to_float(it["amount"])

def ingredients_from_text(text):
    # Urdu script or Hindi script -> ask the AI. Plain English letters -> simple split.
    if re.search(r"[^\x00-\x7f]", text):
        try:
            add_ingredients_from_info(parse_text(text))
        except Exception as e:
            st.error("Could not understand the ingredients. Try again or tap them. " + str(e)[:100])
    else:
        add_items(split_text(text))

def apply_info(info):
    add_ingredients_from_info(info)
    if info.get("health") in ("Healthy", "Normal"):
        D["w_health"] = info["health"]
    if info.get("meal") in MEALS:
        D["meal"] = info["meal"]
    moods = [m for m in (info.get("mood") or []) if m in MOODS]
    if moods:
        D["mood"] = moods
    if to_float(info.get("budget_rs")) > 0:
        D["w_budget_custom"] = int(to_float(info["budget_rs"]))
    if to_float(info.get("people")) > 0:
        D["w_people"] = min(PEOPLE, key=lambda x: abs(x - to_float(info["people"])))
    if str(info.get("allergy") or "").strip():
        D["w_allergy"] = str(info["allergy"]).strip()
    if str(info.get("dish") or "").strip():
        D["wish"] = str(info["dish"]).strip()

def do_understand(text):
    ph = st.empty()
    ph.markdown(COOKING_HTML.replace("The chef is cooking... 🔥", "Understanding you... 👂"), unsafe_allow_html=True)
    try:
        info = parse_text(text)
    except Exception as e:
        ph.empty()
        st.error("Sorry, I could not understand that. Try again, or choose below. " + str(e)[:120])
        return
    ph.empty()
    D["wish"] = ""
    apply_info(info)
    has_ing = bool(info.get("ingredients"))
    actionable = has_ing or D["wish"] or D["meal"] or info.get("health") or info.get("mood")
    if D["w_auto"] and actionable:
        # AUTO: choose every step by myself and cook. (If no dish was said, the chef picks the best real dish.)
        D["path"] = "have" if has_ing else ("dish" if D["wish"] else "suggest")
        run_cook(D["wish"].strip())
        return
    if D["layout"] == "All on one page":
        st.rerun()
    if has_ing:
        D["path"] = "have"
        go("have")
    elif D["wish"]:
        D["path"] = "dish"
        go("dish")
    D["path"] = "suggest"
    go("health" if D["meal"] else "meal")

def tell_me_box():
    st.markdown('<div class="title">Tell me in your own words 💬</div>', unsafe_allow_html=True)
    st.caption("Speak or type in Urdu, Roman Urdu or English. Example: mujhe healthy aur spicy kuch chahiye, "
               "ghar mein chicken aur aloo hain, budget 1500")
    w_pills("🎤 I speak", ["Urdu", "English", "Auto"], "w_speak")
    D["w_auto"] = st.toggle("🤖 Auto: choose all the steps for me", value=bool(D["w_auto"]))
    st.caption("Auto ON = I understand you and give the recipe straight away. Auto OFF = I fill the answers and you check each step.")
    st.markdown("**🎤 Press the round mic, speak, then press stop**")
    heard, fresh = voice_box("🎤 Speak", "mic_free")
    if fresh and heard:
        D["free_text"] = heard
        if D["w_auto"]:
            do_understand(heard)
    txt = w_text("Or type here", "free_text", placeholder="I want something light for dinner...")
    if st.button("✨ Understand me", key="understand_btn") and txt.strip():
        do_understand(txt)

# ---------- pieces used on several screens ----------
def region_card(reg):
    if reg != "Any region":
        info = REGION_INFO[reg]
        st.markdown(f'<div class="rcard" style="border-color:{info["color"]}"><b>{info["emoji"]} {esc(reg)}</b><br>'
                    f'{esc(info["taste"])}</div>', unsafe_allow_html=True)

def feel_panel(with_health=False):
    if with_health:
        w_pills("🥗 Healthy or normal?", ["Healthy", "Normal"], "w_health",
                fmt=lambda x: "🥗 Healthy" if x == "Healthy" else "😋 Normal")
    w_pills("👨‍👩‍👧 People eating", PEOPLE, "w_people")
    w_pills("🍽️ Meal (optional)", MEALS, "meal")
    w_pills("💭 Mood (optional)", MOODS, "mood", multi=True)
    reg = w_select("🍲 Regional style", ["Any region"] + list(REGION_INFO), "w_region",
                   fmt=lambda r: "🇵🇰 Any region" if r == "Any region" else f"{REGION_INFO[r]['emoji']} {r}")
    region_card(reg)
    w_select("🥗 Special goal", ["None", "Low calorie", "High protein", "Keto", "Vegetarian"], "w_goal")

def extra_panel():
    w_pills("🌶️ Spice level", ["Mild", "Medium", "Spicy"], "w_spice")
    w_text("⚠️ Any allergy? (optional)", "w_allergy", placeholder="e.g. peanuts")
    w_pills("📏 Measures", ["Pao, kg, katori, chamach", "Grams and ml", "Cups and spoons"], "w_units")

def budget_panel():
    w_pills("How much can you spend on shopping? (optional)", BUDGETS, "w_budget_pick")
    D["w_budget_custom"] = st.number_input("Or any amount in Rs. (0 = no limit)", min_value=0, step=100,
                                           value=int(D.get("w_budget_custom") or 0))
    if get_budget():
        D["w_edit_prices"] = st.toggle("✏️ Edit market prices (sample prices, not live)", value=bool(D["w_edit_prices"]))
        if D["w_edit_prices"]:
            st.caption("Set what YOUR market charges. Choose pao if the shop sells by pao (250 g).")
            with st.container(key="prices"):
                for name, default in DEFAULT_PRICES:
                    c1, c2, c3 = st.columns([3, 3, 2])
                    c1.markdown(f"**{label(name)}**")
                    cur_u = D.get(f"pu_{name}", "kg")
                    D[f"pu_{name}"] = c3.selectbox(f"punit-{name}", ["kg", "pao"], index=["kg", "pao"].index(cur_u),
                                                   label_visibility="collapsed")
                    D[f"pp_{name}"] = c2.number_input(f"price-{name}", min_value=0, step=10,
                                                      value=int(D.get(f"pp_{name}", default)), label_visibility="collapsed")

def options_panel():
    feel_panel()
    extra_panel()
    st.markdown("**💰 Budget**")
    budget_panel()

def summary_line():
    b = get_budget()
    return (f"👨‍👩‍👧 {D['w_people']} people · 💰 {'Rs. ' + str(b) if b else 'no budget limit'} · "
            f"🍲 {D['w_region']} · {'🥗 Healthy' if D['w_health'] == 'Healthy' else '😋 Normal'}")

def input_tabs():
    tab_photo, tab_type, tab_voice = st.tabs(["📷 Photo", "⌨️ Type", "🎤 Speak"])
    with tab_photo:
        photo = st.file_uploader("Photo of your fridge or vegetables", type=["jpg", "jpeg", "png"])
        if photo:
            st.image(photo)
            if st.button("🔍 Find ingredients in my photo", key="find_photo_btn"):
                ph = st.empty()
                ph.markdown(COOKING_HTML.replace("The chef is cooking... 🔥", "Looking at your photo... 👀"),
                            unsafe_allow_html=True)
                try:
                    names, used = detect_ingredients(photo, st.session_state.get("do_double", True))
                    add_items(names)
                    ph.empty()
                    st.success(f"Found {len(names)} items ({used}). They are added below.")
                except Exception as e:
                    ph.empty()
                    st.error("Could not read the photo. Try again or tap items. " + str(e)[:150])
    with tab_type:
        typed = st.text_area("Write ingredients (comma separated)", placeholder="aloo, tamatar, pyaz")
        if st.button("➕ Add these", key="add_typed_btn"):
            ingredients_from_text(typed)
    with tab_voice:
        w_pills("🎤 Speaking language", ["Urdu", "English", "Auto"], "w_speak")
        st.caption("Press the round mic, say your ingredients, then press stop.")
        heard, fresh = voice_box("Say your ingredients", "mic_items")
        if heard:
            st.write("I heard:", heard)
            if fresh:
                ingredients_from_text(heard)

def qty_row(name):
    # one row: name | amount with + and - | unit
    c1, c2, c3 = st.columns([3, 3, 3])
    c1.markdown(f"**{label(name)}**")
    opts = UNIT_OPTS.get(name, DEFAULT_UNITS)
    cur = D.get(f"unit_{name}", opts[0])
    unit = c3.selectbox(f"unit-{name}", opts, index=opts.index(cur) if cur in opts else 0,
                        label_visibility="collapsed")
    amt = c2.number_input(f"amount-{name}", min_value=0.0, value=float(D.get(f"amt_{name}", 1.0)),
                          step=1.0 if unit in ("pieces", "dozen") else 0.25, format="%g",
                          label_visibility="collapsed")
    D[f"unit_{name}"], D[f"amt_{name}"] = unit, amt

def drawers():
    if st.button("🗑️ Clear all", key="clear_all"):
        for g in GROUP_TITLES:
            D[f"pick_{g}"] = []
    with st.container(key="qty"):
        for g, title in GROUP_TITLES.items():
            options = GROUPS[g] if g != "other" else D["extra"]
            if not options:
                continue
            with st.expander(title):
                chosen = w_pills(f"pick-{g}", options, f"pick_{g}", multi=True, fmt=label,
                                 label_visibility="collapsed")
                for name in chosen:
                    qty_row(name)
    items = collect_have()
    if items:
        chips = "".join(f'<span class="chip">{esc(label(i["name"]))}'
                        f'{" " + format(i["amount"], "g") + " " + esc(i["unit"]) if i["amount"] else ""}</span>'
                        for i in items)
        st.markdown(f'<div class="card">🧺 <b>Your kitchen:</b><br>{chips}</div>', unsafe_allow_html=True)

def run_cook(wish_text):
    have_items = collect_have()
    prefs = make_prefs(wish_text, have_items)
    ph = st.empty()
    ph.markdown(COOKING_HTML, unsafe_allow_html=True)
    ok = False
    try:
        res = cook(prefs, get_budget(), get_prices())
        res["photo"] = find_photo(res["recipe"].get("dish_english_for_photo") or res["recipe"].get("dish", ""))
        st.session_state.result = res
        st.session_state.step_i = 0
        st.session_state.bar_hidden = False
        ok = True
    except ValueError:
        st.error("The answer came back in a wrong format. Please press the button again.")
    except Exception as e:
        st.error("Sorry, the chef is busy right now. Try again in a minute, or open the saved demo recipe from "
                 "the menu at the top left. " + str(e)[:200])
    ph.empty()
    if ok:
        if D["layout"] != "All on one page":
            D["hist"].append(D["screen"])
            D["screen"] = "result"
        D["show_ideas"] = False
        st.rerun()

def after_health():
    if D["path"] == "dish":
        go("have")
    elif D["wish"].strip():
        run_cook(D["wish"].strip())
    else:
        D["ideas"] = []
        go("ideas")

def nav():
    c1, c2 = st.columns([1, 2])
    if c1.button("⬅️ Back", key="nav_back"):
        back()
    flow = FLOWS.get(D["path"], [])
    if D["screen"] in flow:
        i = flow.index(D["screen"])
        c2.markdown(f"**Step {i + 1} of {len(flow)}**")
        st.progress((i + 1) / len(flow))

# ---------- the screens ----------
def screen_home():
    st.markdown('<div class="card">👋 <b>Welcome!</b> Choose one of the 3 big cards. In about 4 taps you get a recipe. '
                'Or just tell me what you want. Prefer everything on one page? Use the switch above.</div>',
                unsafe_allow_html=True)
    with st.expander("❓ How does this work?"):
        st.markdown("1️⃣ Choose a card.\n\n2️⃣ Answer one small question on each screen.\n\n"
                    "3️⃣ Get your recipe with steps, a shopping list and timers.\n\n"
                    "You can speak, type or take a photo. Urdu, Roman Urdu and English all work.")
    w_pills("🗣️ Language / زبان", ["English", "Roman Urdu", "Urdu"], "w_language",
            fmt=lambda x: "اردو" if x == "Urdu" else x)
    tell_me_box()
    st.markdown('<div class="title">Or choose a card 👇</div>', unsafe_allow_html=True)
    with st.container(key="cards"):
        if st.button("🥘  I know what I want to cook", key="c_dish"):
            D["path"], D["wish"] = "dish", ""
            go("dish")
        st.caption("Type, say or pick a dish name")
        if st.button("🧺  I have ingredients", key="c_have"):
            D["path"], D["wish"] = "have", ""
            go("have")
        st.caption("Take a photo, say it, or tick what is in your kitchen")
        if st.button("✨  Suggest something for me", key="c_sug"):
            D["path"], D["wish"] = "suggest", ""
            go("meal")
        st.caption("Tell me what you feel like, I bring ideas with pictures")

def screen_meal():
    st.markdown('<div class="title">What do you feel like? 😋</div>', unsafe_allow_html=True)
    st.caption("Tap one card.")
    with st.container(key="cards"):
        for i in range(0, len(MEAL_CARDS), 2):
            cols = st.columns(2)
            for col, (emoji, name) in zip(cols, MEAL_CARDS[i:i + 2]):
                if col.button(f"{emoji}  {name}", key=f"meal_{name}"):
                    D["meal"] = name
                    go("health")

def dish_picker():
    pick = w_pills("Popular dishes", DISHES, "dish_pick")
    if pick and pick != D["_last_pick"]:
        D["wish"], D["_last_pick"] = pick, pick
    wish = w_text("Or type a dish", "wish", placeholder="biryani, nihari, samosa...")
    variant = None
    for dish_key, options in VARIANTS.items():
        if dish_key in wish.lower():
            variant = w_pills(f"Which {dish_key} style? (optional)", options, f"variant_{dish_key}")
            break
    return wish, variant

def apply_variant(wish, variant):
    if variant and variant != "Standard" and not wish.lower().startswith(variant.lower()):
        return f"{variant} {wish}".strip()
    return wish.strip()

def screen_dish():
    st.markdown('<div class="title">What do you want to cook? 🥘</div>', unsafe_allow_html=True)
    st.caption("Pick a popular dish, type it, or say it.")
    heard, fresh = voice_box("🎤 Say the dish", "mic_dish")
    if fresh and heard:
        D["wish"] = heard
    wish, variant = dish_picker()
    if st.button("➡️ Next", key="dish_next", disabled=not wish.strip()):
        D["wish"] = apply_variant(wish, variant)
        go("health")

def screen_have():
    st.markdown('<div class="title">What do you have? 🧺</div>', unsafe_allow_html=True)
    st.caption("Add by photo, typing or voice. Then open a drawer, tap what you have and set the amount.")
    input_tabs()
    drawers()
    if D["path"] == "dish":
        c1, c2 = st.columns(2)
        if c1.button("👩‍🍳 Show me the recipe", key="have_cook", disabled=not collect_have()):
            run_cook(D["wish"].strip())
        if c2.button("⏭️ Skip, I will buy everything", key="have_skip"):
            run_cook(D["wish"].strip())
    elif st.button("➡️ Next", key="have_next", disabled=not collect_have()):
        go("health")

def screen_health():
    st.markdown('<div class="title">Healthy or normal? 🥗</div>', unsafe_allow_html=True)
    st.caption(summary_line())
    with st.expander("⚙️ People, budget, region and more (optional)"):
        options_panel()
    st.caption("Tap one card to continue.")
    with st.container(key="cards"):
        if st.button("🥗  Healthy", key="h_healthy"):
            D["w_health"] = "Healthy"
            after_health()
        st.caption("Lighter cooking, less oil. It tastes a bit different, for example baked instead of fried.")
        if st.button("😋  Normal", key="h_normal"):
            D["w_health"] = "Normal"
            after_health()
        st.caption("The real traditional taste.")

def render_ideas(classic=False):
    if not D["ideas"]:
        ph = st.empty()
        ph.markdown(COOKING_HTML.replace("The chef is cooking... 🔥", "Thinking of ideas... 💭"), unsafe_allow_html=True)
        try:
            prefs = make_prefs(D["wish"], collect_have())
            ideas = suggest_dishes(prefs, get_budget(), prices_text(), D["seen"])
            with ThreadPoolExecutor(max_workers=4) as ex:
                photos = list(ex.map(find_photo, [i["dish"] for i in ideas]))
            for i, p in zip(ideas, photos):
                D["photo_cache"][i["dish"]] = p or ""
            D["ideas"] = ideas
        except Exception as e:
            ph.empty()
            D["show_ideas"] = False
            st.error("Could not get ideas right now. Please try again. " + str(e)[:150])
            if not classic and st.button("🔄 Try again", key="ideas_retry"):
                st.rerun()
            return
        ph.empty()
    if not D["ideas"]:
        st.warning("No ideas this time. Try again.")
    for n, d in enumerate(D["ideas"]):
        photo = D["photo_cache"].get(d["dish"])
        if photo:
            st.image(photo)
        buy = ", ".join(str(x) for x in (d.get("need_to_buy") or [])) or "nothing"
        st.markdown(f'<div class="card" dir="auto"><b>🍛 {esc(d.get("dish"))}</b><br>{esc(d.get("taste"))}<br>'
                    f'<span class="chip">⏱️ {esc(d.get("time_minutes", "?"))} min</span>'
                    f'<span class="chip">{esc(d.get("difficulty", ""))}</span>'
                    f'<span class="chip">🛒 {esc(buy)}</span></div>', unsafe_allow_html=True)
        if st.button(f"👩‍🍳 Choose {d.get('dish')}", key=f"idea_{n}"):
            D["wish"] = d.get("dish")
            if classic or D["path"] != "suggest":
                run_cook(D["wish"])
            else:
                D["need_options"] = clean_names(d.get("main_ingredients") or [])
                have_names = [x["name"] for x in collect_have()]
                D["need_pick"] = [x for x in D["need_options"] if x in have_names]
                go("need")
    if st.button("🔄 Show other ideas", key="ideas_more"):
        D["seen"] = D["seen"] + [i["dish"] for i in D["ideas"]]
        D["ideas"] = []
        st.rerun()

def screen_ideas():
    st.markdown('<div class="title">Ideas for you 💡</div>', unsafe_allow_html=True)
    render_ideas()

def screen_need():
    st.markdown(f'<div class="title">For {esc(D["wish"])} you need 🧺</div>', unsafe_allow_html=True)
    st.caption("Tap the ones you ALREADY have. I put the rest on your shopping list. "
               "You can also add by photo, typing or voice.")
    with st.expander("📷 Add by photo, typing or voice"):
        input_tabs()
    if D["need_options"]:
        w_pills("What do you have?", D["need_options"], "need_pick", multi=True, fmt=label)
    else:
        st.info("No list this time. I will make the shopping list after the recipe.")
    if st.button("👩‍🍳 Show me the recipe", key="need_go"):
        run_cook(D["wish"])

def screen_result():
    if not st.session_state.result:
        st.info("Nothing here yet.")
    else:
        show_result(st.session_state.result)
    c1, c2 = st.columns(2)
    if c1.button("💡 More ideas", key="res_more", disabled=not D["ideas"]):
        D["screen"] = "ideas"
        st.rerun()
    if c2.button("🏠 Start again", key="res_home"):
        reset_all()

def screen_classic():
    # Everything on ONE page (the v3 style). It shares the same answers as the step-by-step screens.
    st.markdown('<div class="card">👋 Everything is on this page. Fill what you like, then press <b>Cook for me</b> '
                'at the bottom. Or just tell me what you want.</div>', unsafe_allow_html=True)
    tell_me_box()
    st.markdown('<div class="title">1. What do you have? 🥬</div>', unsafe_allow_html=True)
    st.caption("Photo, type or speak. Then open a drawer, tap what you have and set the amount.")
    input_tabs()
    drawers()
    st.markdown('<div class="title">2. What do you feel like? 😋</div>', unsafe_allow_html=True)
    feel_panel(with_health=True)
    w_pills("🗣️ Language / زبان", ["English", "Roman Urdu", "Urdu"], "w_language",
            fmt=lambda x: "اردو" if x == "Urdu" else x)
    heard, fresh = voice_box("🎤 Say the dish you want", "mic_dish_c")
    if fresh and heard:
        D["wish"] = heard
    wish, variant = dish_picker()
    with st.expander("⚙️ More options: allergy, spice, units"):
        extra_panel()
    st.markdown('<div class="title">3. Budget 💰</div>', unsafe_allow_html=True)
    budget_panel()
    st.markdown('<div class="title">4. Let us cook! 🔥</div>', unsafe_allow_html=True)
    b1, b2 = st.columns(2)
    if b1.button("💡 What can I cook?", key="cl_ideas"):
        D["ideas"], D["seen"], D["show_ideas"] = [], [], True
    if b2.button("⚡ Cook for me", key="cl_cook"):
        run_cook(apply_variant(wish, variant))
    if D["show_ideas"]:
        render_ideas(classic=True)
    if st.session_state.result:
        show_result(st.session_state.result)
        if st.button("🏠 Start again", key="cl_reset"):
            reset_all()

def load_demo():
    shopping, total = analyze(DEMO_RECIPE, [], {})
    st.session_state.result = {
        "recipe": DEMO_RECIPE, "check": None, "fixed": False, "problems": [], "shopping": shopping,
        "total": total, "budget": None, "used": "saved demo recipe (no AI call)",
        "nutrition": calc_nutrition(DEMO_RECIPE), "prefs": {"have": []}, "prices": {}, "photo": None}
    st.session_state.step_i = 0
    D["hist"], D["screen"] = ["home"], "result"

# ---- sidebar (for the team) ----
with st.sidebar:
    st.header("⚙️ Team settings")
    st.radio("AI mode", ["Auto", "Groq only", "Gemini only"], key="mode")
    st.checkbox("Double-check recipe with Gemini", value=True, key="do_check")
    st.checkbox("Also read photo with Gemini", value=True, key="do_double")
    st.write("Groq key:", "✅" if get_key("GROQ_API_KEY") else "❌")
    st.write("Gemini key:", "✅" if get_key("GEMINI_API_KEY") else "❌")
    st.caption(f"Vision: {GROQ_VISION_MODEL}\n\nText: {GROQ_TEXT_MODEL}\n\nChecker: {GEMINI_MODEL}")
    if st.button("📼 Load saved demo recipe"):
        load_demo()
        st.rerun()
    if st.button("🏠 Back to home"):
        reset_all()
    if st.button("List my Gemini models"):
        try:
            names = [m.id for m in make_client("gemini").models.list()]
            st.write([n for n in names if "gemini" in n][:30])
        except Exception as e:
            st.error(str(e)[:150])

# ---- layout switch + show the current screen ----
SCREENS = {"home": screen_home, "meal": screen_meal, "dish": screen_dish, "have": screen_have,
           "health": screen_health, "ideas": screen_ideas, "need": screen_need, "result": screen_result}
if D["screen"] not in SCREENS:
    D["screen"] = "home"
layout_before = D["layout"] if D["layout"] in LAYOUTS else "Step by step"
logo(small=(layout_before == "Step by step" and D["screen"] != "home"))

# ---- API keys: the visitor can paste their own free keys (kept only in this browser session) ----
def key_box():
    have_groq, have_gemini = bool(get_key("GROQ_API_KEY")), bool(get_key("GEMINI_API_KEY"))
    with st.expander("🔑 API keys (free)", expanded=not (have_groq or have_gemini)):
        if not (have_groq or have_gemini):
            st.warning("No API key found. Paste your free keys below, or open the sidebar (top left) and tap "
                       "'Load saved demo recipe' to try the app without keys.")
        st.caption("Your keys stay in this browser session only. They are not saved or shared.")
        st.markdown("Get a free Groq key: [console.groq.com/keys](https://console.groq.com/keys) · "
                    "Free Gemini key: [aistudio.google.com/apikey](https://aistudio.google.com/apikey)")
        keys = st.session_state.setdefault("user_keys", {})
        for name, label in [("GROQ_API_KEY", "Groq API key"), ("GEMINI_API_KEY", "Gemini API key")]:
            typed = st.text_input(label, type="password", key="in_" + name, placeholder="paste here")
            if typed.strip():
                keys[name] = typed.strip()
            else:
                keys.pop(name, None)
key_box()
w_pills("🧭 How do you want to use AI CHEF?", LAYOUTS, "layout",
        fmt=lambda x: "🪜 Step by step" if x == "Step by step" else "📄 All on one page")
if D["layout"] not in LAYOUTS:           # tapping the chosen pill again would clear it
    D["layout"] = layout_before
    st.rerun()
if D["layout"] != layout_before:
    st.rerun()
if D["layout"] == "All on one page":
    screen_classic()
else:
    if D["screen"] != "home":
        nav()
    SCREENS[D["screen"]]()
