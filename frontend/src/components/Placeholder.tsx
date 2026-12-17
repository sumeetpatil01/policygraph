// Honest placeholder for UI sections implemented in later phases.
export function Placeholder({ title, description }: { title: string; description: string }) {
  return (
    <div className="card">
      <h3>{title}</h3>
      <p className="muted">{description}</p>
      <p className="muted small">Not implemented yet — planned for a later phase.</p>
    </div>
  );
}
