# Deploying Ideopal

Student accounts, progress and drafts are stored in one file, `pmai.db`. Whatever you choose, that file must sit on a disk that
survives restarts, and you must back it up. Hosts that wipe files on restart (Streamlit Community Cloud, free tiers) will lose all
student data, so use them only for a demo.

Files in this folder that deployment uses: `Dockerfile`, `docker-compose.yml`, `render.yaml`, `.env.example`, `backup.py`.

---------------------------------------------------------------------------------------------------------------------

## Option A: Render (easiest hosted option, gives an https link)

Needs a GitHub account and a Render account. The service needs a paid plan, because only paid plans can have a persistent disk.
Check Render's current pricing page before you start.

1. Put the project on GitHub as a PRIVATE repository.
   - Install Git for Windows, then in the project folder run:
     `git init`, `git add .`, `git commit -m "first version"`
   - On github.com create a new private repository, then follow the two commands it shows (`git remote add origin ...` and `git push -u origin main`).
   - Check that `gemini_key.txt`, `api_key.txt`, `admin_key.txt` and `pmai.db` are NOT uploaded. The `.gitignore` already excludes them.
2. On render.com choose New, then Blueprint, and select your repository. Render reads `render.yaml`.
3. When asked, fill in the two secret values:
   - `GEMINI_API_KEY`: your Google key.
   - `PMAI_ADMIN_PASSWORD`: a long password for the invigilator panel.
4. Press Apply. The first build takes a few minutes. You then get an address like `https://project-mentor-ai.onrender.com`.
5. Open the address, create a test account and walk through the app once.
6. To use your own address (for example mentor.yourcollege.edu), add a custom domain in Render's settings and follow its DNS steps.

To update later: change the files, run `git add .`, `git commit -m "update"`, `git push`. Render rebuilds by itself.

## Option B: A college server or a rented Linux machine (full control)

You need a Linux machine with Docker installed (a small virtual server is enough).

1. Copy the project folder to the machine.
2. In the folder: `cp .env.example .env`, then edit `.env` and set the Google key and the invigilator password.
3. Start it: `docker compose up -d --build`
4. It now runs on port 8501. Put it behind HTTPS before real students use it (for example with Caddy or Nginx and a free
   certificate). Never expose plain http over the internet, because passwords would travel unprotected.
5. Update later: copy the new files, run `docker compose up -d --build` again. Student data stays in the `mentor-data` volume.

## Option C: One lab computer, no Docker (for exams in a lab)

1. Run `python -m streamlit run app.py` on the lab computer.
2. Students on the same network open the Network URL it prints.
3. For exam sessions set `PMAI_REQUIRE_EXAM_CODE=1` first (see EXAM_SECURITY.md).

---------------------------------------------------------------------------------------------------------------------

## Backups (do this weekly, and before every update)
- Local run: `python backup.py` makes a copy in the `backups` folder (the newest 30 are kept).
- Docker: `docker compose exec mentor python backup.py`
- Render: open the service's Shell tab and run `python backup.py`, then download the copy, or use Render's disk snapshots.
Copy backups to another place (a different computer or cloud drive).

## First-run checklist
- [ ] Opened the site over https and created a test account.
- [ ] Logged out and back in; progress was kept.
- [ ] Set a strong invigilator password and tried "Make a new exam code".
- [ ] Wrote one test paper and one book draft to confirm the Google key works on the server.
- [ ] Made a backup and checked the file exists.
- [ ] Told students what is stored: name, roll number, scores, drafts and exam rule violations.

## Using it on a phone
Open the https address in Chrome (Android) or Safari (iPhone), then choose Add to Home Screen. The layout adapts to small
screens. Exam locking on phones is weaker (iPhone browsers have no full screen), so hold real exams on lab computers.

## Limits to know about
- The Google (Gemini) free key has daily and per-minute limits. If many students write books at once, requests will slow down
  or fail with a 429/503 message. Use a paid Google key for a full class.
- The app runs as one process using SQLite. That is comfortable for a class or a department (tens of students at a time).
  For several hundred students at the same time the database layer would need to move to PostgreSQL.

## Settings added in Update 13

| Setting | Default | What it does |
|---|---|---|
| `PMAI_VERIFY_KEYS` | on | A second AI pass solves each test question blind and drops the ones where it disagrees with the answer key. Set to `0` to save API calls. |
| `PMAI_REQUIRE_EVIDENCE` | on | The section test unlocks only after the evidence check-in (a picture and three answers). Set to `0` to make it optional. |

Staff: put a password in `admin_key.txt`, open the sidebar "Invigilator" box, then "Open the staff page" to accept or dismiss question reports.
Privacy: students accept the notice when they create an account (existing accounts are asked once). Review the notice text with your college.
