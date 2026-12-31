import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'

type Product = {
  sku: string
  name: string
  quantity: number
  reorder_at: number
  status: 'In stock' | 'Low stock' | 'Out of stock'
}

function Inventory() {
  const [products, setProducts] = useState<Product[]>([])
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('All products')
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading')

  useEffect(() => {
    if (state !== 'loading') return
    fetch('/api/products')
      .then(response => {
        if (!response.ok) throw new Error('Inventory unavailable')
        return response.json()
      })
      .then(data => {
        setProducts(data)
        setState('ready')
      })
      .catch(() => setState('error'))
  }, [state])

  const rows = products.filter(p =>
    (filter === 'All products' || p.status === filter) &&
    [p.name, p.sku].some(value => value.toLowerCase().includes(query.trim().toLowerCase()))
  )

  return <>
    <header><b><i aria-hidden="true">≋</i> StockFlow</b><small>Demo inventory</small></header>
    <main>
      <h1>Inventory</h1>
      {state === 'loading' && <p role="status">Loading products…</p>}
      {state === 'error' && <p role="alert">Couldn’t load products. <button onClick={() => setState('loading')}>Retry</button></p>}
      {state === 'ready' && <>
        <section aria-label="Filter by stock status">
          {['All products', 'In stock', 'Low stock', 'Out of stock'].map(label =>
            <button key={label} aria-pressed={filter === label} onClick={() => setFilter(label)}>
              {label}<strong>{products.filter(p => label === 'All products' || p.status === label).length}</strong>
            </button>
          )}
        </section>
        <input type="search" aria-label="Search products" placeholder="Search by product or SKU" value={query} onChange={e => setQuery(e.target.value)} />
        <article>
          <table aria-label="Inventory levels">
            <thead><tr><th>Product</th><th>On hand</th><th>Reorder at</th><th>Status</th></tr></thead>
            <tbody>{rows.map(p => <tr key={p.sku}>
              <td>{p.name}<code>{p.sku}</code></td>
              <td>{p.quantity}</td><td>{p.reorder_at}</td>
              <td><span data-status={p.status}>{p.status}</span></td>
            </tr>)}</tbody>
          </table>
          {!rows.length && <p role="status">No products match your filters.</p>}
        </article>
      </>}
    </main>
  </>
}

createRoot(document.getElementById('root')!).render(<Inventory />)
