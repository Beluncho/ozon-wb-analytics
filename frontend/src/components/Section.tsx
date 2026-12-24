import { ReactNode } from "react";

export function Section({
  number,
  title,
  children,
  aside,
  id
}: {
  number?: string;
  title: string;
  children: ReactNode;
  aside?: ReactNode;
  id?: string;
}) {
  return (
    <section className="section" id={id}>
      <div className="section-heading">
        <h2>
          {number && <span className="section-number">{number}</span>}
          {title}
        </h2>
        {aside}
      </div>
      {children}
    </section>
  );
}
