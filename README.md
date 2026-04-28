# 🌐 TripMind: Multi-Agent Autonomous Trip Planner

[![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)](https://fastapi.tiangolo.com/)
[![Gemini](https://img.shields.io/badge/Gemini%20AI-4285F4?style=for-the-badge&logo=google)](https://deepmind.google/technologies/gemini/)
[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)

**TripMind** is a production-level agentic AI system designed to solve complex travel planning problems. Unlike traditional search engines, TripMind employs multiple independent AI agents that reason, negotiate, and self-correct to find the perfect trip within your constraints.

---

## 🧠 The Agentic Architecture

The system is powered by 4 specialized agents, each with its own "personality" and reasoning logic:

1.  **💰 Budget Agent**: Focused solely on minimizing costs. It will sacrifice comfort and time to save every rupee.
2.  **⚡ Time Agent**: Obsessed with speed. It prioritizes direct flights and the fastest transport modes, even if they cost more.
3.  **✦ Comfort Agent**: Seeks the premium experience. It looks for 5-star hotels and high-comfort transport modes.
4.  **⚖️ Manager Agent**: The orchestrator. It listens to all proposals, identifies conflicts (e.g., Budget vs. Comfort), and makes the final decision based on your primary preference.

### 🔄 Self-Correction Loop
If the final plan fails any constraints (e.g., slightly over budget), the system enters a **Self-Correction Loop**. It feeds the failure reasoning back to the agents, who then re-adjust their search parameters to find a valid solution.

---

## ✨ Key Features

- **Real-World Scraping**: Fetches live data from major travel platforms using robust scraping logic.
- **Reliable Fallbacks**: If scraping is blocked, the system seamlessly switches to a high-fidelity fallback database to ensure a 100% uptime experience.
- **Parallel Reasoning**: Agents run concurrently to minimize latency.
- **Premium Dashboard**: A modern, glassmorphic UI that provides transparency into the "Inner Monologue" of each agent.
- **Constraint Validation**: 7-layer validation check for budget, duration, and data sanity.

---

## 🛠️ Tech Stack

- **Backend**: Python, FastAPI
- **LLM**: Google Gemini AI (1.5 Flash)
- **Scraping**: BeautifulSoup4, Requests (with browser-mimicking headers)
- **Frontend**: Vanilla JS, CSS3 (Glassmorphism, CSS Variables, Orbs)
- **Orchestration**: Manual Agentic Workflow (No heavy frameworks for maximum transparency)

---

## 🚀 Getting Started

### 1. Clone the repository
```bash
git clone https://github.com/KevinVinu/TripMind.git
cd TripMind
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Setup Environment
Create a `.env` file:
```env
GEMINI_API_KEY=your_actual_key_here
LOG_LEVEL=INFO
```

### 4. Run the app
```bash
python -m uvicorn main:app --reload
```
Open **[http://localhost:8000](http://localhost:8000)** in your browser.

---

## 🗺️ Supported Routes (Live/Fallback)
The system is optimized for major Indian routes including:
- Delhi ↔ Mumbai
- Delhi ↔ Bangalore
- Mumbai ↔ Goa
- Bangalore ↔ Delhi
- *...and generic support for any city combination!*

---

## 🛡️ License
Distributed under the MIT License. See `LICENSE` for more information.

Built with ❤️ by [Kevin Vinu](https://github.com/KevinVinu)
