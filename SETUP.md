# Ideopal

What this version does:

1. The student signs in with a name and roll number.
2. The student picks a branch, a domain and a project idea (Stage 1).
3. The agent prepares a foundation syllabus for the domain, a lesson for each topic and a 10-question test (Stage 2).
4. The student must score 50% or more to unlock the next topic. Progress is saved.

It works in **demo mode** without an API key (sample topics, lessons and tests), so you can try everything first.

---

## Part 1. Install what you need (do this once)

### 1.1 Install Python

**Windows**
1. Open https://www.python.org/downloads/ and click the yellow "Download Python" button.
2. Open the downloaded file.
3. **Tick the box "Add python.exe to PATH" at the bottom of the first window.** This is important.
4. Click "Install Now". When it says "Setup was successful", click Close.
5. Check it: press the Windows key, type `cmd`, press Enter. In the black window type `python --version` and press Enter. You should see something like `Python 3.12.x`. Any version 3.10 or newer is fine.

**Mac**
1. Open https://www.python.org/downloads/ and click "Download Python". Open the file and follow the installer.
2. Check it: press Command + Space, type `Terminal`, press Enter. Type `python3 --version` and press Enter. You should see `Python 3.10` or newer.

### 1.2 Install VS Code (a free editor, recommended)
Open https://code.visualstudio.com/ , download it and install it with the default options.

---

## Part 2. Get the project ready

1. Unzip `Ideopal.zip`. On Windows: right-click the file, choose "Extract All", then "Extract". Put the folder somewhere easy, for example Documents.
2. Open VS Code. Click File, then Open Folder, and choose the `Ideopal` folder.
3. Open a terminal inside VS Code: click Terminal in the top menu, then New Terminal. A panel opens at the bottom. It is already inside your project folder.
   - Windows tip: if the terminal says "PowerShell" and a command is refused with a red message about scripts, click the small arrow next to the + at the top right of the terminal panel and choose "Command Prompt".

4. Install the two packages the project needs. Type this and press Enter, then wait until it finishes:
   - **Windows:** `python -m pip install -r requirements.txt`
   - **Mac:** `python3 -m pip install -r requirements.txt`

---

## Part 3. Run it in demo mode

1. In the same terminal type:
   - **Windows:** `python -m streamlit run app.py`
   - **Mac:** `python3 -m streamlit run app.py`
2. If it asks for an email, just press Enter.
3. Your browser opens at http://localhost:8501 . If it does not, open that address yourself.
4. Try the whole flow:
   1. Type your name and roll number, click **Start**.
   2. Pick a branch and a domain. Click **Suggest project ideas**, then **Choose this project** on any idea.
   3. You see the topic list. Only Topic 1 is open. The others show a lock.
   4. Click **Open** on Topic 1, read the lesson, click **Take the test**.
   5. Answer all 10 questions and click **Submit answers**. In demo mode the correct answer for question 1 is Option A, question 2 is Option B, and so on, so you can test passing and failing.
   6. Pass (5 or more right) and Topic 2 unlocks. Fail and you see explanations and a **Retake** button.
5. Stop the app: click in the terminal and press **Ctrl + C**.

---

## Part 4. Switch on real AI (needs an API key)

1. Go to https://console.anthropic.com/ and create an account.
2. The API is pay-per-use and separate from a normal Claude chat plan. Open the billing page, add a small amount of credit, and set a spending limit.
3. Open the API Keys page, click Create Key, and copy the key. It is a long text. You can only see it once.
4. In VS Code, click File, then New Text File. Paste **only the key** on the first line. Do not add quotes or spaces.
5. Save it with File, then Save As, inside the `Ideopal` folder, with the exact name `api_key.txt`.
   - Windows tip: in Save As, set "Save as type" to "All files" if it offers that, otherwise Windows may add a second `.txt`. In VS Code the name you type is the name that is saved.
6. Run the app again (Part 3, step 1). The "Demo mode" warning in the left bar is now gone, and the ideas, syllabus, lessons and tests come from Claude.

**Keep the key secret.** Do not share the `api_key.txt` file, do not post it, and do not put it in a zip you send to anyone. If it leaks, delete that key on the API Keys page and make a new one.

How the cost is kept down: the syllabus for a domain and each lesson are made once and saved in the database. Each test attempt makes one new call, so retakes always have new questions.

