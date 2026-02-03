from pydantic import BaseModel, Field
from typing import Optional
from datetime import date
from decimal import Decimal


class Shipment(BaseModel):
    """
    Model representing shipment data extracted from PDF documents.
    """

    # Consignor Details
    consignor: str = Field(..., description="Name of the consignor")
    consignor_gst: str = Field(..., description="GST number of the consignor")

    # Invoice Details
    invoice_no: str = Field(..., description="Invoice number")
    invoice_date: date = Field(..., description="Date of the invoice")

    # Item Details
    description: str = Field(..., description="Description of the goods")
    hsn_code: str = Field(..., description="HSN (Harmonized System of Nomenclature) code")

    # Shipping Details
    vessel: Optional[str] = Field(None, description="Vessel name for shipping")
    eway_bill_no: str = Field(..., description="E-way bill number")
    eway_bill_date: date = Field(..., description="E-way bill date")
    truck_no: str = Field(..., description="Truck/vehicle number")
    despatch_from: str = Field(..., description="Location from where goods are dispatched")

    # Weight and Pricing
    weight: Decimal = Field(..., description="Weight of the shipment")
    rate: Decimal = Field(..., description="Rate per unit")
    amount_before_tax: Decimal = Field(..., description="Amount before tax")
    amount_after_tax: Decimal = Field(..., description="Amount after tax (total amount)")
    amount_in_words: str = Field(..., description="Total amount expressed in words")

    class Config:
        json_schema_extra = {
            "example": {
                "consignor": "ABC Enterprises Pvt Ltd",
                "consignor_gst": "27AABCU9603R1ZM",
                "invoice_no": "INV-2026-001234",
                "invoice_date": "2026-02-03",
                "description": "Industrial Machinery Parts",
                "hsn_code": "8481",
                "vessel": "MV Cargo Express",
                "eway_bill_no": "1234567890123",
                "eway_bill_date": "2026-02-03",
                "truck_no": "MH12AB1234",
                "despatch_from": "Mumbai, Maharashtra",
                "weight": 500.50,
                "rate": 100.00,
                "amount_before_tax": 50050.00,
                "amount_after_tax": 59059.00,
                "amount_in_words": "Fifty Nine Thousand Fifty Nine Rupees Only",
            }
        }
