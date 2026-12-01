# 🎓 Campus AI — University Course Assistant

Campus AI is an AI-powered admissions assistant for **Campus University**. It answers questions about programs, fees, eligibility, semester subjects, and the admission process, and it includes a full administrative portal for managing the catalogue and reviewing conversations.

The assistant runs on a local **Ollama** model (`qwen3:1.7b`) by default, so no paid API key is required. Conversations and settings are stored in **MongoDB Atlas** when it is reachable, with an automatic local JSON fallback for offline use.

> **Developed by:** T, Bala ruban & V, Mathan raj  
> **Contact:** [balarupant@gmail.com](mailto:balarupant@gmail.com) · [mathanraj9351@gmail.com](mailto:mathanraj9351@gmail.com)

![Campus AI project image](static/campus-bg.jpg)

---

## ✨ Features

### Conversational assistant
- Natural answers about courses, fees, subjects, eligibility, and admissions
- Streaming responses powered by Ollama `qwen3:1.7b`
- Persistent conversation history with a searchable recent-chats sidebar
- Suggested questions, feedback buttons, and a live backend status indicator
- Graceful, actionable error messages when the model or database is unavailable
- Clear **Chat · Home · Admin** navigation on every screen

### Administrative portal (`/admin`)
- **Overview** — conversation volume, user activity, and top questions
- **Chat Analytics** — trends, course interest, and CSV/JSON export
- **Course Management** — add, rename, edit, import, and export programmes
- **FAQ / Knowledge Base** — add, review, delete, and enable/disable prompt injection
- **Users** — session activity, user insights, and old-session cleanup
- **Settings** — model options, system prompt, greeting, examples, and password security
- **Health** — storage path, model backend, configuration, and audit log

The portal is password protected, supports password changes, and records administrative actions in an audit log.

### Design
- "Academic Luxury" interface: warm white surfaces, charcoal type, and champagne accents
- Playfair Display headings paired with Manrope body text
- A softly blurred campus courtyard image behind the app
- Responsive layouts for chat, landing page, and admin screens

---

## 🛠️ Tech stack

| Area | Technology |
|------|------------|
| Frontend | Streamlit |
| AI model | Ollama (`qwen3:1.7b`) |
| Database | MongoDB Atlas, with a local JSON fallback |
| Charts | Plotly |
| Auth | bcrypt hashes, hashed session tokens, login rate limiting |
| Language | Python 3.10+ |

---

## ⚡ Quick start

