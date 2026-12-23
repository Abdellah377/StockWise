"""Real daily customer counts required by the V6 demand model.

V6 is causal and needs one real customer count per restaurant and calendar day
over the whole history window. This additive table is the operational source
for those observations. It is never seeded with invented values: an empty or
partial table produces an explicit validation error instead of a forecast.
"""

from __future__ import annotations

from sqlalchemy import Column, Integer, String, UniqueConstraint

from app.database import Base
from app.models.type_helpers import database_datetime


class CustomerCount(Base):
    __tablename__ = "customer_counts"
    __table_args__ = (
        UniqueConstraint("restaurant_id", "count_date", name="uq_customer_counts_store_day"),
    )

    id = Column(Integer, primary_key=True, index=True)
    restaurant_id = Column(String(40), nullable=False, index=True)
    count_date = Column(database_datetime(), nullable=False, index=True)
    customer_count = Column(Integer, nullable=False)
