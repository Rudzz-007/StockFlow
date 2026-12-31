import unittest

from fastapi.testclient import TestClient

from main import Product, app


class InventoryTests(unittest.TestCase):
    def test_threshold(self):
        for count, status in [(0, "Out of stock"), (5, "Low stock"), (6, "In stock")]:
            product = Product(sku="A", name="Test", quantity=count, reorder_at=5)
            self.assertEqual(product.status, status)

    def test_list(self):
        response = TestClient(app).get("/api/products")
        self.assertEqual(response.status_code, 200)
        rows = response.json()
        self.assertTrue(rows)
        self.assertEqual(len(rows), len({row["sku"] for row in rows}))
        self.assertIn("status", rows[0])
