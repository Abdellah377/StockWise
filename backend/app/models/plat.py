from __future__ import annotations
from sqlalchemy import Boolean, Column, ForeignKey, Integer, String
from sqlalchemy.orm import relationship
from app.database import Base
from app.models.type_helpers import database_float

class Plat(Base):
    __tablename__ = "plats"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False, index=True)
    description = Column(String(255), nullable=True)
    price = Column(database_float(), default=0.0)
    service_id = Column(Integer, ForeignKey("services.id"), nullable=False)
    is_available = Column(Boolean, default=True)

    service = relationship("Service", back_populates="plats")
    recipe = relationship("Recipe", back_populates="plat", uselist=False, cascade="all, delete-orphan")
    sale_details = relationship("SaleDetail", back_populates="plat")
