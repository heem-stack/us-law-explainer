/** A link that leaves the site. Renders plain text if the address isn't a web address. */
export function ExternalLink({ href, children }: { href: string; children: React.ReactNode }) {
  if (!/^https?:\/\//i.test(href)) return <>{children}</>;
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="font-medium text-accent-600 underline underline-offset-2"
    >
      {children}
    </a>
  );
}
