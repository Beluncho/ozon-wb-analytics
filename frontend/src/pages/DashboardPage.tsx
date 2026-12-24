import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, queryString } from "../api";
import { PeriodFilter } from "../components/PeriodFilter";
import { Section } from "../components/Section";
import { EmptyState, ErrorState, Loading } from "../components/States";
import { money, monthEnd, monthStart, percent } from "../format";
import { Metric, Summary } from "../types";

type SortKey = "profit" | "revenue" | "expenses";

export function DashboardPage() {
  const [params, setParams] = useSearchParams();
  const [from, setFrom] = useState(params.get("from") || monthStart());
  const [to, setTo] = useState(params.get("to") || monthEnd());
  const [summary, setSummary] = useState<Summary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [sortKey, setSortKey] = useState<SortKey>("profit");

  function load() {
    setLoading(true);
    setError("");
    api<Summary>(`/summary${queryString({ from, to })}`)
      .then(setSummary)
      .catch((reason) => setError(reason.message || "Не удалось загрузить показатели"))
      .finally(() => setLoading(false));
  }

  useEffect(load, [from, to]);

  function changePeriod(nextFrom: string, nextTo: string) {
    setFrom(nextFrom);
    setTo(nextTo);
    setParams({ from: nextFrom, to: nextTo });
  }

  const rows = [...(summary?.by_product_marketplace || [])].sort((left, right) => {
    const parse = (value: string) => Number(value.replace(",", "."));
    return parse(right[sortKey]) - parse(left[sortKey]);
  });

  return (
    <div>
      <div className="page-heading">
        <div>
          <p className="eyebrow">Утренняя сводка</p>
          <h1>Показатели бизнеса</h1>
          <p className="muted">Период: {from} — {to}</p>
        </div>
        <PeriodFilter from={from} to={to} onChange={changePeriod} />
      </div>

      {loading && <Loading />}
      {!loading && error && <ErrorState message={error} onRetry={load} />}
      {!loading && summary && summary.by_product_marketplace.length === 0 && (
        <EmptyState>
          В выбранном периоде нет продаж. Измените период или запустите импорт мок-данных.
        </EmptyState>
      )}
      {!loading && summary && summary.by_product_marketplace.length > 0 && (
        <>
          <div className="kpi-grid">
            <a className="kpi-card kpi-card-link" href="#product-marketplace">
              <span>Выручка</span>
              <strong>{money(summary.totals.revenue)}</strong>
              <small>за период</small>
            </a>
            <a className="kpi-card kpi-card-link" href="#product-marketplace">
              <span>Прибыль</span>
              <strong>{money(summary.totals.profit)}</strong>
              <small>выручка − FIFO − расходы</small>
            </a>
            <a className="kpi-card kpi-card-link" href="#product-marketplace">
              <span>Маржинальность</span>
              <strong>{percent(summary.totals.margin)}</strong>
              <small>прибыль / выручка</small>
            </a>
            <a className="kpi-card kpi-card-link" href="#inventory">
              <span>Стоимость остатков</span>
              <strong>{money(summary.inventory.total_value)}</strong>
              <small>на {to}</small>
            </a>
          </div>

          <Section number="01" title="Где наиболее высокие расходы">
            <div className="expense-summary">
              <div><span>Комиссия</span><strong>{money(summary.expenses.commission)}</strong></div>
              <div><span>Логистика</span><strong>{money(summary.expenses.logistics)}</strong></div>
              <div><span>Реклама</span><strong>{money(summary.expenses.advertising)}</strong></div>
              <div><span>Итого</span><strong>{money(summary.expenses.total)}</strong></div>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Товар</th><th>Площадка</th><th className="number">Комиссия</th>
                    <th className="number">Логистика</th><th className="number">Реклама</th>
                    <th className="number">Итого</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.expenses.items.map((item) => (
                    <tr key={`${item.product_id}-${item.marketplace}`}>
                      <td><Link to={`/products/${item.product_id}?from=${from}&to=${to}`}>{item.product_name}</Link></td>
                      <td>{item.marketplace.toUpperCase()}</td>
                      <td className="number">{money(item.commission)}</td>
                      <td className="number">{money(item.logistics)}</td>
                      <td className="number">{money(item.advertising)}</td>
                      <td className="number">{money(item.total)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Section>

          <Section
            number="02"
            id="product-marketplace"
            title="Товар × площадка"
            aside={
              <label className="inline-select">
                Сортировка
                <select value={sortKey} onChange={(event) => setSortKey(event.target.value as SortKey)}>
                  <option value="profit">по прибыли</option>
                  <option value="revenue">по выручке</option>
                  <option value="expenses">по расходам</option>
                </select>
              </label>
            }
          >
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Товар</th><th>Площадка</th><th className="number">Продано</th>
                    <th className="number">Выручка</th><th className="number">FIFO</th>
                    <th className="number">Расходы</th><th className="number">Прибыль</th>
                    <th className="number">Маржа</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((item: Metric) => (
                    <tr key={`${item.product_id}-${item.marketplace}`}>
                      <td><Link to={`/products/${item.product_id}?from=${from}&to=${to}`}>{item.product_name}</Link></td>
                      <td>{item.marketplace?.toUpperCase()}</td>
                      <td className="number">{item.qty_sold}</td>
                      <td className="number">{money(item.revenue)}</td>
                      <td className="number">{money(item.cogs)}</td>
                      <td className="number">{money(item.expenses)}</td>
                      <td className={`number ${Number(item.profit) < 0 ? "negative" : "positive"}`}>{money(item.profit)}</td>
                      <td className="number">{percent(item.margin)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Section>

          <Section id="inventory" number="03" title="Сколько денег в товарных остатках">
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Товар</th><th className="number">Остаток, шт.</th>
                    <th className="number">Стоимость по FIFO</th>
                    <th className="number">Средняя закупка</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.inventory.items.map((item) => (
                    <tr key={item.product_id}>
                      <td><Link to={`/products/${item.product_id}?from=${from}&to=${to}`}>{item.product_name}</Link></td>
                      <td className="number">{item.qty}</td>
                      <td className="number">{money(item.value)}</td>
                      <td className="number">{money(item.average_purchase_price)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Section>
        </>
      )}
    </div>
  );
}
