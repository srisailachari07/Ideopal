# How to install this update (Windows, PowerShell)

Your project folder in these steps: D:\Sai_Project\Ideopal\Ideopal   (change it if yours is different)

## A. Back up first (1 minute)
    Copy-Item D:\Sai_Project\Ideopal\Ideopal\pmai.db D:\Sai_Project\pmai_backup.db
If there is no pmai.db, skip this.

## B. Put the new files in
1. Download Ideopal_update6.zip into D:\Sai_Project
2. Extract it into a NEW empty folder:
       Expand-Archive D:\Sai_Project\Ideopal_update6.zip D:\Sai_Project\update6
3. Copy everything over the project (it will not touch pmai.db):
       Copy-Item D:\Sai_Project\update6\* D:\Sai_Project\Ideopal\Ideopal -Recurse -Force
4. Check the new files are there:
       cd D:\Sai_Project\Ideopal\Ideopal
       dir labguide.py, hardware_guide.py, UPDATE_STEPS.md

## C. Self test on your computer
    cd D:\Sai_Project\Ideopal\Ideopal
    python -m venv .venv
    .venv\Scripts\activate
    python -m pip install -r requirements.txt pytest
    python -m pytest -q
You should see "241 passed" (a few seconds more or less is normal). Then run the app:
    streamlit run app.py
Check in the browser: the sidebar shows My projects, Set up: software and hardware, Give feedback. Press Ctrl+C to stop.

## D. Permanent database (do this ONCE, before you push)
Follow ONLINE_DATABASE.md, Part 1 to Part 3:
1. Make the free Neon database and copy the connection string (with pooling ON).
2. Copy your old data into it:
       python migrate_to_online.py "PASTE-THE-CONNECTION-STRING-HERE"
3. In Streamlit (share.streamlit.io, your app, Settings, Secrets) add:
       DATABASE_URL = "PASTE-THE-CONNECTION-STRING-HERE"
   Optional, to allow 4 projects per student instead of 3:
       PMAI_MAX_PROJECTS = "4"

## E. Upload to GitHub
    cd D:\Sai_Project\Ideopal\Ideopal
    git status
    git add .
    git commit -m "Setup guide, feedback, my projects, login fix"
    git push
Check git status first: pmai.db, .venv and any file with keys must NOT be listed (they are in .gitignore). If one is, stop and ask.
Streamlit redeploys by itself in about 2 minutes. Reboot it once from Manage app if it still shows the old page.

## F. Keep the app awake
GitHub, your repository, Settings, Secrets and variables, Actions, Variables, New repository variable:
    Name: APP_URL     Value: your app address
Then Actions tab, keep-ideopal-awake, Run workflow once. See STAY_LOGGED_IN.md.

## G. Check online
Log in, open My projects, open Set up, send one feedback. Update the app again later and confirm your account and project are still there.
