import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api, queryString } from "../api";
import { useAuth } from "../auth";
import { PeriodFilter } from "../components/PeriodFilter";
import { Section } from "../components/Section";
import { ErrorState, Loading } from "../components/States";
import { money, monthEnd, monthStart, percent, statusLabel } from "../format";
import { ProductDetails } from "../types";

export function ProductPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const [from, setFrom] = useState(params.get("from") || monthStart());
  const [to, setTo] = useState(params.get("to") || monthEnd());
  const [details, setDetails] = useState<ProductDetails | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  function load() {
    setLoading(true);
    setError("");
    api<ProductDetails>(`/products/${id}/details${queryString({ from, to })}`)
      .then(setDetails)
      .catch((reason) => setError(reason.message || "Не удалось загрузить товар"))
      .finally(() => setLoading(false));
  }

  useEffect(load, [id, from, to]);

  function changePeriod(nextFrom: string, nextTo: string) {
    setFrom(nextFrom);
    setTo(nextTo);
    setParams({ from: nextFrom, to: nextTo });
  }

  if (loading) return <Loading />;
  if (error || !details) return <ErrorState message={error || "Товар не найден"} onRetry={load} />;

  return (
    <div>
      <div className="page-heading">
        <div>
          <p className="eyebrow"><Link to="/">← К Dashboard</Link></p>
          <h1>{details.product.name}</h1>
          <p className="muted">
            Внутренний SKU: {details.product.sku} · {details.product.listings.map((item) => `${item.marketplace.toUpperCase()}: ${item.external_sku}`).join(" · ")}
          </p>
        </div>
        <PeriodFilter from={from} to={to} onChange={changePeriod} />
      </div>

      <div className="kpi-grid kpi-grid-small">
        <article className="kpi-card"><span>Выручка</span><strong>{money(details.kpi.revenue)}</strong></article>
        <article className="kpi-card"><span>Себестоимость FIFO</span><strong>{money(details.kpi.cogs)}</strong></article>
        <article className="kpi-card"><span>Прибыль</span><strong>{money(details.kpi.profit)}</strong></article>
        <article className="kpi-card"><span>Маржинальность</span><strong>{percent(details.kpi.margin)}</strong></article>
      </div>

      {details.by_marketplace.length > 0 && (
        <Section number="01" title="Разбивка по площадкам">
          <div className="table-wrap">
            <table>
              <thead><tr><th>Площадка</th><th className="number">Выручка</th><th className="number">FIFO</th><th className="number">Расходы</th><th className="number">Прибыль</th></tr></thead>
              <tbody>
                {details.by_marketplace.map((item) => (
                  <tr key={item.marketplace}>
                    <td>{item.marketplace?.toUpperCase()}</td>
                    <td className="number">{money(item.revenue)}</td>
                    <td className="number">{money(item.cogs)}</td>
                    <td className="number">{money(item.expenses)}</td>
                    <td className="number">{money(item.profit)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      )}

      <Section number="02" title="Продажи и FIFO">
        {details.sales.length === 0 ? (
          <p className="muted">За выбранный период продаж нет.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Дата</th><th>Площадка</th><th className="number">Кол-во</th><th className="number">Выручка</th><th className="number">FIFO</th><th className="number">Расходы</th><th className="number">Прибыль</th><th>Статус</th></tr>
              </thead>
              <tbody>
                {details.sales.map((sale) => (
                  <tr key={sale.id}>
                    <td>{user?.role !== "viewer" ? <Link to={`/sales/${sale.id}`}>#{sale.id} · {sale.date}</Link> : sale.date}</td>
                    <td>{sale.marketplace.toUpperCase()}</td>
                    <td className="number">{sale.qty}</td>
                    <td className="number">{money(sale.revenue)}</td>
                    <td className="number">{money(sale.cogs)}</td>
                    <td className="number">{money(sale.expenses)}</td>
                    <td className="number">{money(sale.profit)}</td>
                    <td>{statusLabel(sale.status)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      <Section number="03" title="FIFO-распределение по партиям">
        <div className="table-wrap">
          <table>
            <thead><tr><th>Продажа</th><th>Дата партии</th><th>Партия</th><th className="number">Кол-во</th><th className="number">Цена</th><th className="number">Стоимость</th></tr></thead>
            <tbody>
              {details.sales.flatMap((sale) => sale.allocations.map((allocation) => (
                <tr key={`${sale.id}-${allocation.purchase_id}`}>
                  <td>#{sale.id}</td><td>{allocation.purchase_date}</td><td>#{allocation.purchase_id}</td>
                  <td className="number">{allocation.qty}</td><td className="number">{money(allocation.cost_per_unit)}</td><td className="number">{money(allocation.cost)}</td>
                </tr>
              )))}
              {details.sales.every((sale) => sale.allocations.length === 0) && (
                <tr><td colSpan={6} className="muted">Нет FIFO-распределений за период.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </Section>

      <Section number="04" title="Поступления за период">
        <div className="table-wrap">
          <table>
            <thead><tr><th>Дата</th><th>Партия</th><th className="number">Количество</th><th className="number">Цена закупки</th><th className="number">Сумма</th></tr></thead>
            <tbody>
              {details.purchases.map((purchase) => (
                <tr key={purchase.id}>
                  <td>{purchase.date}</td><td>#{purchase.id}</td><td className="number">{purchase.qty}</td>
                  <td className="number">{money(purchase.unit_price)}</td>
                  <td className="number">{money(purchase.total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section number="05" title={`Остатки на ${to}`}>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Дата партии</th><th>Партия</th><th className="number">Остаток</th><th className="number">Цена</th><th className="number">Стоимость</th></tr></thead>
            <tbody>
              {details.inventory_batches.map((batch) => (
                <tr key={batch.purchase_id}>
                  <td>{batch.purchase_date}</td><td>#{batch.purchase_id}</td><td className="number">{batch.remaining_qty}</td>
                  <td className="number">{money(batch.unit_price)}</td><td className="number">{money(batch.remaining_value)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
    </div>
  );
}
