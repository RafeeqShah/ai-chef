# 🍳 AI Chef

*Show me your kitchen or fridge, and I will cook something for you!*
*Your Ingredients. Your Budget. Your Taste. Your Personal Chef.*

AI Chef is a Streamlit web app built for the Agentic AI Course Hackathon (December 2026). Upload a fridge photo—or type or speak in Urdu, Roman Urdu, Hindi script, or English—and the app identifies ingredients, suggests real Pakistani dishes, generates recipes with local measures (`pao`, `katori`, `chamach`, `kg`), cross-checks them, and calculates shopping costs and estimated nutrition in Python.

**Live App:** 'https://ai-chef-hgqzzyyc7dz6k928dmlezk.streamlit.app'
**Repository:** 'https://github.com/RafeeqShah/ai-chef'

## What it does
- **Multimodal input:** Fridge/ingredient photo detection (with optional Gemini second pass), comma/conjunction text parsing, voice input, and categorized drawers (`veg`, `meat`, `daal`, `basic`, `other`) with per-item quantities and units.
- **Two layouts:** step by step (one question per screen) or everything on one page.
- **Auto mode:** say everything once and the app picks all the steps.
- **Choices:** meal type, region, food goal, people, language, allergies, budget.
- **Recipe AI + checker:** one model writes the recipe and Gemini double-checks it. A broken answer is repaired once.
- **Budget mode:** editable market prices, shopping list with cost.
- **Cooking mode:** step cards, timers on cooking steps, WhatsApp share, recipe download.
- **Demo mode:** a saved recipe that works without any API key or internet limits.

## How the AI part is set up
| Task | First choice | Backup |
|---|---|---|
| Read photo | Groq `qwen/qwen3.8-27b` | Gemini |
| Recipe & dish ideas | Groq `openai/gpt-oss-120b` | Gemini |
| Speech to text | Groq `whisper-large-v3-turbo` | none |
| Recipe cross-check | Gemini `gemini-3.5-flash-lite` | Groq |

Model names are in one place at the top of `app.py` (the SETTINGS block). If a name stops working, check your Groq and Gemini consoles and change it there.

## Files
| File | What it is |
|---|---|
| `app.py` | the whole app |
| `requirements.txt` | Python libraries |
| `.streamlit/config.toml` | dark kitchen theme |
| `.streamlit/secrets.toml.example` | example of where keys go (no real keys) |
| `.gitignore` | keeps keys and junk files out of Git |
| `notebooks/ai_chef_app_v5.ipynb` | the Colab version we built it in |

## Run it on your own computer (Windows)
1. Install Python 3.10 or newer from python.org (tick "Add Python to PATH").
2. Open CMD in this folder and run:
   ```
   pip install -r requirements.txt
   ```
3. Add your free keys (pick one way):
   - Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and paste your keys, **or**
   - just start the app and paste the keys in the **🔑 API keys** box on the page.
4. Start it:
   ```
   streamlit run app.py
   ```

Free keys: Groq at https://console.groq.com/keys and Gemini at https://aistudio.google.com/apikey

## Keys: how they work
The app looks for keys in this order: keys typed in the page (this browser session only, never saved) → environment variables (Colab) → Streamlit secrets. No keys at all? Use **Load saved demo recipe** in the sidebar.

**Never upload real keys to GitHub.** If a key is ever uploaded by mistake, delete it in the Groq or Google console and make a new one.

## Deploy on Streamlit Community Cloud
1. Push this repo to GitHub (public).
2. Go to https://share.streamlit.io, sign in with GitHub, click **Create app**.
3. Pick this repo, branch `main`, main file `app.py`.
4. Open **Advanced settings → Secrets** and paste:
   ```
   GROQ_API_KEY = "your key"
   GEMINI_API_KEY = "your key"
   ```
5. Click **Deploy**. Every later push to `main` updates the live app.

## Limits to know
Free API plans have daily limits. If a limit is reached the app tries the backup model, and Demo mode always works.

## Team
Built for the agentic AI course hackathon.
