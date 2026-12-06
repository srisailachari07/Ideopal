# Keep student data permanently (free online database)

The free Streamlit host wipes its disk whenever the app restarts, so accounts and progress would disappear.
Ideopal can instead keep everything in a free online Postgres database. Nothing changes for students.

- On your own computer, with no setting added, Ideopal keeps using the `pmai.db` file, as before.
- On the hosted app, add one secret called `DATABASE_URL` and the data stays after every restart or update.

## Part 1: Make the free database (Neon)

1. Open https://neon.com and sign up (the Free plan needs no card; sign in with Google or GitHub).
2. Create a project. Name it `ideopal`. Pick the region nearest you (for Bangalore, an Asia Pacific region).
3. On the project page click **Connect**. Switch **Connection pooling** ON.
4. Copy the connection string. It looks like
   `postgresql://user:password@ep-xxxx-pooler.region.aws.neon.tech/neondb?sslmode=require&channel_binding=require`
   Treat it like a password: never put it in GitHub or in a chat.

(Supabase also works: click **Connect**, choose **Session pooler**, and copy that string. Do not use the "Direct
connection" string, because Streamlit Cloud cannot reach it.)

## Part 2: Move the data you already have (do this BEFORE students use the hosted app)

On your computer, in the project folder (PowerShell):

```
python -m pip install -r requirements.txt
python migrate_to_online.py "PASTE-THE-CONNECTION-STRING-HERE"
```

Keep the quotes. It copies accounts, progress, plans, screenshots and documents from your `pmai.db` into the online
database and prints how many rows it copied per table. Your `pmai.db` is not changed. If the online database
already has students it stops without copying anything (so two sets of accounts never get mixed).

## Part 3: Tell the hosted app to use it

1. Open https://share.streamlit.io, find your app, click the three dots, then **Settings**, then **Secrets**.
2. Add one line under your existing keys:
```
DATABASE_URL = "PASTE-THE-CONNECTION-STRING-HERE"
```
3. Save, then **Reboot app**.
4. Sign in and open **Privacy and data**. It should say your data is kept in the permanent online database.
5. Test: create a test account, then reboot the app again. Sign in again. Your test account should still be there.

## Use the online database on your own computer too (optional)

Create a file `.streamlit\secrets.toml` in the project folder with the same `DATABASE_URL = "..."` line
(it is ignored by Git), or set the environment variable `DATABASE_URL` before running the app. Remove it to go back to `pmai.db`.

## Things to know

- Free Neon storage is 1 GB per project. Screenshots are the biggest items, so ask students to upload normal-size pictures.
- Neon puts an idle database to sleep after about 5 minutes. The first request after a quiet period can take a second or two longer.
- Neon keeps a short history you can restore from its console. Also download your own copy now and then:
  each student can use **Privacy and data > Download everything stored about me**.
- To run the tests on Postgres (optional): `TEST_DATABASE_URL=postgresql://... python -m pytest`. This EMPTIES that database, so use a throw-away one.
