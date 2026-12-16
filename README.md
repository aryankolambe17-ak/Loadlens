# LOADLENS

LOADLENS is a Flask mathematical decision-support application using SymPy, SciPy, Plotly, SQLAlchemy, and SQLite/PostgreSQL.

## Run locally

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000>.

Run tests with:

```powershell
python -m pytest -q
```

## Publish a public demo on Render

1. Create an empty **private** GitHub repository. The website can still be public while its source stays private.
2. From this project folder, initialize and push the source (replace the URL with the repository GitHub gives you):

   ```powershell
   git init
   git add .
   git commit -m "Prepare LOADLENS public demo"
   git branch -M main
   git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
   git push -u origin main
   ```

   Do not commit `.env`, databases, uploads, or credentials; [.gitignore](./.gitignore) excludes them.
3. In Render, create a **Web Service** connected to that repository.
4. Use these commands:
   - Build: `pip install -r requirements.txt`
   - Start: `gunicorn --workers 1 --threads 4 --timeout 120 app:app`
5. Configure these environment variables:
   - `APP_ENV=production`
   - `PUBLIC_DEMO_MODE=true`
   - `SECRET_KEY`: generate a long, random value in the hosting dashboard; do not commit it.
6. Deploy; Render will provide the public URL. Keep the single Gunicorn worker when using SQLite.

The public demo does not save visitor projects, calculation history, or datasets, so a persistent disk is not required for this mode. If you later enable saved data, configure a persistent volume with `LOADLENS_DATA_DIR=/var/data` or use a managed PostgreSQL database through `DATABASE_URL`. Persist uploaded-file storage too if you enable uploads.

## Public demo limits

Public production startup requires `PUBLIC_DEMO_MODE=true` and a secret key. Public demo mode leaves mathematical and industry calculations available, but disables project writes, dataset uploads, and calculation-history persistence. This avoids exposing one visitor's saved data to other visitors because the app does not yet have account-level data isolation. Add authenticated user ownership and authorization before enabling saved projects or uploads publicly.

The expression parser builds SymPy expressions from a restricted Python AST; it does not call `eval` or SymPy's `parse_expr`. It permits declared variables, numeric constants, arithmetic operators, and allowlisted mathematical functions, with expression size, nesting, and exponent limits.

## Local data

Without `LOADLENS_DATA_DIR` or `DATABASE_URL`, local SQLite data is stored in Flask's `instance` directory. Local uploads are stored in `uploads/`.
