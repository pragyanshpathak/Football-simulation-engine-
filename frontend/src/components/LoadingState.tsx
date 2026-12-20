export function LoadingState({ rows = 4 }: { rows?: number }) {
  return (
    <div aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="skeleton" style={{ height: 18, marginBottom: 10, width: `${92 - i * 7}%` }} />
      ))}
    </div>
  );
}
