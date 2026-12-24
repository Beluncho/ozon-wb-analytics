import { FormEvent, useEffect, useState } from "react";
import { ApiError, api, queryString } from "../api";
import { PeriodFilter } from "../components/PeriodFilter";
import { Section } from "../components/Section";
import { ErrorState, Loading, Notice } from "../components/States";
import { money, monthEnd, monthStart, today } from "../format";
import { Product, Purchase } from "../types";

export function PurchasesPage() {
  const [from, setFrom] = useState(monthStart());
  const [to, setTo] = useState(monthEnd());
  const [products, setProducts] = useState<Product[]>([]);
  const [rows, setRows] = useState<Purchase[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [formError, setFormError] = useState("");
  const [productId, setProductId] = useState("");
  const [date, setDate] = useState(today());
  const [qty, setQty] = useState("1");
  const [price, setPrice] = useState("0.00");

  function load() {
    setLoading(true);
    setError("");
    api<Purchase[]>(`/purchases${queryString({ from, to })}`)
      .then(setRows)
      .catch((reason) => setError(reason.message || "Не удалось загрузить поступления"))
      .finally(() => setLoading(false));
  }

  useEffect(load, [from, to]);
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
      await api("/purchases", {
        method: "POST",
        body: JSON.stringify({
          product_id: Number(productId),
          date,
          qty: Number(qty),
          unit_price: price
        })
      });
      setNotice("Поступление сохранено. FIFO и показатели пересчитаны.");
      setQty("1");
      setPrice("0.00");
      load();
    } catch (reason) {
      setFormError(reason instanceof ApiError ? reason.message : "Не удалось сохранить поступление");
    }
  }

  return (
    <div>
      <div className="page-heading">
        <div><p className="eyebrow">Операции</p><h1>Поступления</h1></div>
        <PeriodFilter from={from} to={to} onChange={(a, b) => { setFrom(a); setTo(b); }} />
      </div>
      <Section number="01" title="Добавить поступление">
        <form className="inline-form" onSubmit={submit}>
          <label>Товар<select value={productId} onChange={(e) => setProductId(e.target.value)} required>
            {products.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select></label>
          <label>Дата<input type="date" value={date} onChange={(e) => setDate(e.target.value)} required /></label>
          <label>Количество<input type="number" min="1" step="1" value={qty} onChange={(e) => setQty(e.target.value)} required /></label>
          <label>Цена закупки<input inputMode="decimal" value={price} onChange={(e) => setPrice(e.target.value)} required /></label>
          <button className="button" type="submit">Сохранить</button>
        </form>
        {formError && <div className="field-error" role="alert">{formError}</div>}
        {notice && <Notice>{notice}</Notice>}
      </Section>
      <Section number="02" title="Список поступлений">
        {loading && <Loading />}
        {!loading && error && <ErrorState message={error} onRetry={load} />}
        {!loading && !error && (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Дата</th><th>Товар</th><th className="number">Количество</th><th className="number">Цена закупки</th><th className="number">Сумма</th></tr></thead>
              <tbody>
                {rows.map((item) => (
                  <tr key={item.id}>
                    <td>{item.date}</td><td>{item.product_name}</td><td className="number">{item.qty}</td>
                    <td className="number">{money(item.unit_price)}</td><td className="number">{money(item.total)}</td>
                  </tr>
                ))}
                {rows.length === 0 && <tr><td colSpan={5} className="muted">Поступлений за период нет.</td></tr>}
              </tbody>
            </table>
          </div>
        )}
      </Section>
    </div>
  );
}
