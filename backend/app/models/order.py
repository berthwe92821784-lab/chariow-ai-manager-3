"""
Modèles pour les commandes.
"""
from sqlalchemy import Column, Integer, String, Float, JSON, Text, ForeignKey, Boolean, DateTime, Enum
from sqlalchemy.orm import relationship
import enum
from .base import Base, TimestampMixin


class OrderStatus(str, enum.Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    PROCESSING = "processing"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class Order(Base, TimestampMixin):
    """Commande."""
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    chariow_id = Column(String(100), unique=True, index=True)
    order_number = Column(String(100), unique=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)

    subtotal = Column(Float, default=0.0)
    total_amount = Column(Float, default=0.0)
    tax_amount = Column(Float, default=0.0)
    shipping_cost = Column(Float, default=0.0)
    discount_amount = Column(Float, default=0.0)
    currency = Column(String(3), default="EUR")

    status = Column(String(20), default=OrderStatus.PENDING)
    payment_status = Column(String(20), default="pending")
    fulfillment_status = Column(String(20), default="unfulfilled")

    billing_address = Column(JSON)
    shipping_address = Column(JSON)

    notes = Column(Text)
    source = Column(String(50), default="web")
    ip_address = Column(String(45))
    user_agent = Column(Text)

    placed_at = Column(DateTime)
    paid_at = Column(DateTime)
    shipped_at = Column(DateTime)
    delivered_at = Column(DateTime)

    customer = relationship("Customer", back_populates="orders")
    items = relationship("OrderItem", back_populates="order")


class OrderItem(Base, TimestampMixin):
    """Ligne de commande."""
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"))
    variant_id = Column(Integer, ForeignKey("product_variants.id"))

    product_name = Column(String(255))
    sku = Column(String(100))
    quantity = Column(Integer, default=1)
    unit_price = Column(Float, default=0.0)
    total_price = Column(Float, default=0.0)
    tax_rate = Column(Float, default=0.0)

    meta_data = Column(JSON, default={})

    order = relationship("Order", back_populates="items")