---

## Part 5. Run the tests (optional but a good habit)

1. Type: `python -m pip install pytest` (Mac: `python3 -m pip install pytest`)
2. Type: `python -m pytest tests` (Mac: `python3 -m pytest tests`)
3. You should see all tests pass. They check the grading, the database, the unlock rule and a full click-through of the app. They never use your API key.

---

## Part 6. Where everything is

| File | What it does |
| --- | --- |
| `app.py` | The web pages. It decides what the student sees. |
| `config.py` | Settings. Change `PASS_MARK = 50` to change the pass mark everywhere. |
| `agent.py` | Stage 1: suggests project ideas. |
| `foundation.py` | Stage 2: writes the syllabus, the lessons and the tests. Each job has its own instructions. |
| `llm.py` | The one place that talks to Claude and checks the reply is valid JSON. |
| `grading.py` | Grades a test in code, using the stored answer key. The model never grades. |
| `progress.py` | The unlock rule: a topic opens only after the one before it is passed. |
| `db.py` | Saves students, syllabi, lessons and test attempts in `pmai.db`. |
| `branches.json` | All branches and domains. Add a domain by adding a line here. |
| `tests/` | The automatic tests. |

### What happens when a student clicks "Open" on a topic
1. `app.py` asks `foundation.get_lesson()` for the lesson.
2. It looks in the database (`db.py`). If the lesson is saved, it uses it. If not, it asks Claude through `llm.py`, checks the reply, and saves it.
3. When the student clicks "Take the test", `foundation.make_test()` writes 10 new questions.
4. When the student submits, `grading.grade()` marks the answers, `db.save_attempt()` saves the score, and `progress.py` decides what unlocks.

### Things to try so you learn
- Change `PASS_MARK` in `config.py` to 70, rerun, and see the pass rule change.
- Change a rule in `SYLLABUS_SYSTEM` in `foundation.py` (for example "6 to 10 topics" to "5 to 7 topics") and see the syllabus change for a new domain.

---

## Part 7. If something goes wrong

| What you see | What to do |
| --- | --- |
| `python is not recognized` (Windows) | Python was installed without "Add to PATH". Run the installer again, choose Modify, and tick the PATH option. Then open a new terminal. |
| `streamlit is not recognized` | Use the long form: `python -m streamlit run app.py` (Mac: `python3 -m streamlit run app.py`). |
| Red message about running scripts (PowerShell) | Change the terminal to Command Prompt (see Part 2, step 3). |
| The browser shows nothing | Open http://localhost:8501 yourself. Make sure the terminal is still running the app. |
| "Could not get ideas" or "Could not prepare the syllabus" with an authentication message | The key is wrong. Check `api_key.txt` has only the key, on one line, with no quotes. |
| The same message mentions credit, billing or a limit | Add credit or raise the limit on the console billing page. |
| The error says the reply could not be used | The model's reply was badly formed twice. Click the button again. If it keeps happening, tell your builder (the app already retries once). |
| You want to start fresh | Stop the app (Ctrl + C), delete the file `pmai.db`, and run again. This erases all students and progress. |
| Anything else | Copy the red text from the terminal or the browser and send it. That text is the clue. |

---

## What comes next
Stage 3: after the foundations are passed, the agent writes the full project plan, with title options and a block diagram, and splits the project into learning sections with tests.

## Using a free Google (Gemini) key instead of a Claude key

1. Open https://aistudio.google.com/apikey, sign in, click **Create API key**, and copy it.
2. In this folder make a file named `gemini_key.txt` that holds only the key.
3. Check it with `python gemini_test.py`. You should see `WORKED`.
4. If both keys exist, the Google key is used. If Google says the model name is not found,
   open AI Studio, copy a current Flash model name, and run `set GEMINI_MODEL=that-name` before starting the app.

## Exam protection
See EXAM_SECURITY.md. Files: `examguard.py`, `exam_guard_component/index.html`. Optional: `admin_key.txt`.

## Paper and book (Stages 4 and 5)
After every build section is passed, open "Paper and book": fill in your details, then write the IEEE paper and the JNTUA
project book and download them as Word files. Yellow [STUDENT: ...] marks are values only you can supply.
Needs `pip install python-docx`. Diagrams are drawn into the book by Ideopal itself (no extra program needed).
See DEPLOY.md for hosting and mobile use.
