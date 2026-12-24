import { FormEvent, useState } from "react";

export function PeriodFilter({
  from,
  to,
  onChange
}: {
  from: string;
  to: string;
  onChange: (from: string, to: string) => void;
}) {
  const [draftFrom, setDraftFrom] = useState(from);
  const [draftTo, setDraftTo] = useState(to);

  function submit(event: FormEvent) {
    event.preventDefault();
    onChange(draftFrom, draftTo);
  }

  return (
    <form className="period-filter" onSubmit={submit}>
      <label>
        Период с
        <input type="date" value={draftFrom} onChange={(e) => setDraftFrom(e.target.value)} />
      </label>
      <label>
        по
        <input type="date" value={draftTo} onChange={(e) => setDraftTo(e.target.value)} />
      </label>
      <button className="button" type="submit">
        Применить
      </button>
    </form>
  );
}
