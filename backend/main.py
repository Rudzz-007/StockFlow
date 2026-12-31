from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field, computed_field

app = FastAPI(title="StockFlow")


class Product(BaseModel):
    sku: str
    name: str
    quantity: int = Field(ge=0)
    reorder_at: int = Field(ge=0)

    @computed_field
    @property
    def status(self) -> Literal["Out of stock", "Low stock", "In stock"]:
        if self.quantity == 0:
            return "Out of stock"
        return "Low stock" if self.quantity <= self.reorder_at else "In stock"


PRODUCTS = [
    Product(sku="KB-101", name="Mechanical keyboard", quantity=42, reorder_at=10),
    Product(sku="MS-203", name="Wireless mouse", quantity=6, reorder_at=8),
    Product(sku="CB-305", name="USB-C cable", quantity=0, reorder_at=20),
    Product(sku="ST-412", name="Laptop stand", quantity=26, reorder_at=5),
    Product(sku="HB-502", name="USB hub", quantity=8, reorder_at=8),
    Product(sku="HP-601", name="Studio headphones", quantity=31, reorder_at=10),
]


@app.get("/api/products")
def list_products() -> list[Product]:
    return PRODUCTS
