# Contributing to AI Hiring Platform

Thanks for helping. This is a small project, so for anything larger than a bug fix, please open an issue first
to agree on the approach.

Contributions are licensed under the [Apache License 2.0](LICENSE). Security problems go through
[`SECURITY.md`](SECURITY.md), never a public issue. Never commit secrets, `.env` files or personal data.

## Set up

```bash
cd backend
pip install -r requirements-dev.txt
cp .env.example .env      # fill in locally; never commit it
python -m scripts.check_env   # validates config without printing secrets
uvicorn app.main:app --reload

cd ../frontend
pip install -r requirements.txt
streamlit run app.py
```

See the README for the Streamlit `secrets.toml` setup.

## Before you open a pull request

Run the checks CI runs:

```bash
cd backend
python -m pytest
pip-audit -r requirements.txt
bandit -r app scripts -q -ll
python -m scripts.scan_secrets
```

## Pull requests
- Keep each PR small and focused, with a short description of what changed and why.
- Add or update tests for behaviour you change.
- Do not include unrelated formatting changes.
- Never include real credentials, even in tests; use obviously fake values.
