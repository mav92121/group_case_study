import re
from datetime import datetime
from typing import Optional
from io import BytesIO
import pdfplumber


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract all text from a PDF file using layout mode."""
    text = ""
    with pdfplumber.open(BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            # Use layout=True to preserve column structure
            page_text = page.extract_text(layout=True)
            if page_text:
                text += page_text + "\n"
    return text


def extract_tables_from_pdf(file_bytes: bytes) -> list:
    """Extract all tables from a PDF file."""
    all_tables = []
    with pdfplumber.open(BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables()
            if tables:
                all_tables.extend(tables)
    return all_tables


def flatten_tables_to_dict(tables: list) -> dict:
    """Convert table data to key-value pairs for easier extraction."""
    data = {}
    for table in tables:
        for row in table:
            if not row:
                continue
            # Clean up cell values
            cells = [str(cell).strip() if cell else "" for cell in row]
            
            for cell in cells:
                if not cell:
                    continue
                    
                # Handle multi-line cells where key and value are on separate lines
                lines = cell.split('\n')
                
                # Special handling for vertical layout: multiple headers on line 1, values on line 2
                # Example: "Invoice No. e-Way Bill No.\n2775 611914184148"
                if len(lines) >= 2:
                    first_line = lines[0].strip()
                    second_line = lines[1].strip()
                    
                    # Check if first line has multiple headers (no digits, multiple words with No./Date)
                    headers_match = re.findall(r'([A-Za-z]+(?:\s+[A-Za-z]+)*\s*(?:No\.?|Date|Bill))', first_line, re.IGNORECASE)
                    if headers_match and len(headers_match) > 1:
                        # Split values by space
                        values = second_line.split()
                        if len(values) >= len(headers_match):
                            for idx, header in enumerate(headers_match):
                                key = header.strip().lower().replace('.', '')
                                if idx < len(values):
                                    data[key] = values[idx]
                        continue
                
                for i, line in enumerate(lines):
                    line = line.strip()
                    if ':' in line:
                        # Key:Value on same line
                        parts = line.split(':', 1)
                        if len(parts) == 2:
                            key = parts[0].strip().lower()
                            value = parts[1].strip()
                            # If value is empty, check next line
                            if not value and i + 1 < len(lines):
                                value = lines[i + 1].strip()
                            if key and value and len(key) < 50:
                                data[key] = value
                    elif i > 0:
                        # Check if previous line was a label (key without value)
                        prev_line = lines[i - 1].strip().lower()
                        if prev_line and not any(c.isdigit() for c in prev_line):
                            # Previous line looks like a label
                            key = prev_line.replace(':', '').replace('.', '').strip()
                            if key and len(key) < 50 and len(line) > 0:
                                data[key] = line
            
            # Also check adjacent cells for key-value patterns
            for i in range(len(cells) - 1):
                key = cells[i].lower().replace(":", "").replace(".", "").strip()
                # Get first line of next cell as value
                value = cells[i + 1].split('\n')[0].strip() if cells[i + 1] else ""
                if key and value and len(key) < 50 and not any(c.isdigit() for c in key):
                    data[key] = value
    return data


def extract_shipment_data(text: str, tables: list = None) -> dict:
    """Extract shipment fields from PDF text and tables using regex patterns."""
    
    data = {}
    
    # First, try to get data from tables (more accurate for column layouts)
    table_data = {}
    if tables:
        table_data = flatten_tables_to_dict(tables)
    
    # Helper function to search in table data first, then fall back to regex
    def get_from_table(keys: list) -> Optional[str]:
        for key in keys:
            key_lower = key.lower()
            for table_key, value in table_data.items():
                if key_lower in table_key:
                    return value
        return None
    
    # Invoice Number - Check tables first
    invoice_from_table = get_from_table(["invoice no", "invoice number", "inv no"])
    if invoice_from_table and len(invoice_from_table) > 3:
        data["invoice_no"] = invoice_from_table
    else:
        invoice_patterns = [
            r"Invoice\s*No[.:\s]*\n?\s*([A-Z0-9/-]+)",
            r"Invoice\s*Number[:\s]*([A-Z0-9/-]+)",
            r"Inv\.?\s*No[.:\s]*([A-Z0-9/-]+)",
        ]
        for pattern in invoice_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                value = match.group(1).strip()
                # Skip if we captured wrong text like "Dated"
                if value.lower() not in ["dated", "date", "no", ""]:
                    data["invoice_no"] = value
                    break
    
    # Invoice Date
    date_from_table = get_from_table(["dated", "invoice date", "date"])
    if date_from_table:
        data["invoice_date"] = parse_date(date_from_table)
    else:
        date_patterns = [
            r"(?:Dated|Date)[:\s]*(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})",
            r"(?:Invoice\s*)?Date[:\s]*(\d{1,2}[-/]\w{3}[-/]\d{2,4})",
        ]
        for pattern in date_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                data["invoice_date"] = parse_date(match.group(1).strip())
                break
    
    # Consignor GST - Standard GST format
    gst_pattern = r"GSTIN[/\sNo.:UIN]*\s*:?\s*(\d{2}[A-Z]{5}\d{4}[A-Z]\d[A-Z\d]{2})"
    matches = re.findall(gst_pattern, text, re.IGNORECASE)
    if matches:
        # First GST is usually the seller/consignor
        data["consignor_gst"] = matches[0].strip()
    
    # Consignor name - Look for company names
    # First check tables for company names
    consignor_from_table = None
    for table in (tables or []):
        for row in table:
            if not row:
                continue
            for cell in row:
                if cell:
                    cell_str = str(cell)
                    # Look for company name patterns in table cells
                    company_match = re.search(
                        r"([A-Z][A-Z\s&.]+(?:RESOURCES|ENTERPRISES|INDUSTRIES|CORPORATION|COAL|COKES)?\s*(?:PVT|PRIVATE)\.?\s*(?:LTD|LIMITED)\.?(?:\s*\([A-Z]+\))?)",
                        cell_str, re.IGNORECASE
                    )
                    if company_match and not consignor_from_table:
                        consignor_from_table = company_match.group(1).strip()
                        break
    
    if consignor_from_table:
        data["consignor"] = consignor_from_table
    else:
        consignor_patterns = [
            r"^([A-Z][A-Z\s&.]+(?:RESOURCES|ENTERPRISES|INDUSTRIES|CORPORATION)?\s*(?:PVT|PRIVATE)\.?\s*(?:LTD|LIMITED)\.?(?:\s*\([A-Z]+\))?)",
            r"(?:From|Consignor|Seller|M/s\.?)[:\s]*([A-Z][A-Za-z\s&.,]+(?:Pvt\.?\s*Ltd\.?|Private\s*Limited|LTD)?)",
        ]
        for pattern in consignor_patterns:
            match = re.search(pattern, text, re.MULTILINE | re.IGNORECASE)
            if match:
                value = match.group(1).strip()
                # Clean up multi-line captures
                value = value.split('\n')[0].strip()
                if len(value) > 5:
                    data["consignor"] = value
                    break
    
    # Description of Goods
    desc_from_table = get_from_table(["description", "description of goods"])
    if desc_from_table:
        data["description"] = desc_from_table.split('\n')[0].strip()
    else:
        desc_patterns = [
            r"(?:Imported|Steam|Indonesian)\s*Coal",
            r"Description[:\s]*([A-Za-z\s]+(?:Coal|Coke|Iron|Steel)[A-Za-z\s]*)",
        ]
        for pattern in desc_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                data["description"] = match.group(0).strip() if match.lastindex is None else match.group(1).strip()
                break
    
    # HSN Code
    hsn_pattern = r"HSN[/\sCode:SAC]*\s*:?\s*(\d{4,8})"
    match = re.search(hsn_pattern, text, re.IGNORECASE)
    if match:
        data["hsn_code"] = match.group(1).strip()
    
    # Vessel
    vessel_pattern = r"Vessel[:\s]*([A-Z][A-Za-z0-9\s.]+?)(?:\n|$)"
    match = re.search(vessel_pattern, text, re.IGNORECASE)
    if match:
        value = match.group(1).strip()
        if len(value) > 2:
            data["vessel"] = value
    
    # E-way Bill Number
    eway_patterns = [
        r"E-?[Ww]ay\s*Bill\s*No[.:\s]*(\d{12,15})",
        r"E-?[Ww]ay\s*Bill[:\s]*(\d{12,15})",
    ]
    for pattern in eway_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            data["eway_bill_no"] = match.group(1).strip()
            break
    
    # E-way Bill Date
    eway_date_pattern = r"E-?[Ww]ay\s*Bill\s*Date[-:\s]*(\d{1,2}[-/]\w{3}[-/]\d{2,4}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4})"
    match = re.search(eway_date_pattern, text, re.IGNORECASE)
    if match:
        data["eway_bill_date"] = parse_date(match.group(1).strip())
    
    # Truck/Vehicle Number - Look for Indian vehicle registration format
    truck_from_table = get_from_table(["truck no", "vehicle no", "motor vehicle"])
    if truck_from_table:
        # Extract just the vehicle number from the value
        truck_match = re.search(r"([A-Z]{2}\d{1,2}[A-Z]{1,2}\d{4})", truck_from_table, re.IGNORECASE)
        if truck_match:
            data["truck_no"] = truck_match.group(1).upper()
    else:
        truck_patterns = [
            r"(?:Truck|Vehicle)\s*No[.:\s]*([A-Z]{2}\d{1,2}[A-Z]{1,2}\d{4})",
            r"Motor\s*Vehicle\s*No[./:\s]*([A-Z]{2}\d{1,2}[A-Z]{1,2}\d{4})",
        ]
        for pattern in truck_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                data["truck_no"] = match.group(1).strip().upper()
                break
    
    # If still no truck number, look for any vehicle number pattern in the entire text
    if "truck_no" not in data:
        vehicle_match = re.search(r"\b([A-Z]{2}\d{2}[A-Z]{1,2}\d{4})\b", text)
        if vehicle_match:
            data["truck_no"] = vehicle_match.group(1).upper()
    
    # Despatch From
    despatch_patterns = [
        r"(?:Despatched?\s*From|Dispatch\s*From)[:\s]*([A-Za-z\s]+?)(?:\n|To|$)",
        r"From\s*Place[:\s]*([A-Za-z\s]+?)(?:\n|To|$)",
    ]
    for pattern in despatch_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            value = match.group(1).strip()
            if len(value) > 2 and len(value) < 100:
                data["despatch_from"] = value
                break
    
    # Weight - Look for weight with MT/KG in context
    weight_patterns = [
        r"(?:Total|Net|Gross)?\s*(?:Weight|Qty|Quantity)[:\s]*(\d+\.?\d*)\s*(?:MT|KG|Kg|M\.T\.)?",
        r"(\d+\.?\d*)\s*(?:MT|M\.T\.)\s*(?:\d+\.?\d*)\s*(?:Per|PMT|/MT)",  # Weight followed by rate
    ]
    for pattern in weight_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            weight_val = float(match.group(1))
            # Reasonable weight range (0.1 to 1000 MT)
            if 0.1 <= weight_val <= 1000:
                data["weight"] = weight_val
                break
    
    # If no contextual weight found, look for MT values in tables
    if "weight" not in data:
        weight_match = re.search(r"(\d{2,3}\.\d{2,3})\s*(?:MT|M\.T\.)", text, re.IGNORECASE)
        if weight_match:
            data["weight"] = float(weight_match.group(1))
    
    # Rate
    rate_patterns = [
        r"Rate[:\s]*(?:Rs\.?\s*)?(\d+\.?\d*)",
        r"(\d+\.?\d*)\s*(?:Per|PMT|/MT)",
    ]
    for pattern in rate_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            rate_val = float(match.group(1))
            if rate_val > 100:  # Reasonable rate
                data["rate"] = rate_val
                break
    
    # Amount Before Tax (Taxable Value)
    taxable_patterns = [
        r"Taxable\s*(?:Value|Amount)[:\s]*(?:Rs\.?\s*)?(\d{1,3}(?:,?\d{3})*\.?\d*)",
        r"Basic[:\s]*(?:Rs\.?\s*)?(\d{1,3}(?:,?\d{3})*\.?\d*)",
    ]
    for pattern in taxable_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            amount_str = match.group(1).replace(",", "")
            data["amount_before_tax"] = float(amount_str)
            break
    
    # Amount After Tax (Total)
    total_patterns = [
        r"Total\s*(?:Invoice\s*)?Amount[:\s]*(?:Rs\.?\s*)?(\d{1,3}(?:,?\d{3})*\.?\d*)",
        r"Grand\s*Total[:\s]*(?:Rs\.?\s*)?(\d{1,3}(?:,?\d{3})*\.?\d*)",
        r"Total[:\s]+\d+\.?\d*\s+(\d{4,}\.?\d*)",  # Total row in table
    ]
    for pattern in total_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            amount_str = match.group(1).replace(",", "")
            data["amount_after_tax"] = float(amount_str)
            break
    
    # Amount in Words
    words_patterns = [
        r"(?:Amount\s*(?:Chargeable\s*|Total\s*GST)?(?:\()?In\s*[Ww]ords(?:\))?)[:\s]*\n?([A-Za-z\s]+(?:Rupees|Only)[A-Za-z\s]*Only)",
        r"(?:Rupees?\s+)?([A-Z][a-z]+(?:\s+[A-Za-z]+){3,}\s+(?:Rupees|Only)[A-Za-z\s]*Only)",
    ]
    for pattern in words_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            value = match.group(1).strip()
            # Clean up - remove extra text after "Only"
            if "Only" in value:
                value = value.split("Only")[0] + "Only"
            data["amount_in_words"] = value
            break
    
    return data


def parse_date(date_str: str) -> Optional[str]:
    """Parse various date formats and return ISO format string."""
    if not date_str:
        return None
        
    # Clean up the date string
    date_str = date_str.strip()
    
    date_formats = [
        "%d/%b/%Y",   # 06/Jul/2025
        "%d-%b-%Y",   # 06-Jul-2025
        "%d-%m-%Y",   # 08-02-2024
        "%d/%m/%Y",   # 08/02/2024
        "%d-%m-%y",   # 08-02-24
        "%d/%m/%y",   # 08/02/24
    ]
    
    for fmt in date_formats:
        try:
            parsed = datetime.strptime(date_str, fmt)
            return parsed.strftime("%Y-%m-%d")
        except ValueError:
            continue
    
    return None
