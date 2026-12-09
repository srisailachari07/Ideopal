# Why the site logs people out or restarts, and the fix

Streamlit Community Cloud does two things on its own:
1. It puts an app to sleep after about 12 hours with no visitor, and restarts it on the next visit.
2. Every restart wipes the app's disk. Ideopal kept its sign-in records on that disk, so everybody was logged out.

## Fix 1 (most important): permanent database
Do the steps in ONLINE_DATABASE.md (set DATABASE_URL in Streamlit Secrets). Sign-in records then live in the online
database and survive every restart. After this, a student who signs in stays signed in for 30 days of use, even after a restart.

## Fix 2: stop the app from sleeping
This project now contains .github/workflows/keepalive.yml. It opens your app in a browser every 6 hours.
1. On GitHub open your repository, Settings, Secrets and variables, Actions, tab Variables, New repository variable.
2. Name: APP_URL   Value: your app address (https://ideopal-....streamlit.app/)
3. Open the Actions tab, choose keep-ideopal-awake, press Run workflow once and check it shows green.
If the app was asleep it presses the wake-up button for you. (Not tested against your live app: check the first run.)

## Fix 3: if it still restarts
Open the app, Manage app, and read the log. "Out of memory" or "resource limits" means too many people at once on the free tier:
reduce the number of open sections or move to a paid host (DEPLOY.md).

## Why project data disappeared after an update
Uploading a new version to GitHub restarts the app, and a restart erases the free app's disk, which is where the old database lived.
The permanent database (ONLINE_DATABASE.md) is the fix: with DATABASE_URL set, updates never touch the data.
Do the migration (migrate_to_online.py) once to copy the data you already have, BEFORE you push the next update.

## My projects
The sidebar has a "My projects" page: up to 3 projects per student (3 by default; add PMAI_MAX_PROJECTS = "4" in Streamlit Secrets to allow 4), open any of them,
or delete one. Each project keeps its own plan, build sections, proofs, paper and book.

## Problem statement, base papers and project brief PDF
In My projects (and on Home), each project has "Problem statement, base papers and project PDF". It never changes your chosen project:
everything is saved per project. Base papers come from Crossref (IEEE DOI prefix 10.1109) and Semantic Scholar; they are real papers
with working DOI links. If the paper index is unreachable the page says so and links to IEEE Xplore.
