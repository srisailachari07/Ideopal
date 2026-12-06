# Ideopal

An AI mentor for B.Tech final-year and mini projects. It takes a student from a blank page to a finished project:

1. **Project idea:** pick a branch and domain, get ideas that fit (Major or Minor project).
2. **Foundations:** a syllabus, lessons and tests for each project. Pass a test to unlock the next topic.
3. **Plan and build:** parts list with shop prices, software list with install steps, diagrams, then build sections with
   step-by-step instructions, complete code files, wiring tables, checks and tests.
4. **IEEE paper and project book:** written from what the student actually built, exported to Word.
5. **Reviews and viva:** practice questions for the college review panels.

It runs on a free Google Gemini key. Without a key it runs in demo mode with sample content.

## Run it on your computer

```bash
git clone https://github.com/<your-username>/ideopal.git
cd ideopal
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Then open http://localhost:8501. Python 3.10 or newer is needed. Diagrams in the book are drawn by Ideopal itself, so nothing else needs installing.

## Add your Gemini key

Get a free key at https://aistudio.google.com/apikey, then do **one** of these:

- Put it on the first line of a file named `gemini_key.txt` in the project folder, or
- Set the environment variable `GEMINI_API_KEY`.

Never commit a key. `gemini_key.txt`, `.env` and the database are already in `.gitignore`.

## Run it in the browser with GitHub Codespaces

On the repository page press **Code, Codespaces, Create codespace on main**. It installs everything and starts the app.
For the AI, add your key under **Settings, Secrets and variables, Codespaces** with the name `GEMINI_API_KEY`.

## Tests

```bash
python -m pytest -q
```

## Folders

| File or folder | What it is |
|---|---|
| `app.py`, `ui.py` | The Streamlit pages and the look |
| `foundation.py`, `buildguide.py`, `parts.py`, `toolguide.py` | Foundations, build guides, parts prices, software install guide |
| `db.py`, `auth.py`, `progress.py` | Accounts, saved progress, unlocking |
| `examguard.py`, `exam_guard_component/` | Supervised test rules |
| `tests/` | Automated tests |
| `SETUP.md` | Step-by-step setup for beginners (Windows and Mac) |

## Privacy

Student data stays in a local SQLite file (`pmai.db`) that is never uploaded to GitHub.

## Keep student data after restarts

See [ONLINE_DATABASE.md](ONLINE_DATABASE.md) to use a free online Postgres database (Neon or Supabase) on the hosted app.
