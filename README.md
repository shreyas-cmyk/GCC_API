# GCC Timeline API

FastAPI backend for company-wise center count and city geography change using the `centers_consolidated` table.

## Local Setup

### 1. Install libraries

```bash
pip install -r requirements.txt
```

### 2. Add database URL

Open `.env` and replace the value:

```env
DATABASE_URL=postgresql://USERNAME:PASSWORD@HOST/neondb?sslmode=require&channel_binding=require
```

### 3. Run locally

```bash
uvicorn main:app --reload
```

### 4. Open Swagger Docs

```text
http://127.0.0.1:8000/docs
```

## API Examples

```text
http://127.0.0.1:8000/
http://127.0.0.1:8000/health
http://127.0.0.1:8000/companies
http://127.0.0.1:8000/company-summary?company=Alphabet%20Inc.
http://127.0.0.1:8000/company-center-count?company=Alphabet%20Inc.
http://127.0.0.1:8000/company-city-geography?company=Alphabet%20Inc.
http://127.0.0.1:8000/all-company-summaries?limit=100&offset=0
```

## Render Deployment

Build Command:

```bash
pip install -r requirements.txt
```

Start Command:

```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```

Environment Variable:

```text
DATABASE_URL
```
