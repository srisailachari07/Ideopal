# Put Ideopal on GitHub (Windows, PowerShell)

Do this once. Use the folder that contains `app.py` (the `Ideopal` folder).

## 1. One-time setup
1. Install Git: https://git-scm.com/downloads (default options).
2. Create a free account at https://github.com/signup.
3. In PowerShell, tell Git who you are (use the same email as GitHub):
   ```
   git config --global user.name "Your Name"
   git config --global user.email "you@example.com"
   ```

## 2. Make the empty repository on GitHub
1. Go to https://github.com/new
2. Repository name: `ideopal`. Choose Public (or Private).
3. Do NOT tick "Add a README", ".gitignore" or "license". The project already has them.
4. Click **Create repository**. Copy the address shown, like `https://github.com/YOUR-NAME/ideopal.git`.

## 3. Upload the project
```
cd "C:\Users\srisa\Documents\Ideopal"
git init
git add .
git status
```
Read the `git status` list. It must NOT show `gemini_key.txt`, `admin_key.txt`, `.env` or any `.db` file. If one is listed, stop and ask for help.
```
git commit -m "Ideopal: first upload"
git branch -M main
git remote add origin https://github.com/YOUR-NAME/ideopal.git
git push -u origin main
```
A browser window asks you to sign in to GitHub the first time. After that, refresh the repository page: all files are there.

## 3b. Later changes
```
git add .
git commit -m "What you changed"
git push
```

## 4. Let others run it
- On your computer: `git clone`, `pip install -r requirements.txt`, `python -m streamlit run app.py` (see README.md).
- In the browser with no install: the green **Code** button, then **Codespaces**, then **Create codespace on main**.
  Add your Gemini key in repository **Settings, Secrets and variables, Codespaces** as `GEMINI_API_KEY`.

## 5. Safety
- Never upload `gemini_key.txt`, `.env` or `pmai.db`. They are in `.gitignore`.
- If a key is ever uploaded by mistake, delete the key at https://aistudio.google.com/apikey and make a new one. Deleting the file
  from GitHub is not enough, because the old version stays in the history.
- Tip: the OneDrive folder can slow Git down. If you see odd errors, copy the folder to `C:\projects\Ideopal` and work there.
