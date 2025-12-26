# 📚 Multi-Modal AI Study Assistant

> An intelligent, AI-powered study assistant built with FastAPI and Groq LLM that processes **Text, PDFs, Images, and SQL Analytics** to generate explanations, quizzes, flashcards, and business insights.

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-green.svg)
![Groq](https://img.shields.io/badge/LLM-Groq_Llama_3.1_70B-orange.svg)
![SQLite](https://img.shields.io/badge/Database-SQLite-lightblue.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

---

## 🎯 What is This Project?

The **Multi-Modal AI Study Assistant** is a full-stack web application that helps users learn and analyze content through multiple input types. Whether you're a student studying from textbooks, a professional analyzing data, or someone exploring PDFs and images — this tool uses AI to provide intelligent explanations, generate quizzes, and deliver actionable insights.

### 🌟 Key Capabilities

| Module | What It Does |
|--------|--------------|
| 📝 **Text Analysis** | Paste any topic/content → Get AI explanations, summaries, quizzes, and flashcards |
| 📄 **PDF Processing** | Upload PDF documents (up to 50MB) → Extract text and get AI-powered analysis |
| 🖼️ **Image Understanding** | Upload images → OCR text extraction + AI interpretation |
| 📊 **SQL Analytics** | Upload CSV/Excel → Ask questions in plain English → Get SQL queries + business insights |

---

## 🏗️ Project Architecture

```
multi_modal_study_assistant/
│
├── backend/                     # FastAPI Backend Server
│   ├── main.py                  # Application entry point & CORS setup
│   ├── config.py                # Environment variables & configuration
│   │
│   ├── routes/                  # API Endpoint Handlers
│   │   ├── text.py              # Text analysis endpoints
│   │   ├── pdf.py               # PDF upload & processing
│   │   ├── image.py             # Image OCR & analysis
│   │   └── sql_analytics.py     # SQL Analytics module (NL-to-SQL)
│   │
│   ├── services/                # Business Logic Layer
│   │   ├── llm_service.py       # Groq LLM integration
│   │   ├── sql_service.py       # SQL generation, validation & execution
│   │   ├── dataset_service.py   # CSV/Excel processing & schema detection
│   │   └── analytics_service.py # Pandas analytics & business insights
│   │
│   ├── agents/                  # AI Agent Layer
│   │   └── tutor_agent.py       # AI tutor for explanations & quizzes
│   │
│   ├── database/                # Database Setup
│   │   └── setup_db.py          # SQLite database initialization
│   │
│   └── utils/                   # Helper Utilities
│       └── __init__.py
│
├── frontend/                    # Web User Interface
│   ├── index.html               # Main HTML page with all modules
│   └── styles.css               # CSS styling
│
├── sample_data/                 # Sample datasets for testing
│   └── sales_data.csv           # Example CSV file
│
├── database/                    # SQLite database storage
├── requirements.txt             # Python dependencies
├── .env                         # Environment variables (API keys)
└── README.md                    # This documentation
```

---

## ✨ Features in Detail

### 1️⃣ Text Analysis Module

**Purpose:** Analyze any text content and get AI-powered learning materials.

**Features:**
- ✅ **Explanations** — Detailed explanations at beginner/intermediate/advanced levels
- ✅ **Quizzes** — Auto-generated multiple choice and short answer questions
- ✅ **Flashcards** — Study cards with questions on front, answers on back
- ✅ **Summaries** — Condensed key points from lengthy content

**How to Use:**
1. Go to the "Text Analysis" tab
2. Paste your study content
3. Select difficulty level
4. Choose output type (Explain/Quiz/Flashcards)
5. Get AI-generated results

---

### 2️⃣ PDF Processing Module

**Purpose:** Upload PDF documents and extract insights.

**Features:**
- ✅ Upload PDFs up to **50MB**
- ✅ Automatic text extraction
- ✅ AI analysis of document content
- ✅ Generate quizzes from PDF content
- ✅ Create flashcards from chapters

**Supported Formats:** `.pdf`

---

### 3️⃣ Image Understanding Module

**Purpose:** Extract and analyze text from images.

**Features:**
- ✅ **OCR (Optical Character Recognition)** — Extract text from images using Tesseract
- ✅ **AI Interpretation** — Understand diagrams, charts, handwritten notes
- ✅ Support for screenshots, photos of textbooks, handwritten content

**Supported Formats:** `.jpg`, `.jpeg`, `.png`, `.gif`, `.bmp`

**Requirement:** Tesseract OCR must be installed on your system.

---

### 4️⃣ SQL Analytics Module (AI Data & SQL Study Companion)

**Purpose:** Upload datasets and query them using plain English — no SQL knowledge required!

**Features:**
- ✅ **Dataset Upload** — CSV and Excel file support
- ✅ **Auto Schema Detection** — Automatically identifies column types (numeric, date, text, ID)
- ✅ **Natural Language to SQL** — Ask questions in English, get SQL queries
- ✅ **SQL Validation** — Strict security (SELECT-only, blocks dangerous operations)
- ✅ **Business Insights** — AI-generated explanations tailored for non-technical users
- ✅ **Trend Analysis** — Automatic detection of growth, decline, patterns
- ✅ **Data Visualization** — Auto-generated charts (bar, line, pie)

**Supported Formats:** `.csv`, `.xlsx`, `.xls`

**Example Questions:**
- "Show me total sales by month"
- "What is the average revenue?"
- "Find the top 5 products by quantity sold"
- "Compare sales between Q1 and Q2"

**Security Features:**
| Protection | Description |
|------------|-------------|
| SELECT-only | Only read queries allowed |
| Blocked Keywords | DROP, DELETE, UPDATE, INSERT, ALTER, CREATE blocked |
| SQL Injection Prevention | Parameterized queries & validation |
| Syntax Validation | Queries validated before execution |

---

## 🚀 Quick Start Guide

### Prerequisites

- **Python 3.10+** installed
- **Groq API Key** (free at [console.groq.com](https://console.groq.com))
- **Tesseract OCR** (for image processing) — [Download here](https://github.com/tesseract-ocr/tesseract)

### Step 1: Clone the Repository

```bash
git clone https://github.com/yourusername/multi_modal_study_assistant.git
cd multi_modal_study_assistant
```

### Step 2: Create Virtual Environment

```bash
# Create venv
python -m venv venv

# Activate (Windows)
.\venv\Scripts\activate

# Activate (macOS/Linux)
source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key_here
```

### Step 5: Start the Backend Server

```bash
cd backend
uvicorn main:app --host 127.0.0.1 --port 8003
```

### Step 6: Access the Application

- **Web Interface:** http://127.0.0.1:8003
- **API Documentation:** http://127.0.0.1:8003/docs
- **Health Check:** http://127.0.0.1:8003/api/health

---

## 📡 API Reference

### Health & Status

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/` | Serves the frontend HTML |
| `GET` | `/api/health` | API health status with LLM availability |

### Text Analysis APIs

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/text/analyze` | Analyze text content |
| `POST` | `/api/text/quiz` | Generate quiz from text |
| `POST` | `/api/text/flashcards` | Generate flashcards |

### PDF Processing APIs

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/pdf/upload` | Upload PDF file (max 50MB) |
| `POST` | `/api/pdf/analyze` | Analyze uploaded PDF |

### Image Processing APIs

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/image/upload` | Upload and OCR image |
| `POST` | `/api/image/analyze` | Analyze image content |

### SQL Analytics APIs

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/sql/upload-dataset` | Upload CSV/Excel file |
| `GET` | `/api/sql/dataset-status` | Check if dataset is uploaded |
| `GET` | `/api/sql/schema` | Get detected schema metadata |
| `POST` | `/api/sql/query` | Ask question in plain English |
| `POST` | `/api/sql/generate-sql` | Generate SQL from natural language |
| `POST` | `/api/sql/validate-sql` | Validate SQL query (security check) |
| `POST` | `/api/sql/execute-sql` | Execute validated SQL query |
| `DELETE` | `/api/sql/clear-dataset` | Clear uploaded dataset |

---

## 🔧 Technology Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| **Backend Framework** | FastAPI | High-performance async API |
| **AI/LLM** | Groq (Llama 3.1 70B Versatile) | Natural language understanding |
| **Database** | SQLite (In-Memory) | Fast query execution |
| **Data Processing** | Pandas, NumPy | Data analysis & manipulation |
| **OCR** | Tesseract | Image text extraction |
| **PDF Processing** | PyPDF2 / pdfplumber | PDF text extraction |
| **Visualization** | Matplotlib, Seaborn | Chart generation |
| **Frontend** | HTML5, CSS3, JavaScript | User interface |
| **Validation** | Pydantic | Request/response validation |

---

## 📊 Data Requirements for SQL Analytics

### Supported File Formats

| Format | Extensions | Notes |
|--------|------------|-------|
| CSV | `.csv` | Auto-detects encoding (UTF-8, Latin-1) |
| Excel | `.xlsx`, `.xls` | Requires openpyxl package |

### Data Preparation Checklist

**Automatically Handled:**
- ✅ Column names with spaces → converted to underscores
- ✅ Date format detection
- ✅ Encoding detection for CSV
- ✅ Null value handling

**Pre-Upload Recommendations:**
- ✅ First row should be column headers
- ✅ One data type per column
- ✅ No merged cells in Excel
- ✅ Remove empty rows/columns
- ✅ Consistent text formatting (e.g., "Yes" not "yes"/"YES")

---

## 🔒 Security Features

| Feature | Implementation |
|---------|----------------|
| **SQL Injection Prevention** | Query validation + parameterized execution |
| **SELECT-Only Queries** | Non-SELECT statements blocked |
| **Dangerous Pattern Detection** | DROP, DELETE, UPDATE, INSERT, ALTER, CREATE blocked |
| **In-Memory Database** | No persistent file access risks |
| **Input Sanitization** | All inputs validated via Pydantic |
| **CORS Configuration** | Configurable allowed origins |

---

## 🗺️ Project Roadmap

- [x] ✅ Project structure & backend skeleton
- [x] ✅ Groq LLM integration
- [x] ✅ Text analysis with explanations
- [x] ✅ Quiz & flashcard generation
- [x] ✅ PDF upload & processing (up to 50MB)
- [x] ✅ Image OCR with Tesseract
- [x] ✅ SQL Analytics module
- [x] ✅ Natural Language to SQL conversion
- [x] ✅ In-memory SQLite database
- [x] ✅ Auto schema detection from Pandas
- [x] ✅ SQL validation & security
- [x] ✅ AI business insights generation
- [ ] 🔜 User authentication
- [ ] 🔜 Query history & saved datasets
- [ ] 🔜 Export results to PDF/Excel
- [ ] 🔜 Docker containerization
- [ ] 🔜 Cloud deployment

---

## 🐛 Troubleshooting

### Common Issues

| Issue | Solution |
|-------|----------|
| `GROQ_API_KEY not found` | Create `.env` file with your API key |
| `Tesseract not found` | Install Tesseract OCR and add to PATH |
| `Port 8003 in use` | Change port: `uvicorn main:app --port 8004` |
| `Module not found` | Run `pip install -r requirements.txt` |
| `CSV encoding error` | Save CSV as UTF-8 encoding |
| `numpy.bool8 error` | Update to latest code (numpy compatibility fixed) |

### Getting a Groq API Key

1. Go to [console.groq.com](https://console.groq.com)
2. Sign up for free
3. Navigate to API Keys
4. Create new key
5. Add to `.env` file

---

## 📄 License

MIT License — Feel free to use, modify, and distribute for learning or commercial purposes.

---

## 👨‍💻 Author

Built as a portfolio project demonstrating:
- Full-stack AI application development
- FastAPI backend architecture
- LLM integration (Groq)
- Natural Language to SQL conversion
- Data analytics with Pandas
- Clean code & modular design

---

## 🤝 Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

---

<p align="center">
  <b>⭐ Star this repo if you find it helpful!</b>
  <br><br>
  <img src="https://img.shields.io/badge/Made%20with-Python-blue?style=for-the-badge&logo=python" alt="Made with Python">
  <img src="https://img.shields.io/badge/Powered%20by-Groq%20AI-orange?style=for-the-badge" alt="Powered by Groq">
</p>
