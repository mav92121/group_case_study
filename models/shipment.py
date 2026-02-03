from pydantic import BaseModel, Field
from typing import Optional
from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import Column, Integer, String, Date, Numeric, DateTime
from database import Base


# SQLAlchemy Model for Database
class ShipmentDB(Base):
    """SQLAlchemy model for storing shipment data in database."""
    __tablename__ = "shipments"

    id = Column(Integer, primary_key=True, index=True)
    
    # Consignor Details
    consignor = Column(String, nullable=True)
    consignor_gst = Column(String, nullable=True)

    # Invoice Details
    invoice_no = Column(String, nullable=True, index=True)
    invoice_date = Column(Date, nullable=True)

    # Item Details
    description = Column(String, nullable=True)
    hsn_code = Column(String, nullable=True)

    # Shipping Details
    vessel = Column(String, nullable=True)
    eway_bill_no = Column(String, nullable=True)
    eway_bill_date = Column(Date, nullable=True)
    truck_no = Column(String, nullable=True)
    despatch_from = Column(String, nullable=True)

    # Weight and Pricing
    weight = Column(Numeric(10, 3), nullable=True)
    rate = Column(Numeric(10, 2), nullable=True)
    amount_before_tax = Column(Numeric(12, 2), nullable=True)
    amount_after_tax = Column(Numeric(12, 2), nullable=True)
    amount_in_words = Column(String, nullable=True)

    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    source_filename = Column(String, nullable=True)


# Pydantic Model for API Response
class Shipment(BaseModel):
    """Pydantic model for API responses and validation."""

    id: Optional[int] = None
    
    # Consignor Details
    consignor: Optional[str] = Field(None, description="Name of the consignor")
    consignor_gst: Optional[str] = Field(None, description="GST number of the consignor")

    # Invoice Details
    invoice_no: Optional[str] = Field(None, description="Invoice number")
    invoice_date: Optional[date] = Field(None, description="Date of the invoice")

    # Item Details
    description: Optional[str] = Field(None, description="Description of the goods")
    hsn_code: Optional[str] = Field(None, description="HSN code")

    # Shipping Details
    vessel: Optional[str] = Field(None, description="Vessel name for shipping")
    eway_bill_no: Optional[str] = Field(None, description="E-way bill number")
    eway_bill_date: Optional[date] = Field(None, description="E-way bill date")
    truck_no: Optional[str] = Field(None, description="Truck/vehicle number")
    despatch_from: Optional[str] = Field(None, description="Location from where goods are dispatched")

    # Weight and Pricing
    weight: Optional[Decimal] = Field(None, description="Weight of the shipment")
    rate: Optional[Decimal] = Field(None, description="Rate per unit")
    amount_before_tax: Optional[Decimal] = Field(None, description="Amount before tax")
    amount_after_tax: Optional[Decimal] = Field(None, description="Amount after tax")
    amount_in_words: Optional[str] = Field(None, description="Total amount in words")

    # Metadata
    created_at: Optional[datetime] = None
    source_filename: Optional[str] = None

    class Config:
        from_attributes = True
