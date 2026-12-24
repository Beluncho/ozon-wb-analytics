import { useEffect, useState } from "react";
import { ApiError, api } from "../api";
import { Section } from "../components/Section";
import { EmptyState, ErrorState, Loading, Notice } from "../components/States";
import { dateTime } from "../format";
import { SyncStatus } from "../types";

export function SyncStatusPage() {
  const [status, setStatus] = useState<SyncStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [source, setSource] = useState("all");
  const [importing, setImporting] = useState(false);
  const [notice, setNotice] = useState("");
  const [importError, setImportError] = useState("");

  function load() {
    setLoading(true);
    setError("");
    api<SyncStatus>("/sync/status")
      .then(setStatus)
      .catch((reason) => setError(reason.message || "Не удалось загрузить статус синхронизации"))
      .finally(() => setLoading(false));
  }

  useEffect(load, []);

  async function runImport() {
    setImporting(true);
    setNotice("");
    setImportError("");
    try {
      const result = await api<{ runs: Array<{ rows_received: number; rows_upserted: number }> }>("/import", {
        method: "POST",
        body: JSON.stringify({ source })
      });
      const received = result.runs.reduce((sum, item) => sum + item.rows_received, 0);
      const upserted = result.runs.reduce((sum, item) => sum + item.rows_upserted, 0);
      setNotice(`Импорт завершён: получено ${received}, обновлено ${upserted}.`);
      load();
    } catch (reason) {
      setImportError(reason instanceof ApiError ? reason.message : "Импорт завершился ошибкой");
      load();
    } finally {
      setImporting(false);
    }
  }

  if (loading && !status) return <Loading />;
  if (error && !status) return <ErrorState message={error} onRetry={load} />;
  if (!status) return null;
  const lastRun = status.last_runs[0];

  return (
    <div>
      <div className="page-heading">
        <div><p className="eyebrow">Оператор</p><h1>Статус синхронизации</h1></div>
        <div className="import-controls">
          <label>Источник<select value={source} onChange={(e) => setSource(e.target.value)}>
            <option value="all">Все источники</option><option value="ozon">Ozon</option><option value="wb">Wildberries</option>
          </select></label>
          <button className="button" onClick={runImport} disabled={importing}>{importing ? "Импорт…" : "Запустить импорт"}</button>
        </div>
      </div>
      {notice && <Notice>{notice}</Notice>}
      {importError && <div className="field-error" role="alert">{importError}</div>}

      <Section number="01" title="Последний импорт">
        {lastRun ? (
          <div className="summary-strip">
            <div><span>Источник</span><strong>{lastRun.source.toUpperCase()}</strong></div>
            <div><span>Статус</span><strong className={lastRun.status === "success" ? "positive" : "negative"}>{lastRun.status}</strong></div>
            <div><span>Завершён</span><strong>{dateTime(lastRun.finished_at)}</strong></div>
            <div><span>Получено / обновлено</span><strong>{lastRun.rows_received} / {lastRun.rows_upserted}</strong></div>
            <div><span>Проблемы</span><strong>{lastRun.rows_unrecognized + lastRun.rows_discrepancies}</strong></div>
          </div>
        ) : <EmptyState>Импорт ещё не запускался. Нажмите «Запустить импорт».</EmptyState>}
      </Section>

      <Section number="02" title="Водяные знаки">
        <div className="table-wrap"><table>
          <thead><tr><th>Источник</th><th>Набор</th><th>Последний успех</th><th className="number">Overlap, дней</th></tr></thead>
          <tbody>{status.watermarks.map((item) => (
            <tr key={`${item.source}-${item.dataset}`}><td>{item.source}</td><td>{item.dataset}</td><td>{dateTime(item.last_success_at)}</td><td className="number">{item.overlap_days}</td></tr>
          ))}</tbody>
        </table></div>
      </Section>

      <Section number="03" title="Нераспознанные SKU">
        {status.unrecognized_skus.length === 0 ? <EmptyState>Все внешние SKU сопоставлены.</EmptyState> : (
          <div className="table-wrap"><table>
            <thead><tr><th>Источник</th><th>Внешний SKU</th><th>Последнее обнаружение</th><th>Payload</th></tr></thead>
            <tbody>{status.unrecognized_skus.map((item) => (
              <tr key={`${item.source}-${item.external_sku}`}>
                <td>{item.source}</td><td>{item.external_sku}</td><td>{dateTime(item.last_seen_at)}</td>
                <td><details><summary>Открыть</summary><pre>{item.raw_payload}</pre></details></td>
              </tr>
            ))}</tbody>
          </table></div>
        )}
      </Section>

      <Section number="04" title="Расхождения">
        {status.discrepancies.length === 0 ? <EmptyState>Расхождений нет.</EmptyState> : (
          <div className="table-wrap"><table>
            <thead><tr><th>Источник</th><th>Внешний ID</th><th>Поле</th><th>Ожидалось</th><th>Факт</th><th>Статус</th></tr></thead>
            <tbody>{status.discrepancies.map((item) => (
              <tr key={item.id}>
                <td>{item.source}</td><td>{item.external_id || "—"}</td><td>{item.field}</td>
                <td className="wrap-cell">{item.expected_value}</td><td className="wrap-cell">{item.actual_value}</td>
                <td>{item.resolved ? "Закрыто" : "Открыто"}</td>
              </tr>
            ))}</tbody>
          </table></div>
        )}
      </Section>
    </div>
  );
}
