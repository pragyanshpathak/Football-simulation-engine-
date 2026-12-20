import { Construction } from "lucide-react";
import { Card } from "./Card";
import { PageHeader } from "./PageHeader";

export function PlaceholderPage({
  title,
  subtitle,
  phase,
  description,
  features,
}: {
  title: string;
  subtitle: string;
  phase: string;
  description: string;
  features: string[];
}) {
  return (
    <>
      <PageHeader title={title} subtitle={subtitle} />
      <Card>
        <span className="phase-pill">{phase}</span>
        <div className="state-box" style={{ textAlign: "left", padding: "22px 4px 4px" }}>
          <Construction size={26} style={{ color: "var(--accent)" }} />
          <h3 style={{ textAlign: "left" }}>Coming in {phase}</h3>
          <p style={{ textAlign: "left", margin: "0 0 4px" }}>{description}</p>
          <ul className="feature-list" style={{ textAlign: "left" }}>
            {features.map((f) => (
              <li key={f}>{f}</li>
            ))}
          </ul>
        </div>
      </Card>
    </>
  );
}
