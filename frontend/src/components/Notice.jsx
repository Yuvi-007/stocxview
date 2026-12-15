export default function Notice({ children, action }) {
  return (
    <div className="rounded-xl border border-dashed border-line px-5 py-8 text-sm text-ink-soft">
      <p>{children}</p>
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
}
