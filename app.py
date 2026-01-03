import os
import json
import base64
import re
import io
from flask import Flask, request, jsonify
from flask_cors import CORS
from anthropic import Anthropic
from PyPDF2 import PdfReader
import pdfplumber
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app)

# Initialize Anthropic client
client = Anthropic(api_key=os.getenv('CLAUDE_API_KEY'))

# PDF Extraction method configuration
# Options: 'pdfplumber', 'pypdf2', 'auto'
# 'auto' will try pdfplumber first, then fall back to PyPDF2
PDF_EXTRACTION_METHOD = os.getenv('PDF_EXTRACTION_METHOD', 'auto').lower()

# Prompt template for Claude to extract bank statement data
EXTRACTION_PROMPT_TEMPLATE = """Analyze this bank statement and extract the account balance and all transactions.

Please provide the extracted data in the following JSON format:
{{
    "account_balance": "the current account balance as a number",
    "transactions": [
        {{
            "date": "transaction date in YYYY-MM-DD format",
            "description": "transaction description",
            "amount": "transaction amount as a number (positive or negative)",
            "type": "debit or credit"
        }}
    ]
}}

Important:
- Extract all transactions you can find
- Convert amounts to numbers (remove currency symbols)
- Use negative numbers for debits/withdrawals and positive for credits/deposits
- If a date format cannot be converted to YYYY-MM-DD, use the original format
- Only return valid JSON, no additional text"""

def extract_json_from_text(text):
    """Extract JSON from text that may contain markdown code blocks or other formatting"""
    # First, try to parse as-is
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to find JSON in markdown code blocks
    code_block_pattern = r'```(?:json)?\s*(\{.*?\})\s*```'
    matches = re.findall(code_block_pattern, text, re.DOTALL)
    if matches:
        try:
            return json.loads(matches[0])
        except json.JSONDecodeError:
            pass

    # Try to find any JSON object in the text
    json_pattern = r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
    matches = re.findall(json_pattern, text, re.DOTALL)
    for match in matches:
        try:
            return json.loads(match)
        except json.JSONDecodeError:
            continue

    # If nothing works, raise an error
    raise json.JSONDecodeError(f"Could not find valid JSON in response: {text[:200]}", text, 0)

def extract_text_with_pdfplumber(pdf_file):
    """Extract text from PDF file using pdfplumber with table detection"""
    try:
        # Reset file pointer to beginning
        pdf_file.seek(0)

        text = ""
        with pdfplumber.open(pdf_file) as pdf:
            for page_num, page in enumerate(pdf.pages):
                # Extract regular text
                page_text = page.extract_text()
                if page_text:
                    text += f"--- Page {page_num + 1} ---\n"
                    text += page_text + "\n\n"

                # Try to extract tables which are common in bank statements
                tables = page.extract_tables()
                if tables:
                    for table_num, table in enumerate(tables):
                        text += f"--- Table {table_num + 1} on Page {page_num + 1} ---\n"
                        for row in table:
                            if row:
                                # Filter out None values and join
                                row_text = " | ".join([str(cell) if cell else "" for cell in row])
                                text += row_text + "\n"
                        text += "\n"

        return text if text.strip() else None

    except Exception as e:
        print(f"pdfplumber extraction failed: {str(e)}")
        return None

def extract_text_with_pypdf2(pdf_file):
    """Extract text from PDF file using PyPDF2 with robust error handling"""
    try:
        # Reset file pointer to beginning
        pdf_file.seek(0)

        pdf_reader = PdfReader(pdf_file, strict=False)
        text = ""
        for page_num, page in enumerate(pdf_reader.pages):
            page_text = page.extract_text()
            if page_text:
                text += f"--- Page {page_num + 1} ---\n"
                text += page_text + "\n\n"

        return text if text.strip() else None

    except Exception as e:
        print(f"PyPDF2 extraction failed: {str(e)}")
        return None

