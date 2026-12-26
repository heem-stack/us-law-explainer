/** A heading and its introduction beside the content they introduce. */
export function Section({
  id,
  title,
  intro,
  children,
}: {
  id: string;
  title: string;
  intro?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section
      id={id}
      aria-labelledby={`${id}-heading`}
      className="grid scroll-mt-4 gap-x-12 gap-y-5 py-10 sm:py-12 lg:grid-cols-[1fr_3fr]"
    >
      <div>
        <h2 id={`${id}-heading`} className="title-section">
          {title}
        </h2>
        {intro && <p className="mt-2 max-w-[60ch]">{intro}</p>}
      </div>
      <div>{children}</div>
    </section>
  );
}
