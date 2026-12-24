import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, api } from "../api";
import { Section } from "../components/Section";
import { EmptyState, ErrorState, Loading } from "../components/States";
import { dateTime } from "../format";

interface Run {
  id: number;
  source: string;
  dataset: string;
  started_at: string;
  finished_at: string | null;
  status: string;
  rows_received: number;
  rows_upserted: number;
  rows_unrecognized: number;
  rows_discrepancies: number;
  error_message: string | null;
}

export function HealthPage() {
  const [health, setHealth] = useState<Record<string, string> | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Record<string, string>>("/health")
      .then(setHealth)
      .catch((reason) => setError(reason.message || "Healthcheck недоступен"));
  }, []);
  if (error) return <ErrorState message={error} />;
  if (!health) return <Loading />;
  return (
    <div>
      <div className="page-heading"><div><p className="eyebrow">Admin</p><h1>Health</h1></div></div>
      <div className="kpi-grid kpi-grid-small">
        <article className="kpi-card"><span>Приложение</span><strong className="positive">{health.status}</strong></article>
        <article className="kpi-card"><span>База данных</span><strong className="positive">{health.database}</strong></article>
        <article className="kpi-card"><span>Схема</span><strong>{health.schema}</strong></article>
      </div>
    </div>
  );
}

export function SyncLogPage() {
  const [rows, setRows] = useState<Run[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [source, setSource] = useState("");
  const [status, setStatus] = useState("");
  useEffect(() => {
    api<Run[]>("/sync/logs?limit=200")
      .then(setRows)
      .catch((reason) => setError(reason.message || "Не удалось загрузить журнал"))
      .finally(() => setLoading(false));
  }, []);
  if (loading) return <Loading />;
  if (error) return <ErrorState message={error} />;
  const filtered = rows.filter((row) => (!source || row.source === source) && (!status || row.status === status));
  return (
    <div>
      <div className="page-heading">
        <div><p className="eyebrow">Admin</p><h1>SyncLog</h1></div>
        <div className="import-controls">
          <label>Источник<select value={source} onChange={(e) => setSource(e.target.value)}><option value="">Все</option><option value="ozon">Ozon</option><option value="wb">Wildberries</option></select></label>
          <label>Статус<select value={status} onChange={(e) => setStatus(e.target.value)}><option value="">Все</option><option value="success">success</option><option value="failed">failed</option></select></label>
        </div>
      </div>
      <Section title="Запуски импорта">
        {filtered.length === 0 ? <EmptyState>Запусков по фильтру нет.</EmptyState> : (
          <div className="table-wrap"><table>
            <thead><tr><th>Источник</th><th>Набор</th><th>Начало</th><th>Окончание</th><th>Статус</th><th className="number">Получено</th><th className="number">Обновлено</th><th>Ошибка</th></tr></thead>
            <tbody>{filtered.map((run) => (
              <tr key={run.id}><td>{run.source}</td><td>{run.dataset}</td><td>{dateTime(run.started_at)}</td><td>{dateTime(run.finished_at)}</td><td>{run.status}</td><td className="number">{run.rows_received}</td><td className="number">{run.rows_upserted}</td><td>{run.error_message || "—"}</td></tr>
            ))}</tbody>
          </table></div>
        )}
      </Section>
    </div>
  );
}

interface Quality {
  unrecognized_count: number;
  open_discrepancies: number;
  resolved_discrepancies: number;
  watermarks: Array<{ source: string; dataset: string; last_success_at: string; overlap_days: number }>;
  issues: Array<Record<string, unknown>>;
}

export function DataQualityPage() {
  const [quality, setQuality] = useState<Quality | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Quality>("/data-quality")
      .then(setQuality)
      .catch((reason) => setError(reason.message || "Не удалось загрузить качество данных"));
  }, []);
  if (error) return <ErrorState message={error} />;
  if (!quality) return <Loading />;
  return (
    <div>
      <div className="page-heading"><div><p className="eyebrow">Admin</p><h1>Качество данных</h1></div></div>
      <div className="kpi-grid kpi-grid-small">
        <article className="kpi-card"><span>Нераспознанные SKU</span><strong>{quality.unrecognized_count}</strong></article>
        <article className="kpi-card"><span>Открытые расхождения</span><strong>{quality.open_discrepancies}</strong></article>
        <article className="kpi-card"><span>Закрытые расхождения</span><strong>{quality.resolved_discrepancies}</strong></article>
      </div>
      <Section title="Проблемы" aside={<Link to="/sync">Открыть SyncStatus</Link>}>
        {quality.issues.length === 0 ? <EmptyState>Проблем качества данных нет.</EmptyState> : (
          <div className="issue-list">{quality.issues.map((issue, index) => (
            <pre key={index}>{JSON.stringify(issue, null, 2)}</pre>
          ))}</div>
        )}
      </Section>
    </div>
  );
}