### Prerequisites
- Python 3.10 or newer
- [Ollama](https://ollama.com/download) installed and running
- The `qwen3:1.7b` model pulled locally
- A MongoDB Atlas connection string (optional; the local fallback works without one)

### 1. Clone the repository

```bash
git clone https://github.com/your-username/university-chatbot.git
cd university-chatbot
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it:

```bash
# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Pull the model and start Ollama

```bash
ollama pull qwen3:1.7b
ollama serve
```

Keep `ollama serve` running in a separate terminal.

### 5. Configure secrets

Copy the example file and fill in your own values:

```bash
# Windows PowerShell
Copy-Item .streamlit\secrets.toml.example .streamlit\secrets.toml

# macOS / Linux
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

```toml
# Local Ollama (recommended)
OLLAMA_HOST = "http://localhost:11434"
OLLAMA_MODEL = "qwen3:1.7b"

# MongoDB Atlas (optional)
MONGO_URI = "mongodb+srv://username:password@cluster.mongodb.net/"

# Ollama Cloud (optional fallback)
# OLLAMA_API_KEY = "your_ollama_api_key"

# Optional local-store override
# LOCAL_DB_PATH = "C:/path/to/local_db.json"
```

> **Note:** If `MONGO_URI` is missing or Atlas cannot be reached, the app automatically stores data in a local JSON file. No configuration change is needed.

### 6. Run the app

```bash
streamlit run app.py
```

On Windows you can also use:

```powershell
py -m streamlit run app.py
```

Open <http://localhost:8501>.

| Page | URL |
|------|-----|
| Chat | <http://localhost:8501/> |
| Home | <http://localhost:8501/Home> |
| Admin | <http://localhost:8501/admin> |

---

## 🔐 Admin access

- **URL:** <http://localhost:8501/admin>
- **Default username:** `campus_admin`
- **Default password:** `campus_admin_init`

Change the password immediately after your first login. Open **Admin → Settings → Security**, or use the **Change password** option on the sign-in screen. The dashboard also shows a warning while the default password is still active.

Security behaviour:
- Passwords are hashed with bcrypt; plaintext passwords are never stored.
- Session tokens are random, stored only as SHA-256 hashes, and expire after 12 hours.
- Five failed logins in ten minutes trigger a five-minute lockout.
- Changing a password invalidates existing sessions.
- Administrative actions are written to the audit log.

> **Important:** The default credentials are intentionally documented for local evaluation. Change them before exposing the app to a network. Never commit `.streamlit/secrets.toml`.

---

## 📁 Project structure

```text
.
├── .streamlit/
│   ├── config.toml        # Theme and server settings
│   ├── secrets.toml       # Local secrets (not committed)
│   └── secrets.toml.example
├── core/
│   ├── __init__.py
│   └── llm.py             # Ollama backend and streaming helpers
├── data/
│   └── local_db.json      # Local sample/seed JSON store
├── pages/
│   ├── Home.py            # Landing page
│   └── admin.py           # Administrative portal
├── Resources/
│   └── Logo.png           # Project logo asset
├── static/
│   └── campus-bg.jpg      # Blurred campus background (project image)
├── ui/
│   ├── __init__.py
│   └── theme.py           # Academic Luxury design system
├── .gitignore
├── app.py                 # Chat interface
├── database.py            # MongoDB Atlas + local fallback data layer
├── LICENSE
├── local_store.py         # JSON-backed pymongo-compatible store
├── README.md              # Project documentation and setup guide
└── requirements.txt
```

### Where data is stored

- **MongoDB Atlas** is used whenever the cluster responds to a ping.
- Otherwise, data is saved to `%LOCALAPPDATA%\CampusAI\local_db.json` on Windows (or `~/CampusAI/local_db.json` elsewhere).
- Set `LOCAL_DB_PATH` in `.streamlit/secrets.toml` or as an environment variable to choose a different file.
- The app reconnects to Atlas automatically on the next start once the cluster is available again.
- **Admin → Health** shows the exact store path and file size currently in use.

---

## ⚡ Performance notes

The app is tuned for a local demo machine:

- Database reads used for dashboards are cached for 15–60 seconds.
- The local JSON store caches the file's modification time instead of re-reading it before every query.
- Local-store writes are atomic and only happen on real changes, not on every Streamlit rerun.
- `last_active` is refreshed at most once every five minutes per session.
- Admin session verification no longer writes to the database on every widget interaction.
- Chat history and analytics are bounded (`500` rows in analytics, `30` rows in the sidebar).
- The blurred background is a fixed, pre-sized image with GPU-friendly rendering.

If the app feels slow on first load, it is usually MongoDB Atlas timing out. The app waits up to 2.5 seconds for Atlas, then switches to the local store. Set `MONGO_URI = ""` to skip Atlas entirely.

---

## 🧪 Troubleshooting

| Symptom | Fix |
|---------|-----|
| "Ollama is not reachable" | Start Ollama with `ollama serve` and confirm `OLLAMA_HOST` is correct. |
| "Model not found" | Run `ollama pull qwen3:1.7b`. |
| Atlas connection error | Check the cluster status and IP allowlist. The app will continue with the local store. |
| Home or Admin link does nothing | Confirm the server is running and use `/Home` or `/admin` directly. Internal links use plain anchors so they work even when Streamlit's built-in page navigation is hidden. |
| Admin login fails | Confirm the store contains the default admin. On Windows, delete `%LOCALAPPDATA%\CampusAI\local_db.json` and restart to recreate it. |
| Admin is locked out | Wait five minutes, or restart the server to clear the in-memory rate limiter. |
| Background image missing | Ensure `static/campus-bg.jpg` exists and `enableStaticServing = true` is set in `.streamlit/config.toml`. |
| First page load is slow | Atlas is timing out; wait for the local fallback or clear `MONGO_URI`. |

---

## 🤝 Contributing

Contributions are welcome.

1. Fork the repository.
2. Create a feature branch: `git checkout -b feature/your-feature`
3. Commit your changes: `git commit -m "Add your feature"`
4. Push the branch: `git push origin feature/your-feature`
5. Open a pull request.

Please keep the existing code style and include tests or screenshots where practical.

---

## 📜 License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

---

## ✍️ Created by

- **T, Bala ruban** — [balarupant@gmail.com](mailto:balarupant@gmail.com)
- **V, Mathan raj** — [mathanraj9351@gmail.com](mailto:mathanraj9351@gmail.com)

---

## 🙏 Thank you

<div style="font-family:Georgia, serif; font-size:20px; font-style:italic; color:#B49A75; text-align:center; margin:20px 0;">
  Thank you for using Campus AI — University Course Assistant
</div>

<div style="font-family:'Courier New', monospace; font-size:16px; color:#242424; text-align:center; margin-bottom:20px;">
  Brought to you by T, Bala ruban &amp; V, Mathan raj
</div>
