<div align="center">

<img src="assets/image_2026-12-20_231211653.png" alt="AI Chef logo" width="800">

# 🍳 AI Chef

### *Show me your kitchen, and I will cook something for you!*

[![Streamlit App](https://img.shields.io/badge/Live_App-Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://ai-chef-hgqzzyyc7dz6k928dmlezk.streamlit.app) [![GitHub](https://img.shields.io/badge/Source_Code-GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/RafeeqShah/ai-chef) [![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/) [![Groq](https://img.shields.io/badge/Powered_by-Groq-F55036?style=for-the-badge)](https://console.groq.com/) [![Gemini](https://img.shields.io/badge/Checked_by-Gemini-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://aistudio.google.com/) [![Hackathon](https://img.shields.io/badge/Agentic_AI-Hackathon-blueviolet?style=for-the-badge)](#-team)

</div>

---

**AI Chef** is a Streamlit web app built for the **Agentic AI Course Hackathon (December 2026)**. Snap a photo of your fridge, or type or speak your ingredients in **Urdu, Roman Urdu, Hindi script, or English**. A multi-step AI pipeline then suggests real **Pakistani dishes**, writes the full recipe with local measures (`pao`, `katori`, `chamach`, `kg`), cross-checks it with Gemini and Python, and builds a budget-friendly shopping list with estimated nutrition.

---

## 🎯 Why an AI layer?

* **Messy input:** fridge photos and spoken Urdu are hard for normal code. Vision and speech models turn them into a clean ingredient list.
* **Recipes need judgment:** a language model can adapt a dish to what you have, your budget, your diet and your language.
* **AI can be wrong:** so a second AI (Gemini) checks the first one, and plain Python does the parts that must be exact: money, shopping list, calories.
* **Never stuck:** if one model is busy, the app switches to another, and a saved demo recipe always works.

---

## ✨ Key Features

* 📸 **Snap, Type, or Speak:** upload a fridge photo for vision-based ingredient detection (with an optional Gemini second opinion), type ingredients, or use voice input with Whisper language control (`Urdu`, `English`, or `Auto`).
* 🧭 **Two Flexible Layouts:** switch anytime between a guided **Step by step** wizard (flashcards with a progress bar) or an **All on one page** layout.
* ⚡ **Auto Mode:** tell the app everything once, by voice or text, and it picks all the steps and goes straight to a recipe.
* 🍲 **Deep Customization:** meal type (including *Cold and sweet*), regional style (Punjabi, Peshawari, Sindhi, Karachi, Balochi, Kashmiri), diet goal, *Healthy* vs. *Normal* style, spice level, servings, language, allergies, and budget.
* 💡 **"What can I cook?" ideas:** four real dish ideas with a short taste description and a picture, then a "tap what you already have" screen.
* 🤖 **Recipe AI + Verification Loop:** Groq drafts the recipe, Gemini checks that it is a real Pakistani dish and follows your rules, and Python checks budget and nutrition goals. If a check fails, or the AI answer is broken, the app repairs it once. *(These checks are AI-assisted only. They are not yet verified against published cookbooks.)*
* 💰 **Smart Budget Mode:** editable local market prices (`kg` or `pao`), a generated shopping list with local substitutes, and an estimated PKR cost.
* 🥗 **Calculated Nutrition:** per-serving calories, protein, carbs and fat computed in Python from a built-in lookup table, not guessed by the AI.
* ⏱️ **Interactive Cooking Mode:** a pinned step bar, a **Big step view**, timers (browser sound and vibration) on cooking steps only, follow-up edits (*Less spicy*, *Cheaper*, *I don't have X*), serving rescaling, one-click WhatsApp sharing, a `.txt` download, and dish pictures from Wikipedia.
* 🛡️ **Offline Demo Mode:** a saved **Chicken Karahi (home style)** recipe in the sidebar works instantly, with no API keys and no internet limits.

---

## 🧠 How It Works

```mermaid
flowchart LR
    A["📸 Photo / ⌨️ Text / 🎤 Voice"] --> B["Ingredient Agent<br/>Groq vision + Gemini"]
    B --> C["Chef Agent<br/>Groq gpt-oss-120b"]
    C --> D["Gemini check<br/>real Pakistani dish?"]
    C --> E["Python checks<br/>budget + nutrition"]
    D -->|problem: retry once| C
    E -->|problem: retry once| C
    D --> F["✅ Recipe, shopping list, timers"]
    E --> F
```

### Models

| Task | Primary Model | Fallback Model |
| :--- | :--- | :--- |
| **Read Fridge Photo** | Groq `qwen/qwen3.8-27b` | Gemini `gemini-3.5-flash-lite` |
| **Write Recipe & Ideas** | Groq `openai/gpt-oss-120b` | Gemini `gemini-3.5-flash-lite` |
| **Voice to Text** | Groq `whisper-large-v3-turbo` | — |
| **Double-Check Recipe** | Gemini `gemini-3.5-flash-lite` | Groq `openai/gpt-oss-120b` |

> 💡 **Tip:** all model names sit together in the `SETTINGS` block at the top of `app.py`. Your account may offer different models, so change them there if you see a model error. You can also switch between **Auto**, **Groq only**, and **Gemini only** from the sidebar.

---

## 📂 Project Structure

| File / Folder | Description |
| :--- | :--- |
| `app.py` | Main Streamlit application (generated by Cell 4 of the notebook) |
| `ai_chef_app_v5.ipynb` | Google Colab notebook with setup cells, the `app.py` generator, and a Cloudflare tunnel launcher |
| `requirements.txt` | Python dependencies (`streamlit>=1.40`, `openai`, `pillow`, `requests`, `pandas`) |
| `.streamlit/config.toml` | Dark kitchen UI theme (`#231a16` background, `#e07a5f` primary, `#f5e9d8` text) |
| `assets/` | Logo and images used in this README |
| `README.md` | This file |

---

## 🚀 Run Locally or in Colab

### Option A: Google Colab (matches the notebook)

1. Open `ai_chef_app_v5.ipynb` in Google Colab.
2. In **Secrets** (🔑), add `GROQ_API_KEY` and `GEMINI_API_KEY` and enable **Notebook access** for both.
3. Run cells **1 → 5** in order. They install the dependencies, write `.streamlit/config.toml`, `requirements.txt` and `app.py`, and launch Streamlit behind a `trycloudflare.com` link.

### Option B: Run Locally (Windows / Linux / macOS)

1. **Install Python 3.10+** from [python.org](https://www.python.org/) (on Windows, check *"Add Python to PATH"*).
2. **Install dependencies.** Open a terminal in this folder (and extract `app.py` from `ai_chef_app_v5.ipynb` if needed), then run:

   ```bash
   pip install -r requirements.txt
   ```
3. **Add your free API keys** as environment variables or in `.streamlit/secrets.toml`:

   ```toml
   GROQ_API_KEY = "your-groq-api-key"
   GEMINI_API_KEY = "your-gemini-api-key"
   ```

   *Free keys:* [Groq Console](https://console.groq.com/keys) and [Google AI Studio](https://aistudio.google.com/apikey)
4. **Launch the app:**

   ```bash
   streamlit run app.py
   ```

---

## 🔑 How API Keys Work

The app looks for API keys in this order:

1. **Environment variables** (`os.environ`, used in Colab and local shells)
2. **Streamlit Secrets** (`.streamlit/secrets.toml` locally, or Secrets on Streamlit Community Cloud)

No keys handy? Open the sidebar and click **Load saved demo recipe** to try the recipe screen offline.

> ⚠️ **Security warning:** never commit real API keys to GitHub. If a key is ever pushed by mistake, revoke it in your Groq or Google console and create a new one.

---

## ☁️ Deploy on Streamlit Community Cloud

1. Push `app.py`, `requirements.txt` and `.streamlit/config.toml` to a **public GitHub repository** (no keys inside).
2. Go to [share.streamlit.io](https://share.streamlit.io), sign in with GitHub, and click **Create app**.
3. Select this repository, branch `main`, and main file path `app.py`.
4. Open **Advanced settings → Secrets** and add:

   ```toml
   GROQ_API_KEY = "your-groq-api-key"
   GEMINI_API_KEY = "your-gemini-api-key"
   ```
5. Click **Deploy**. Every push to `main` updates the live app.

---

## ℹ️ Good to Know

* **Rate limits and fallback:** free API tiers have daily limits. If one is reached, AI Chef switches to the backup model, and **Demo Mode** always works.
* **Approximate data:** market prices are editable sample defaults, nutrition values are hand-entered approximations per 100 g raw (check them against USDA FoodData Central), and AI checks are not a substitute for cookbook verification.
* **Timers:** they ring only while the page is open.
* **Dish pictures:** they come from Wikipedia, so some dishes may have none.

## 🔭 Next Steps

* Add a sheet of real Pakistani recipes collected and checked by the team, so recipes can be compared against it and marked *Verified against references*.
* Test Urdu voice input with more speakers and accents.
* Replace the sample market prices with prices the user saves.

## 🎬 Demo and Slides

* 🎥 **Demo video:** *add link here*
* 📊 **Presentation:** *add link here*

## 👥 Team

Built for the **Agentic AI Course Hackathon (December 2026)** by:

* **[Sayyed Muhammad Rafeeq Shah](https://github.com/RafeeqShah)**
* **[Kaleemullah](https://github.com/Kaleemgamer90)**
* **[Momna Asghar](https://github.com/Momna-Asghar)**
* **[Muhammad Bilawal](https://github.com/MuhammadBilawal123)**
