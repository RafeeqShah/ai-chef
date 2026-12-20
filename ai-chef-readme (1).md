<div align="center">

# 🍳 AI Chef

### *Show me your kitchen or fridge, and I will cook something for you.*

<p> <img src="https://img.shields.io/badge/Streamlit-FF4B4B?style=flat-square&logo=streamlit&logoColor=white" alt="Streamlit" /> <img src="https://img.shields.io/badge/Groq-F55036?style=flat-square&logo=fastapi&logoColor=white" alt="Groq" /> <img src="https://img.shields.io/badge/Google_Gemini-4285F4?style=flat-square&logo=google&logoColor=white" alt="Gemini" /> <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" /> <img src="https://img.shields.io/badge/Cuisine-Pakistani\_🇵🇰-01411C?style=flat-square" alt="Pakistani Cuisine" /> </p>

<p> An agentic AI culinary assistant that turns a photo, text, or voice note of your fridge<br/> (in <b>Urdu, Roman Urdu, or English</b>) into authentic Pakistani recipes and a budget shopping list. </p>

<br/>

[✨ Features](#-features)  •  [🧠 How It Works](#-how-it-works)  •  [💻 Quick Start](#-quick-start)  •  [🚀 Deploy](#-deploy-on-streamlit)

<br/>

</div>

---

## ✨ Features

* **📸 Snap, Type, or Speak** — Upload a fridge photo, type what you have, or speak in **Urdu, Roman Urdu, or English** via Whisper.
* **🎛️ Three Ways to Cook** — Pick **Step-by-Step** (one question per screen), **All-in-One Page**, or **Auto Mode**.
* **🍛 Authentic Pakistani Dishes** — Tailor results by meal type, region, food goal, servings, language, allergies, and budget.
* **🤖 Recipe AI + Checker** — One model drafts the recipe while Gemini double-checks and repairs any issues automatically.
* **💰 Smart Budget Mode** — Edit local market prices, generate a shopping list, and see your estimated total cost.
* **⏱️ Interactive Cooking Mode** — Card-by-card steps, built-in timers, recipe downloads, and one-tap **WhatsApp sharing**.
* **🧪 Offline Demo Mode** — Try a saved recipe anytime with **no API key** or internet limits.

---

## 🧠 How It Works

Each task uses a fast primary model with an automatic backup if a free rate limit is hit.

| Task | Primary Model | Backup |
| :--- | :--- | :--- |
| 👁️ **Read Fridge Photo** | Groq `qwen/qwen3.8-27b` | Gemini |
| ✍️ **Write Recipe** | Groq `openai/gpt-oss-120b` | Gemini |
| 🎙️ **Voice to Text** | Groq `whisper-large-v3-turbo` | — |
| ✅ **Double-Check & Repair** | Gemini `gemini-3.5-flash-lite` | Groq |

> All model names are kept in one place at the top of `app.py` inside the `SETTINGS` block.

---

## 💻 Quick Start

<details> <summary><b>Click to expand local setup instructions</b></summary>

<br/>

**1. Clone the repo**

```bash
git clone https://github.com/RafeeqShah/ai-chef.git
cd ai-chef
```

**2. Install dependencies** *(Python 3.10+ required)*

```bash
pip install -r requirements.txt
```

**3. Add your free API keys** Get free keys from [Groq Console](https://console.groq.com/keys) and [Google AI Studio](https://aistudio.google.com/apikey), then either:

* Paste them in the **🔑 API keys** box in the app sidebar *(browser session only)*, **or**
* Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and paste them there.

**4. Run the app**

```bash
streamlit run app.py
```

> **🔒 Security:** Never commit real API keys to GitHub. If a key is ever exposed, revoke it immediately and generate a new one.

</details>

---

## 🚀 Deploy on Streamlit

1. Push this repository to **GitHub** (Public).
2. Go to [share.streamlit.io](https://share.streamlit.io) → **Create app**.
3. Choose repository `ai-chef`, branch `main`, and main file `app.py`.
4. Under **Advanced settings → Secrets**, paste:

   ```toml
   GROQ_API_KEY = "your_groq_api_key_here"
   GEMINI_API_KEY = "your_gemini_api_key_here"
   ```
5. Click **Deploy**. Future pushes to `main` update the app automatically.

---

## 📂 Project Structure

<details> <summary><b>Click to view files</b></summary>

<br/>

```text
ai-chef/
├── app.py                          # Main Streamlit app
├── requirements.txt                # Python libraries
├── .gitignore                      # Keeps keys & junk files out of Git
├── README.md                       # Project overview
├── notebooks/
│   └── ai_chef_app_v5.ipynb        # Original Colab notebook
└── .streamlit/
    ├── config.toml                 # Dark kitchen theme
    └── secrets.toml.example        # API key template
```

</details>

---

<div align="center">

<sub>Built with ❤️ for the Agentic AI Course Hackathon</sub>

</div>