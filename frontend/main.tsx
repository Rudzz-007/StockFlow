import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

type Product = {
  id: number;
  version: number;
  sku: string;
  name: string;
  quantity: number;
  reorder_at: number;
  status: "In stock" | "Low stock" | "Out of stock";
};
type Insight = {
  sku: string;
  days: number;
  forecast: number | null;
  segment: string | null;
  unusual: boolean | null;
};
type Editor =
  { mode: "Add" } | { mode: "Edit" | "Sell" | "Delete"; item: Product };

function Inventory() {
  const [products, setProducts] = useState<Product[]>([]);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("All products");
  const [token, setToken] = useState(sessionStorage.getItem("session") || "");
  const [register, setRegister] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [ready, setReady] = useState(false);
  const [editor, setEditor] = useState<Editor | null>(null);
  const [insights, setInsights] = useState<Insight[] | null>(null);
  const selected = editor && editor.mode !== "Add" ? editor.item : undefined;

  function clearSession() {
    sessionStorage.removeItem("session");
    setToken("");
    setProducts([]);
    setEditor(null);
    setInsights(null);
    setReady(false);
    setQuery("");
    setFilter("All products");
    setRegister(false);
  }
  async function api(path: string, method = "GET", body?: unknown) {
    const response = await fetch("/api/" + path, {
      method,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: "Bearer " + token } : {}),
      },
      body: JSON.stringify(body),
    });
    if (response.status === 204) return;
    const data = await response.json().catch(() => null);
    if (response.status === 401 && token) clearSession();
    if (!response.ok || data === null)
      throw new Error(
        typeof data?.detail === "string"
          ? data.detail
          : response.status === 422
            ? "Check your input values."
            : "Could not reach StockFlow.",
      );
    return data;
  }
  async function run(job: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await job();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Try again.");
    } finally {
      setBusy(false);
    }
  }
  async function refresh() {
    setEditor(null);
    setInsights(null);
    setReady(false);
    setProducts(await api("products"));
    setReady(true);
  }
  useEffect(() => {
    if (token) void run(refresh);
  }, [token]);
  async function save(data: FormData) {
    if (!editor) return;
    const suffix = selected ? "?version=" + selected.version : "";
    const url = "products/" + selected?.id;
    if (editor.mode === "Delete") await api(url + suffix, "DELETE");
    else if (editor.mode === "Sell")
      await api(url + "/sales" + suffix, "POST", {
        units: Number(data.get("units")),
      });
    else {
      await api(
        selected ? url + suffix : "products",
        selected ? "PUT" : "POST",
        {
          sku: data.get("sku"),
          name: data.get("name"),
          quantity: Number(data.get("quantity")),
          reorder_at: Number(data.get("reorder_at")),
        },
      );
      setQuery("");
      setFilter("All products");
    }
    await refresh();
  }
  const rows = products.filter(
    (p) =>
      (filter === "All products" || p.status === filter) &&
      [p.name, p.sku].some((v) =>
        v.toLowerCase().includes(query.trim().toLowerCase()),
      ),
  );
  const alert = error && <p role="alert">{error}</p>;
  return (
    <>
      <header>
        <b>
          <i aria-hidden="true">≋</i> StockFlow
        </b>
        {token && (
          <button
            disabled={busy}
            onClick={() =>
              run(async () => {
                await api("logout", "POST");
                clearSession();
              })
            }
          >
            Sign out
          </button>
        )}
      </header>
      {!token ? (
        <main className="login">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const data = Object.fromEntries(new FormData(e.currentTarget));
              run(async () => {
                const result = await api(
                  register ? "register" : "login",
                  "POST",
                  data,
                );
                sessionStorage.setItem("session", result.token);
                setToken(result.token);
              });
            }}
          >
            <h1>{register ? "Create account" : "Sign in"}</h1>
            <label>
              Username
              <input
                name="username"
                required
                autoComplete="username"
                pattern="[a-zA-Z0-9_.\-]{3,40}"
                title="3–40 letters, numbers, underscores, dots or hyphens"
              />
            </label>
            <label>
              Password
              <input
                name="password"
                required
                type="password"
                minLength={10}
                maxLength={128}
                autoComplete={register ? "new-password" : "current-password"}
              />
            </label>
            {register && (
              <small>Use at least 10 characters for your password.</small>
            )}
            {alert}
            <button className="primary" disabled={busy}>
              {register ? "Create account" : "Sign in"}
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setRegister(!register);
                setError("");
              }}
            >
              {register ? "Back to sign in" : "Create account"}
            </button>
          </form>
        </main>
      ) : (
        <main>
          <div className="bar">
            <h1>Inventory</h1>
            <button disabled={busy} onClick={() => run(refresh)}>
              Refresh
            </button>
            {ready && (
              <button
                className="primary"
                disabled={busy}
                onClick={() => setEditor({ mode: "Add" })}
              >
                + Add product
              </button>
            )}
          </div>
          {busy && <p role="status">Working…</p>}
          {alert}
          {editor && (
            <form
              key={editor.mode + selected?.id}
              onSubmit={(e) => {
                e.preventDefault();
                const data = new FormData(e.currentTarget);
                run(() => save(data));
              }}
            >
              <h2>
                {editor.mode} {selected?.name || "product"}
              </h2>
              {editor.mode === "Delete" ? (
                <p>This removes the product and all its sales history.</p>
              ) : editor.mode === "Sell" ? (
                <label>
                  Units sold
                  <input
                    name="units"
                    type="number"
                    defaultValue={1}
                    min={1}
                    max={selected?.quantity}
                    required
                  />
                </label>
              ) : (
                <div className="fields">
                  <label>
                    Product name
                    <input
                      name="name"
                      maxLength={100}
                      defaultValue={selected?.name}
                      required
                    />
                  </label>
                  <label>
                    SKU
                    <input
                      name="sku"
                      pattern="[a-zA-Z0-9_\-]{1,32}"
                      defaultValue={selected?.sku}
                      required
                    />
                  </label>
                  <label>
                    On hand
                    <input
                      name="quantity"
                      type="number"
                      min={0}
                      max={1000000}
                      defaultValue={selected?.quantity ?? 0}
                      required
                    />
                  </label>
                  <label>
                    Reorder at
                    <input
                      name="reorder_at"
                      type="number"
                      min={0}
                      max={1000000}
                      defaultValue={selected?.reorder_at ?? 5}
                      required
                    />
                  </label>
                </div>
              )}
              <button
                disabled={busy}
                className={editor.mode === "Delete" ? "danger" : "primary"}
              >
                {editor.mode === "Delete"
                  ? "Confirm deletion"
                  : editor.mode === "Sell"
                    ? "Record sale"
                    : "Save product"}
              </button>
              <button
                disabled={busy}
                type="button"
                onClick={() => {
                  setEditor(null);
                  setError("");
                }}
              >
                Cancel
              </button>
            </form>
          )}
          {ready && !products.length && !editor && (
            <article className="empty">
              <h2>Your inventory is empty</h2>
              <p>
                Add your first product or explore six sample products with eight
                weeks of synthetic sales.
              </p>
              <button
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    await api("demo", "POST");
                    await refresh();
                  })
                }
              >
                Load sample inventory
              </button>
            </article>
          )}
          {ready && products.length > 0 && (
            <>
              <section aria-label="Filter by stock status">
                {["All products", "In stock", "Low stock", "Out of stock"].map(
                  (label) => (
                    <button
                      key={label}
                      aria-pressed={filter === label}
                      onClick={() => setFilter(label)}
                    >
                      {label}
                      <strong>
                        {
                          products.filter(
                            (p) =>
                              label === "All products" || p.status === label,
                          ).length
                        }
                      </strong>
                    </button>
                  ),
                )}
              </section>
              <div className="bar">
                <input
                  type="search"
                  aria-label="Search products"
                  placeholder="Search by product or SKU"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
                <button
                  disabled={busy}
                  onClick={() =>
                    insights
                      ? setInsights(null)
                      : run(async () => setInsights(await api("insights")))
                  }
                >
                  {insights ? "Hide insights" : "Analyze sales"}
                </button>
              </div>
              {insights && (
                <article className="analysis">
                  <h2>Sales insights</h2>
                  <div>
                    Estimates use 28–56 complete UTC days with at least one
                    sale. Segments require three distinct sales profiles.
                    Missing days count as zero sales.
                  </div>
                  <table>
                    <thead>
                      <tr>
                        <th>SKU</th>
                        <th>Next 7 days</th>
                        <th>Yesterday</th>
                        <th>Sales pace</th>
                      </tr>
                    </thead>
                    <tbody>
                      {insights.map((i) => (
                        <tr key={i.sku}>
                          <td>{i.sku}</td>
                          <td>
                            {i.forecast === null
                              ? "Awaiting history"
                              : i.forecast + " units"}
                          </td>
                          <td>
                            {i.unusual === null
                              ? "—"
                              : i.unusual
                                ? "Unusual"
                                : "Typical"}
                          </td>
                          <td>{i.segment ?? "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </article>
              )}
              <article>
                <table aria-label="Inventory levels">
                  <thead>
                    <tr>
                      <th>Product</th>
                      <th>On hand</th>
                      <th>Reorder at</th>
                      <th>Status</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((p) => (
                      <tr key={p.id}>
                        <td>
                          {p.name}
                          <code>{p.sku}</code>
                        </td>
                        <td>{p.quantity}</td>
                        <td>{p.reorder_at}</td>
                        <td>
                          <span data-status={p.status}>{p.status}</span>
                        </td>
                        <td>
                          {(["Sell", "Edit", "Delete"] as const).map((mode) => (
                            <button
                              key={mode}
                              disabled={
                                busy || (mode === "Sell" && !p.quantity)
                              }
                              onClick={() => {
                                setError("");
                                setEditor({ mode, item: p });
                                window.scrollTo(0, 0);
                              }}
                            >
                              {mode}
                            </button>
                          ))}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {!rows.length && (
                  <p role="status">No products match your filters.</p>
                )}
              </article>
            </>
          )}
        </main>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<Inventory />);
