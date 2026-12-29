export function Star({ filled }: { filled: boolean }) {
  return (
    <svg className={filled ? "star filled" : "star"} viewBox="0 0 24 24" aria-hidden="true">
      <path d="M12 2.8l2.8 6.1 6.6.8-4.9 4.5 1.3 6.6L12 17.5l-5.8 3.3 1.3-6.6L2.6 9.7l6.6-.8z" />
    </svg>
  );
}

/** A posting with one line marked. */
export function Logo() {
  return (
    <svg className="logo" viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" fill="var(--ink)" />
      <rect x="3" y="3" width="26" height="26" fill="var(--cream)" />
      <rect x="7" y="8" width="18" height="3" fill="var(--ink)" />
      <rect x="5" y="13" width="22" height="7" fill="var(--yellow)" />
      <rect x="7" y="15" width="14" height="3" fill="var(--red)" />
      <rect x="7" y="22" width="11" height="3" fill="var(--ink)" />
    </svg>
  );
}
