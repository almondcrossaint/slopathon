# Running the Annual Report Analyzer Locally

## Prerequisites

- Python 3.11+
- AWS credentials configured (`aws configure` or env vars)
- Bedrock model access enabled for `anthropic.claude-3-haiku-20240307-v1:0` in your AWS account (us-east-1 by default)
- Node.js 18+ (for the frontend)

---

## Backend

```bash
# From the slopathon/ directory
pip install -r requirements.txt

# Run the FastAPI server
uvicorn backend.main:app --reload --port 8000
```

The API will be available at http://localhost:8000  
Interactive docs: http://localhost:8000/docs

### Environment Variables (optional)

| Variable        | Default      | Description                        |
|-----------------|--------------|------------------------------------|
| BEDROCK_REGION  | us-east-1    | AWS region for Bedrock             |

---

## Frontend

```bash
# From the slopathon/frontend/ directory
npm install
npm start
```

The app will open at http://localhost:3000

To point the frontend at a different backend URL:

```bash
REACT_APP_API_URL=http://localhost:8000 npm start
```

---

## API Endpoints

### POST /upload-report
Accepts a multipart PDF upload. Returns a `file_id`.

```bash
curl -X POST http://localhost:8000/upload-report \
  -F "file=@/path/to/report.pdf"
```

### POST /analyze-report
Triggers AI analysis. Returns structured JSON matching the dashboard schema.

```bash
curl -X POST http://localhost:8000/analyze-report \
  -H "Content-Type: application/json" \
  -d '{"file_id": "<id from upload>"}'
```
