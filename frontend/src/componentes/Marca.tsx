/** Isotipo de Rumbo: una flecha de rumbo con el punto de acento. Decorativo: el nombre va como texto. */
export function Marca({ tamano = 28 }: { tamano?: number }) {
  return (
    <svg width={tamano} height={tamano} viewBox="0 0 32 32" aria-hidden="true" focusable="false">
      <rect width="32" height="32" rx="8" fill="var(--brand)" />
      <path d="M16 6l7 14-7-3-7 3z" fill="var(--on-brand)" />
      <circle cx="16" cy="24" r="2" fill="var(--accent)" />
    </svg>
  );
}
