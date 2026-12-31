import os
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient

tmp = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = "sqlite:///" + str(Path(tmp.name) / "test.sqlite3")
if os.getenv("TEST_POSTGRES") == "1":
    os.environ["DATABASE_URL"] = "postgresql://localhost:55432/stockflow_test"

from main import app, engine, schema, sales
from sqlalchemy import select


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.client.__enter__()
        self.account = dict(username="tester", password="test-only-passphrase")
        self.auth = self.register(self.account)
        self.item = dict(sku="ab", name="Stand", quantity=5, reorder_at=5)

    def register(self, account):
        r = self.client.post("/api/register", json=account)
        self.assertEqual(r.status_code, 201, r.text)
        return {"Authorization": "Bearer " + r.json()["token"]}

    def tearDown(self):
        assert engine.url.database in (
            str(Path(tmp.name) / "test.sqlite3"),
            "stockflow_test",
        )
        assert engine.url.host in (None, "localhost")
        schema.drop_all(engine)
        self.client.__exit__(None, None, None)

    def test_auth(self):
        c = self.client
        self.assertEqual(c.get("/api/products").status_code, 401)
        self.assertEqual(
            c.post(
                "/api/login", json={**self.account, "password": "wrong-password"}
            ).status_code,
            401,
        )
        self.assertEqual(c.post("/api/logout", headers=self.auth).status_code, 204)
        self.assertEqual(c.get("/api/products", headers=self.auth).status_code, 401)
        self.assertEqual(c.post("/api/login", json=self.account).status_code, 200)

    def test_crud(self):
        c = self.client
        other = self.register({**self.account, "username": "other"})
        c.headers.update(self.auth)
        pid = c.post("/api/products", json=self.item).json()["id"]
        url = f"/api/products/{pid}?version=1"
        self.assertEqual(c.post("/api/products", json=self.item).status_code, 409)
        self.assertEqual(c.get("/api/products", headers=other).json(), [])
        self.assertEqual(c.delete(url, headers=other).status_code, 409)
        self.assertEqual(c.put(url, headers=other, json=self.item).status_code, 409)
        self.assertEqual(c.get("/api/products").json()[0]["status"], "Low stock")
        self.assertEqual(c.put(url, json={**self.item, "quantity": 7}).status_code, 204)
        self.assertEqual(c.get("/api/products").json()[0]["status"], "In stock")
        self.assertEqual(c.delete(url).status_code, 409)
        self.assertEqual(c.delete(f"/api/products/{pid}?version=2").status_code, 204)
        self.assertEqual(c.get("/api/products").json(), [])

    def test_sales(self):
        c = self.client
        c.headers.update(self.auth)
        pid = c.post("/api/products", json=self.item).json()["id"]
        url = f"/api/products/{pid}/sales?version="
        for version, n, status in [(1, 6, 409), (1, 2, 204), (1, 1, 409), (2, 3, 204)]:
            self.assertEqual(
                c.post(url + str(version), json={"units": n}).status_code, status
            )
        self.assertEqual(c.get("/api/products").json()[0]["status"], "Out of stock")
        self.assertIsNone(c.get("/api/insights").json()[0]["forecast"])
        with engine.connect() as conn:
            self.assertEqual(conn.scalar(select(sales.c.units)), 5)
        c.delete(f"/api/products/{pid}?version=3")
        with engine.connect() as conn:
            self.assertIsNone(conn.scalar(select(sales.c.units)))

    def test_models(self):
        c = self.client
        c.headers.update(self.auth)
        self.assertEqual(c.post("/api/demo").status_code, 201)
        self.assertEqual(c.post("/api/demo").status_code, 409)
        rows = c.get("/api/insights").json()
        self.assertEqual(len(rows), 6)
        self.assertTrue(
            all(x["forecast"] >= 0 and isinstance(x["unusual"], bool) for x in rows)
        )
        self.assertEqual(len({x["segment"] for x in rows}), 3)
        self.assertEqual([x["sku"] for x in rows if x["unusual"]], ["MS-203"])
