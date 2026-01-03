# Bank Statement Extractor

A web application that extracts transaction data from bank statement PDFs using Claude AI.

## Features

- Upload PDF bank statements via drag-and-drop or file picker
- Extract account balance and all transactions
- Beautiful, responsive React UI
- RESTful API backend with Flask
- Powered by Claude AI for intelligent data extraction

## Prerequisites

- Docker and Docker Compose
- Claude API key (from Anthropic)

## Setup

1. Clone this repository

2. Create a `.env` file in the root directory with your Claude API key:
```bash
CLAUDE_API_KEY=your_api_key_here

# Optional: Configure PDF extraction method
# Options: 'pdfplumber', 'pypdf2', 'auto' (default)
PDF_EXTRACTION_METHOD=auto
```

3. Build and start the services:
```bash
docker compose up -d
```

## Accessing the Application

### Web Interface
Open your browser and navigate to:
- **Local:** http://localhost:3001
- **From another device on the network:** http://YOUR_LOCAL_IP:3001 (e.g., http://192.168.1.100:3001)

### API Endpoints

**Backend API:** http://localhost:8001

#### Health Check
```bash
GET http://localhost:8001/health
```

#### Extract Bank Statement Data
```bash
POST http://localhost:8001/extract
Content-Type: multipart/form-data

# Example using curl:
curl -X POST http://localhost:8001/extract \
  -F "file=@/path/to/bank-statement.pdf"
```

**Response Format:**
```json
{
  "success": true,
  "data": {
    "account_balance": 5432.10,
    "transactions": [
      {
        "date": "2024-01-15",
        "description": "Grocery Store",
        "amount": -45.32,
        "type": "debit"
      }
    ]
  }
}
```

## Architecture

- **Frontend:** React 18 with modern hooks and drag-and-drop UI
- **Backend:** Flask REST API with CORS support
- **AI Engine:** Claude 3.5 Haiku for text-based extraction, Claude 3.7 Sonnet for PDF vision fallback
- **PDF Processing:**
  - **pdfplumber** - Advanced extraction with table detection (primary method)
  - **PyPDF2** - Fast text extraction (fallback)
  - **Claude Vision** - Direct PDF analysis when text extraction fails
- **Containerization:** Docker and Docker Compose

### PDF Extraction Strategy

The application uses a multi-layered approach for maximum reliability:

1. **pdfplumber** (default) - Extracts text and tables from PDFs, ideal for structured bank statements
2. **PyPDF2** (fallback) - If pdfplumber fails, tries simpler text extraction
3. **Claude Vision API** (final fallback) - If both fail, analyzes the PDF directly using Claude's vision capabilities

You can configure the extraction method via the `PDF_EXTRACTION_METHOD` environment variable:
- `pdfplumber` - Use only pdfplumber
- `pypdf2` - Use only PyPDF2
- `auto` - Try pdfplumber → PyPDF2 → Claude Vision (recommended)

## Project Structure

```
.
├── app.py                   # Flask backend API
├── requirements.txt         # Python dependencies
├── Dockerfile              # Backend Docker configuration
├── docker-compose.yml      # Multi-container orchestration
├── frontend/
│   ├── src/
│   │   ├── App.js          # Main React component
│   │   ├── App.css         # Styling
│   │   ├── index.js        # React entry point
│   │   └── index.css       # Global styles
│   ├── public/
│   │   └── index.html      # HTML template
│   ├── package.json        # Node dependencies
│   ├── Dockerfile          # Frontend Docker configuration
│   └── .env                # Frontend environment variables
└── README.md
```

## Development

### View Logs
```bash
docker compose logs -f
```

### Rebuild After Changes
```bash
docker compose down
docker compose build
docker compose up -d
```

### Stop Services
```bash
docker compose down
```

## Firewall Configuration

To access from other devices on your network, you may need to allow ports 3001 and 8001:

```bash
# Using UFW (Ubuntu/Debian)
sudo ufw allow 3001/tcp
sudo ufw allow 8001/tcp

# Using firewalld (CentOS/RHEL)
sudo firewall-cmd --permanent --add-port=3001/tcp
sudo firewall-cmd --permanent --add-port=8001/tcp
sudo firewall-cmd --reload
```

## Security Notes

- This is a development setup using Flask's built-in server
- For production, use a proper WSGI server like Gunicorn
- Add authentication and rate limiting for production use
- Never commit your `.env` file with API keys to version control

## License

MIT
