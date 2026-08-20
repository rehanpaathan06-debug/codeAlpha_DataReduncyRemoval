# CodeAlpha_DataRedundancyRemovalSystem

**CodeAlpha Cloud Computing Internship — Task 1**

A web-based system that identifies and classifies incoming data as
**unique**, **redundant** (exact duplicate), or a **false positive /
near-duplicate**, and prevents duplicate data from ever being written to
the database.

## ✅ Task Requirements Covered
- [x] Identifies and classifies data as redundant or false positive
- [x] Validation mechanism checks new data against existing data
- [x] Prevents duplicate data from being added to the database
- [x] Appends only unique and verified entries
- [x] Keeps the database accurate and efficient (hash index + fuzzy match)

## How it works
1. **Exact-duplicate detection** — each record is normalized (trimmed,
   lower-cased) and hashed with SHA-256. A hash collision means an
   identical record already exists → rejected as **REDUNDANT**.
2. **Near-duplicate / false-positive detection** — if there's no exact
   hash match, the new record is compared against every existing record
   using `difflib` sequence similarity. Anything ≥ 90% similar is
   flagged as a **FALSE_POSITIVE** (likely a typo'd duplicate) and
   rejected, with the match and similarity score logged for review.
3. Only records that pass both checks are marked **UNIQUE** and appended
   to the database.
4. Every rejection is written to a `RejectionLog` table so admins can
   audit exactly what was blocked and why.

## Run locally
```bash
pip install -r requirements.txt
python app.py
```
Visit `http://localhost:5000`.

## API
- `GET /api/records` — list all stored unique records (JSON)
- `POST /api/check` — check a record without inserting it
  ```json
  {"name": "John Doe", "email": "john@x.com", "phone": "1234567890"}
  ```

## Deploying to the cloud
This app is stateless aside from the SQLite file, so it deploys cleanly to:
- **Render / Railway / Heroku**: point the start command to
  `gunicorn app:app` (add `gunicorn` to requirements.txt for production).
- **AWS**: run on an EC2 instance behind Nginx, or containerize with the
  provided pattern and deploy to Elastic Beanstalk / ECS.
- For real production use, swap `SQLALCHEMY_DATABASE_URI` to a managed
  cloud database (RDS, Cloud SQL, Azure Database for PostgreSQL).

## Tech stack
Python, Flask, SQLite (via Python's built-in `sqlite3` — zero extra DB
dependencies; swappable for any cloud SQL DB in production)