def extract_text_from_pdf(pdf_file):
    """
    Extract text from PDF using configured method or auto-detection.
    Returns extracted text or None if extraction fails.
    """
    extraction_method = PDF_EXTRACTION_METHOD

    if extraction_method == 'pdfplumber':
        print("Using pdfplumber for text extraction...")
        return extract_text_with_pdfplumber(pdf_file)

    elif extraction_method == 'pypdf2':
        print("Using PyPDF2 for text extraction...")
        return extract_text_with_pypdf2(pdf_file)

    elif extraction_method == 'auto':
        # Try pdfplumber first (better for structured documents like bank statements)
        print("Using auto mode: trying pdfplumber first...")
        text = extract_text_with_pdfplumber(pdf_file)

        if text:
            print("pdfplumber extraction successful")
            return text

        # Fall back to PyPDF2
        print("pdfplumber failed, falling back to PyPDF2...")
        text = extract_text_with_pypdf2(pdf_file)

        if text:
            print("PyPDF2 extraction successful")
            return text

        print("Both extraction methods failed")
        return None

    else:
        raise Exception(f"Invalid PDF_EXTRACTION_METHOD: {extraction_method}. Use 'pdfplumber', 'pypdf2', or 'auto'")

def extract_data_with_claude_vision(pdf_bytes):
    """Use Claude's vision capability to analyze PDF directly"""
    try:
        # Encode PDF to base64
        pdf_base64 = base64.standard_b64encode(pdf_bytes).decode('utf-8')

        message = client.messages.create(
            model="claude-3-7-sonnet-20250219",
            max_tokens=4096,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "document",
                            "source": {
                                "type": "base64",
                                "media_type": "application/pdf",
                                "data": pdf_base64
                            }
                        },
                        {
                            "type": "text",
                            "text": EXTRACTION_PROMPT_TEMPLATE
                        }
                    ]
                }
            ]
        )

        # Extract the response text
        response_text = message.content[0].text
        print(f"Claude Vision response (first 500 chars): {response_text[:500]}")

        # Parse JSON from response using helper
        extracted_data = extract_json_from_text(response_text)

        return extracted_data
    except json.JSONDecodeError as e:
        print(f"Full Claude response: {response_text if 'response_text' in locals() else 'No response'}")
        raise Exception(f"Error parsing Claude response as JSON: {str(e)}")
    except Exception as e:
        raise Exception(f"Error calling Claude API with vision: {str(e)}")

def extract_data_with_claude(text):
    """Send text to Claude API and extract structured data"""
    try:
        prompt = f"""Bank Statement Text:
{text}

{EXTRACTION_PROMPT_TEMPLATE}"""

        message = client.messages.create(
            model="claude-3-5-haiku-20241022",
            max_tokens=2048,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )

        # Extract the response text
        response_text = message.content[0].text
        print(f"Claude text response (first 500 chars): {response_text[:500]}")

        # Parse JSON from response using helper
        extracted_data = extract_json_from_text(response_text)

        return extracted_data
    except json.JSONDecodeError as e:
        print(f"Full Claude response: {response_text if 'response_text' in locals() else 'No response'}")
        raise Exception(f"Error parsing Claude response as JSON: {str(e)}")
    except Exception as e:
        raise Exception(f"Error calling Claude API: {str(e)}")

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "service": "bank-statement-extractor"
    }), 200

@app.route('/extract', methods=['POST'])
def extract():
    """Extract data from bank statement PDF"""
    try:
        # Check if file is present in request
        if 'file' not in request.files:
            return jsonify({
                "error": "No file provided",
                "message": "Please upload a PDF file using the 'file' field"
            }), 400

        file = request.files['file']

        # Check if file is selected
        if file.filename == '':
            return jsonify({
                "error": "No file selected",
                "message": "Please select a PDF file to upload"
            }), 400

        # Check if file is PDF
        if not file.filename.lower().endswith('.pdf'):
            return jsonify({
                "error": "Invalid file type",
                "message": "Only PDF files are supported"
            }), 400

        # Read PDF file into memory
        pdf_bytes = file.read()
        pdf_file = io.BytesIO(pdf_bytes)

        # Try to extract text from PDF
        pdf_text = extract_text_from_pdf(pdf_file)

        # If text extraction failed, use Claude vision as fallback
        if not pdf_text:
            print("Text extraction failed, using Claude vision...")
            extracted_data = extract_data_with_claude_vision(pdf_bytes)
        else:
            # Extract data using Claude with extracted text
            extracted_data = extract_data_with_claude(pdf_text)

        return jsonify({
            "success": True,
            "data": extracted_data
        }), 200

    except Exception as e:
        return jsonify({
            "error": "Processing error",
            "message": str(e)
        }), 500

if __name__ == '__main__':
    # Verify API key is set
    if not os.getenv('CLAUDE_API_KEY'):
        print("ERROR: CLAUDE_API_KEY not found in environment variables")
        exit(1)

    app.run(host='0.0.0.0', port=8001, debug=False)
