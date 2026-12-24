import { FormEvent, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, api } from "../api";
import { Section } from "../components/Section";
import { ErrorState, Loading, Notice } from "../components/States";
import { money, percent, statusLabel } from "../format";
import { Sale } from "../types";

export function SaleDetailPage() {
  const { id } = useParams();
  const [sale, setSale] = useState<Sale | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [formError, setFormError] = useState("");
  const [commission, setCommission] = useState("0.00");
  const [logistics, setLogistics] = useState("0.00");
  const [advertising, setAdvertising] = useState("0.00");

  function load(showLoading = true) {
    if (showLoading) setLoading(true);
    setError("");
    api<Sale>(`/sales/${id}`)
      .then((result) => {
        setSale(result);
        setCommission(result.expense_record?.commission || "0.00");
        setLogistics(result.expense_record?.logistics || "0.00");
        setAdvertising(result.expense_record?.advertising || "0.00");
      })
      .catch((reason) => setError(reason.message || "Не удалось загрузить продажу"))
      .finally(() => setLoading(false));
  }

  useEffect(() => load(), [id]);

  async function saveExpenses(event: FormEvent) {
    event.preventDefault();
    setFormError("");
    setNotice("");
    try {
      await api(`/sales/${id}/expenses`, {
        method: "PUT",
        body: JSON.stringify({ commission, logistics, advertising })
      });
      setNotice("Расходы сохранены. Прибыль пересчитана.");
      load(false);
    } catch (reason) {
      setFormError(reason instanceof ApiError ? reason.message : "Не удалось сохранить расходы");
    }
  }

  if (loading) return <Loading />;
  if (error || !sale) return <ErrorState message={error || "Продажа не найдена"} onRetry={() => load()} />;

  return (
    <div>
      <div className="page-heading">
        <div>
          <p className="eyebrow"><Link to="/sales">← К продажам</Link></p>
          <h1>Продажа #{sale.id}</h1>
          <p className="muted">{sale.date} · {sale.marketplace.toUpperCase()} · {sale.product_name} · {statusLabel(sale.status)}</p>
        </div>
      </div>
      {sale.status === "returned" && <Notice>Возврат исключён из выручки, COGS и расходов; товар возвращён в партии.</Notice>}
      <div className="kpi-grid kpi-grid-small">
        <article className="kpi-card"><span>Выручка</span><strong>{money(sale.revenue)}</strong></article>
        <article className="kpi-card"><span>FIFO</span><strong>{money(sale.cogs)}</strong></article>
        <article className="kpi-card"><span>Расходы</span><strong>{money(sale.expenses)}</strong></article>
        <article className="kpi-card"><span>Прибыль / маржа</span><strong>{money(sale.profit)}</strong><small>{percent(sale.margin)}</small></article>
      </div>
      <Section number="01" title="FIFO-распределение">
        <div className="table-wrap">
          <table>
            <thead><tr><th>Партия</th><th>Дата партии</th><th className="number">Кол-во</th><th className="number">Цена</th><th className="number">Стоимость</th></tr></thead>
            <tbody>
              {sale.allocations.map((item) => (
                <tr key={item.purchase_id}>
                  <td>#{item.purchase_id}</td><td>{item.purchase_date}</td><td className="number">{item.qty}</td>
                  <td className="number">{money(item.cost_per_unit)}</td><td className="number">{money(item.cost)}</td>
                </tr>
              ))}
              {sale.allocations.length === 0 && <tr><td colSpan={5} className="muted">Аллокаций нет.</td></tr>}
            </tbody>
          </table>
        </div>
      </Section>
      <Section number="02" title="Расходы продажи">
        <form className="inline-form" onSubmit={saveExpenses}>
          <label>Комиссия<input inputMode="decimal" value={commission} onChange={(e) => setCommission(e.target.value)} required /></label>
          <label>Логистика<input inputMode="decimal" value={logistics} onChange={(e) => setLogistics(e.target.value)} required /></label>
          <label>Реклама<input inputMode="decimal" value={advertising} onChange={(e) => setAdvertising(e.target.value)} required /></label>
          <button className="button" type="submit">Пересчитать</button>
        </form>
        {formError && <div className="field-error" role="alert">{formError}</div>}
        {notice && <Notice>{notice}</Notice>}
        <p className="formula">Прибыль = выручка − FIFO − комиссия − логистика − реклама</p>
      </Section>
    </div>
  );
}
