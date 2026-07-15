"""
Modèles pour les produits.
"""
from sqlalchemy import Column, Integer, String, Float, JSON, Text, ForeignKey, Boolean, Enum
from sqlalchemy.orm import relationship
import enum
from .base import Base, TimestampMixin


class ProductStatus(str, enum.Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    OUT_OF_STOCK = "out_of_stock"
    ARCHIVED = "archived"


class ProductType(str, enum.Enum):
    DIGITAL = "digital"
    PHYSICAL = "physical"
    SERVICE = "service"
    SUBSCRIPTION = "subscription"


class Product(Base, TimestampMixin):
    """Produit."""
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    chariow_id = Column(String(100), unique=True, index=True)
    name = Column(String(255), nullable=False)
    slug = Column(String(255), unique=True, index=True)
    description = Column(Text)
    short_description = Column(String(500))
    product_type = Column(String(20), default=ProductType.DIGITAL)
    status = Column(String(20), default=ProductStatus.DRAFT)

    # Prix
    base_price = Column(Float, nullable=False)
    sale_price = Column(Float)
    cost_price = Column(Float)
    currency = Column(String(3), default="EUR")

    # Médias
    cover_image = Column(String(500))
    gallery_images = Column(JSON, default=[])
    preview_url = Column(String(500))

    # Contenu
    content = Column(Text)  # Contenu du produit (ebook, etc.)
    file_url = Column(String(500))  # Fichier téléchargeable
    file_size = Column(Integer)
    file_format = Column(String(20))

    # SEO
    meta_title = Column(String(255))
    meta_description = Column(Text)
    keywords = Column(JSON, default=[])

    # Inventaire
    stock_quantity = Column(Integer, default=-1)  # -1 = stock infini (produit digital)
    stock_status = Column(String(20), default="in_stock")
    sku = Column(String(100), unique=True)

    # Catégorisation
    category_id = Column(Integer, ForeignKey("product_categories.id"))
    tags = Column(JSON, default=[])

    # Métriques
    view_count = Column(Integer, default=0)
    sales_count = Column(Integer, default=0)
    revenue = Column(Float, default=0.0)
    rating = Column(Float, default=0.0)
    review_count = Column(Integer, default=0)

    # IA
    ai_generated = Column(Boolean, default=False)
    ai_meta_data = Column(JSON, default={})  # Métadonnées de génération IA
    quality_score = Column(Float, default=0.0)

    # Relations
    category = relationship("ProductCategory", back_populates="products")
    variants = relationship("ProductVariant", back_populates="product")


class ProductVariant(Base, TimestampMixin):
    """Variante de produit."""
    __tablename__ = "product_variants"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    name = Column(String(100), nullable=False)
    sku = Column(String(100), unique=True)
    price_adjustment = Column(Float, default=0.0)
    stock_quantity = Column(Integer, default=-1)  # -1 = stock infini (produit digital)
    attributes = Column(JSON, default={})  # {color: "red", size: "XL"}

    product = relationship("Product", back_populates="variants")


class ProductCategory(Base, TimestampMixin):
    """Catégorie de produit."""
    __tablename__ = "product_categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    slug = Column(String(100), unique=True, index=True)
    description = Column(Text)
    parent_id = Column(Integer, ForeignKey("product_categories.id"))
    image = Column(String(500))
    sort_order = Column(Integer, default=0)

    products = relationship("Product", back_populates="category")
