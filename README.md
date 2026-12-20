<div align="center">

<img src="assets/logo.svg" alt="AI Chef" width="720">

### *Show me your kitchen, and I will cook something for you!*

[![Live App](https://img.shields.io/badge/Live_App-Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://ai-chef-hgqzzyyc7dz6k928dmlezk.streamlit.app) [![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/) [![Groq](https://img.shields.io/badge/Powered_by-Groq-F55036?style=for-the-badge)](https://console.groq.com/) [![Gemini](https://img.shields.io/badge/Checked_by-Gemini-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://aistudio.google.com/) [![Hackathon](https://img.shields.io/badge/Agentic_AI-Hackathon_2026-blueviolet?style=for-the-badge)](#-team)

**[▶ Open the live app](https://ai-chef-hgqzzyyc7dz6k928dmlezk.streamlit.app)**

</div>

---

## Overview

**AI Chef** is an AI cooking assistant for Pakistani kitchens. Take a photo of your fridge, or type or speak what you have in **Urdu, Roman Urdu, Hindi script or English**. AI Chef suggests real Pakistani dishes, writes the full recipe with local measures (`pao`, `katori`, `chamach`, `kg`), checks it, and gives you a shopping list with the cost and the nutrition per serving.

Built for the **Agentic AI Course Hackathon (December 2026)**.

**Live app:** [http://ai-chef-hgqzzyyc7dz6k928dmlezk.streamlit.app/](http://ai-chef-hgqzzyyc7dz6k928dmlezk.streamlit.app/)

## The Problem

Most people decide what to cook by looking into the fridge and guessing. Recipe apps assume you already know the dish, use foreign measures and ingredients, and ignore your budget. AI Chef starts from what you actually have, speaks your language and your measures, and stays inside your budget.

## Why an AI Layer?

| Challenge | How AI Chef handles it |
| :--- | :--- |
| Fridge photos and spoken Urdu are messy | Vision and speech models turn them into a clean ingredient list |
| A recipe must fit your ingredients, diet, budget and language | A language model adapts a real dish to all of them |
| One AI can be wrong or invent dishes | A second AI (Gemini) checks the first one |
| Money and calories must be exact | Plain Python calculates the shopping cost and nutrition, not the AI |
| Free AI services can be busy | The app switches to a backup model, and a saved demo recipe always works |

## Features

- 📸 **Snap, type or speak:** photo ingredient detection, typed lists, or voice input with a chosen speaking language (Urdu, English or Auto)
- 🧭 **Two layouts:** a guided **Step by step** mode with flashcards, or **All on one page**
- ⚡ **Auto mode:** say everything once and get the recipe straight away
- 💡 **"What can I cook?"** four real dish ideas with a taste line and a picture
- 🍲 **Personal choices:** meal type, regional style (Punjabi, Peshawari, Sindhi, Karachi, Balochi, Kashmiri), Healthy or Normal, spice, servings, allergies and language
- 💰 **Budget mode:** editable market prices per `kg` or `pao`, a shopping list with local substitutes, and an estimated PKR cost
- 🥗 **Nutrition per serving:** calories, protein, carbs and fat calculated in Python
- ⏱️ **Cooking mode:** a pinned step bar, a big step view, timers on cooking steps, and a **Change this recipe** panel (less spicy, cheaper, serve more people, swap an ingredient)
- 📲 **Share and save:** WhatsApp sharing and a recipe download
- 🛡️ **Demo mode:** a saved recipe that works with no internet or API limits

## How It Works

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

| Task | Primary model | Backup |
| :--- | :--- | :--- |
| Read the fridge photo | Groq `qwen/qwen3.8-27b` | Gemini `gemini-3.5-flash-lite` |
| Write recipes and ideas | Groq `openai/gpt-oss-120b` | Gemini `gemini-3.5-flash-lite` |
| Voice to text | Groq `whisper-large-v3-turbo` | none |
| Check the recipe | Gemini `gemini-3.5-flash-lite` | Groq `openai/gpt-oss-120b` |

## Tech Stack

Python · Streamlit · Groq API · Google Gemini API · Whisper · Pillow · Requests

## Notes

- Recipe checks are AI-assisted and are not yet verified against published cookbooks.
- Market prices are editable sample values, and nutrition values are approximate figures per 100 g of raw ingredient.
- Free API plans have daily limits. The app switches to a backup model, and Demo mode always works.

<details>
<summary><b>Run it yourself</b></summary>

<br>

**Google Colab**

1. Open `ai_chef_app_v5.ipynb` in Google Colab.
2. In **Secrets** (🔑), add `GROQ_API_KEY` and `GEMINI_API_KEY`, and enable *Notebook access*.
3. Run cells 1 to 5 in order, then open the link printed by the last cell.

**Local**

```bash
pip install -r requirements.txt
streamlit run app.py
```

Add your free keys (from [Groq Console](https://console.groq.com/keys) and [Google AI Studio](https://aistudio.google.com/apikey)) as environment variables or in `.streamlit/secrets.toml`:

```toml
GROQ_API_KEY = "your-groq-api-key"
GEMINI_API_KEY = "your-gemini-api-key"
```

Never commit real API keys to GitHub.

</details>

## 👥 Team

* **[Sayyed Muhammad Rafeeq Shah](https://github.com/RafeeqShah)**
* **[Kaleemullah](https://github.com/Kaleemgamer90)**
* **[Momna Asghar](https://github.com/Momna-Asghar)**
* **[Muhammad Bilawal](https://github.com/MuhammadBilawal123)**
