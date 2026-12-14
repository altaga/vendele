/** Identidad de esta demo: símbolo e ilustración propios. */
export function Logo() {
  return (
    <svg viewBox="0 0 64 64" aria-hidden="true">
      <rect width="64" height="64" rx="18" fill="var(--surface)" />
      <g transform="rotate(45 32 32)">
        <path fill="var(--brand)" d="M20 21l9.5-10a3.5 3.5 0 0 1 5 0L44 21v29a5 5 0 0 1-5 5H25a5 5 0 0 1-5-5z" />
        <circle cx="32" cy="21.5" r="4" fill="var(--surface)" />
        <rect x="23.5" y="32" width="7.5" height="7.5" rx="2.5" fill="var(--surface)" />
        <rect x="33" y="32" width="7.5" height="7.5" rx="2.5" fill="var(--surface)" />
        <rect x="23.5" y="41.5" width="7.5" height="7.5" rx="2.5" fill="var(--surface)" />
        <rect x="33" y="41.5" width="7.5" height="7.5" rx="2.5" fill="var(--spark)" />
      </g>
    </svg>
  );
}

export function Art() {
  return (
    <svg viewBox="0 0 160 120" className="art" aria-hidden="true">
      <ellipse cx="80" cy="110" rx="50" ry="6" fill="var(--text)" opacity="0.14" />
      <g transform="rotate(28 80 60)">
        <path d="M80 18C70 2 96-4 98 10" fill="none" stroke="var(--text)" strokeWidth="3" strokeLinecap="round" />
        <path d="M50 38l26-24a6 6 0 0 1 8 0l26 24v58a9 9 0 0 1-9 9H59a9 9 0 0 1-9-9z" fill="var(--surface)" stroke="var(--text)" strokeWidth="3" strokeLinejoin="round" />
        <circle cx="80" cy="35" r="7" fill="var(--brand)" stroke="var(--text)" strokeWidth="3" />
        <g fill="var(--surface)" stroke="var(--text)" strokeWidth="5">
          <rect x="60" y="53" width="16" height="16" rx="3" />
          <rect x="85" y="53" width="16" height="16" rx="3" />
          <rect x="60" y="78" width="16" height="16" rx="3" />
        </g>
        <rect x="83" y="76" width="20" height="20" rx="5" fill="var(--spark)" stroke="var(--text)" strokeWidth="3" />
      </g>
      <path d="M22 46l10 4M28 26l7 8M140 66l-10 3" stroke="var(--surface)" strokeWidth="5" strokeLinecap="round" />
    </svg>
  );
}

export function Hero({ title }: { title: string }) {
  return (
    <header className="hero">
      <div className="wrap hero-grid">
        <p className="brand">
          <Logo />
          <span>
            CoDi Gateway<small>para Shopify</small>
          </span>
        </p>
        <h1>{title}</h1>
        <Art />
      </div>
    </header>
  );
}
