from fastapi import FastAPI, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime

from database import engine, get_db, Base
from models.shipment import Shipment, ShipmentDB
from services.pdf_extractor import extract_text_from_pdf, extract_shipment_data, extract_tables_from_pdf

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Shipment PDF Extractor API",
    description="API to upload PDF invoices, extract shipment data, and store in database",
    version="1.0.0"
)


@app.get("/")
async def root():
    return {"message": "Shipment PDF Extractor API", "docs": "/docs"}


@app.post("/upload-pdf", response_model=Shipment)
async def upload_pdf(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """
    Upload a PDF invoice and extract shipment data.
    
    - Extracts shipment information using pdfplumber
    - Saves extracted data to database
    - Returns the extracted shipment data
    """
    # Validate file type
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")
    
    # Read file content
    file_bytes = await file.read()
    
    # Extract text from PDF (with layout preservation)
    text = extract_text_from_pdf(file_bytes)
    
    if not text.strip():
        raise HTTPException(status_code=400, detail="Could not extract text from PDF")
    
    # Extract tables from PDF (for column layouts)
    tables = extract_tables_from_pdf(file_bytes)
    
    # Extract shipment data using both text and tables
    extracted_data = extract_shipment_data(text, tables)
    extracted_data["source_filename"] = file.filename
    
    # Parse dates if they are strings
    if extracted_data.get("invoice_date"):
        if isinstance(extracted_data["invoice_date"], str):
            extracted_data["invoice_date"] = datetime.strptime(
                extracted_data["invoice_date"], "%Y-%m-%d"
            ).date()
    
    if extracted_data.get("eway_bill_date"):
        if isinstance(extracted_data["eway_bill_date"], str):
            extracted_data["eway_bill_date"] = datetime.strptime(
                extracted_data["eway_bill_date"], "%Y-%m-%d"
            ).date()
    
    # Create database record
    shipment_db = ShipmentDB(**extracted_data)
    db.add(shipment_db)
    db.commit()
    db.refresh(shipment_db)
    
    return shipment_db


@app.get("/shipments", response_model=List[Shipment])
async def list_shipments(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """
    List all extracted shipments.
    
    - Supports pagination with skip and limit parameters
    """
    shipments = db.query(ShipmentDB).offset(skip).limit(limit).all()
    return shipments


@app.get("/shipments/{shipment_id}", response_model=Shipment)
async def get_shipment(shipment_id: int, db: Session = Depends(get_db)):
    """
    Get a specific shipment by ID.
    """
    shipment = db.query(ShipmentDB).filter(ShipmentDB.id == shipment_id).first()
    if shipment is None:
        raise HTTPException(status_code=404, detail="Shipment not found")
    return shipment


@app.delete("/shipments/{shipment_id}")
async def delete_shipment(shipment_id: int, db: Session = Depends(get_db)):
    """
    Delete a shipment by ID.
    """
    shipment = db.query(ShipmentDB).filter(ShipmentDB.id == shipment_id).first()
    if shipment is None:
        raise HTTPException(status_code=404, detail="Shipment not found")
    
    db.delete(shipment)
    db.commit()
    return {"message": f"Shipment {shipment_id} deleted successfully"}