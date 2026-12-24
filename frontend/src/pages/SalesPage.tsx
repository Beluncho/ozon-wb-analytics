import { FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, api, queryString } from "../api";
import { PeriodFilter } from "../components/PeriodFilter";
import { Section } from "../components/Section";
import { ErrorState, Loading, Notice } from "../components/States";
import { money, monthEnd, monthStart, statusLabel, today } from "../format";
import { Product, Sale } from "../types";

export function SalesPage() {
  const [from, setFrom] = useState(monthStart());
  const [to, setTo] = useState(monthEnd());
  const [marketplace, setMarketplace] = useState("");
  const [products, setProducts] = useState<Product[]>([]);
  const [rows, setRows] = useState<Sale[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [formError, setFormError] = useState("");
  const [productId, setProductId] = useState("");
  const [saleMarketplace, setSaleMarketplace] = useState("ozon");
  const [date, setDate] = useState(today());
  const [qty, setQty] = useState("1");
  const [price, setPrice] = useState("1500.00");
  const [status, setStatus] = useState("sold_final");

  function load() {
    setLoading(true);
    setError("");
    api<Sale[]>(`/sales${queryString({ from, to, marketplace })}`)
      .then(setRows)
      .catch((reason) => setError(reason.message || "Не удалось загрузить продажи"))
      .finally(() => setLoading(false));
  }

  useEffect(load, [from, to, marketplace]);
  useEffect(() => {
    api<Product[]>("/products")
      .then((items) => {
        setProducts(items);
        if (items[0]) setProductId(String(items[0].id));
      })
      .catch((reason) => setError(reason.message || "Не удалось загрузить товары"));
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setFormError("");
    setNotice("");
    try {
      await api("/sales", {
        method: "POST",
        body: JSON.stringify({
          product_id: Number(productId),
          marketplace: saleMarketplace,
          date,
          qty: Number(qty),
          unit_price: price,
          status
        })
      });
      setNotice("Продажа сохранена. FIFO и показатели пересчитаны.");
      setQty("1");
      load();
    } catch (reason) {
      setFormError(reason instanceof ApiError ? reason.message : "Не удалось сохранить продажу");
    }
  }

  return (
    <div>
      <div className="page-heading">
        <div><p className="eyebrow">Операции</p><h1>Продажи</h1></div>
        <PeriodFilter from={from} to={to} onChange={(a, b) => { setFrom(a); setTo(b); }} />
      </div>
      <Section number="01" title="Добавить продажу">
        <form className="inline-form" onSubmit={submit}>
          <label>Товар<select value={productId} onChange={(e) => setProductId(e.target.value)} required>
            {products.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select></label>
          <label>Площадка<select value={saleMarketplace} onChange={(e) => setSaleMarketplace(e.target.value)}>
            <option value="ozon">Ozon</option><option value="wb">Wildberries</option>
          </select></label>
          <label>Дата<input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></label>
          <label>Количество<input type="number" min="1" step="1" value={qty} onChange={(e) => setQty(e.target.value)} required /></label>
          <label>Цена<input inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} required /></label>
          <label>Статус<select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="sold_final">Продажа</option>
            <option value="sold_returnable">Возможен возврат</option>
            <option value="returned">Возврат</option>
          </select></label>
          <button className="button" type="submit">Сохранить</button>
        </form>
        {formError && <div className="field-error" role="alert">{formError}</div>}
        {notice && <Notice>{notice}</Notice>}
      </Section>
      <Section number="02" title="Список продаж" aside={
        <label className="inline-select">Площадка<select value={marketplace} onChange={(e) => setMarketplace(e.target.value)}>
          <option value="">Все</option><option value="ozon">Ozon</option><option value="wb">Wildberries</option>
        </select></label>
      }>
        {loading && <Loading />}
        {!loading && error && <ErrorState message={error} onRetry={load} />}
        {!loading && !error && (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Дата</th><th>Площадка</th><th>Товар</th><th className="number">Кол-во</th><th className="number">Выручка</th><th className="number">FIFO</th><th className="number">Расходы</th><th className="number">Прибыль</th><th>Статус</th><th /></tr></thead>
              <tbody>
                {rows.map((sale) => (
                  <tr key={sale.id}>
                    <td>{sale.date}</td><td>{sale.marketplace.toUpperCase()}</td><td>{sale.product_name}</td>
                    <td className="number">{sale.qty}</td><td className="number">{money(sale.revenue)}</td>
                    <td className="number">{money(sale.cogs)}</td><td className="number">{money(sale.expenses)}</td>
                    <td className="number">{money(sale.profit)}</td><td>{statusLabel(sale.status)}</td>
                    <td><Link to={`/sales/${sale.id}`}>Детали</Link></td>
                  </tr>
                ))}
                {rows.length === 0 && <tr><td colSpan={10} className="muted">Продаж за период нет.</td></tr>}
              </tbody>
            </table>
          </div>
        )}
      </Section>
    </div>
  );
}
