# SME Intelligence Platform

AI-powered platform for Indian MSMEs — Invoice Parsing, Supplier Verification & Milestone Payments.

**Built by:** Lakshy Mittal | BCA (AI/ML), Manav Rachna | April 2026

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.11, Flask 3.x |
| AI | OpenAI GPT-4o, LangChain, LangGraph |
| Database | MongoDB Atlas |
| Frontend | React 18, Tailwind CSS |
| Payments | Razorpay API |
| Deploy | Render (backend) + Vercel (frontend) |

---

## Quick Start

### 1. Clone the repo
```bash
git clone https://github.com/YOUR_USERNAME/sme-intelligence-platform
cd sme-intelligence-platform
```

### 2. Backend setup
```bash
cd backend
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Copy env file and fill in your keys
cp .env.example .env
# Edit .env with your OpenAI API key and MongoDB URI
```

### 3. Run the backend
```bash
python run.py
# API runs on http://localhost:5000
# Test: curl http://localhost:5000/api/v1/health
```

### 4. Frontend setup
```bash
cd ../frontend
npm install
npm run dev
# Opens on http://localhost:5173
```

---

## Environment Variables (backend/.env)

```
OPENAI_API_KEY=sk-your-key-here
MONGODB_URI=mongodb+srv://...
JWT_SECRET_KEY=any-random-string
SECRET_KEY=another-random-string
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/v1/health | Health check |
| POST | /api/v1/auth/register | Register |
| POST | /api/v1/auth/login | Login |
| POST | /api/v1/invoice/parse | Parse invoice |
| GET | /api/v1/invoice/list | List invoices |
| GET | /api/v1/supplier/verify?gstin=... | Verify supplier |
| POST | /api/v1/milestone/create | Create milestone plan |

---

## Running Tests
```bash
cd backend
pytest tests/ -v --cov=app
```

---

## Project Structure

```
sme-intelligence-platform/
├── backend/
│   ├── app/
│   │   ├── chains/          # LangChain AI chains
│   │   ├── routes/          # Flask route handlers
│   │   ├── services/        # Business logic + PDF generation
│   │   └── utils/           # Validators, response helpers
│   ├── tests/               # Unit + integration tests
│   ├── .github/workflows/   # CI/CD pipeline
│   ├── Dockerfile
│   └── requirements.txt
└── frontend/
    └── src/
        ├── pages/           # Dashboard, Invoice, Supplier, Milestone
        ├── components/      # Layout, shared components
        ├── hooks/           # useAuth
        └── utils/           # API client
```
