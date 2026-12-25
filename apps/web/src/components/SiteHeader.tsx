"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV_LINKS = [
  { href: "/search", label: "Search" },
  { href: "/#places", label: "Browse" },
  { href: "/coverage", label: "What we have" },
  { href: "/local-law", label: "Local law" },
];

export function SiteHeader() {
  const pathname = usePathname();

  return (
    <header className="on-navy bg-ink-900 text-white print:hidden">
      <div className="wrap flex flex-wrap items-center justify-between gap-x-8 pb-1 pt-3 sm:py-3">
        <Link href="/" className="py-1.5 font-serif text-[22px] font-semibold leading-[28px]">
          US Law Explainer
        </Link>
        <nav aria-label="Primary" className="-mx-2">
          <ul className="flex text-[15px] font-medium">
            {NAV_LINKS.map(({ href, label }) => {
              const isActive = pathname === href;
              return (
                <li key={href}>
                  <Link
                    href={href}
                    aria-current={isActive ? "page" : undefined}
                    className={`flex min-h-11 items-center px-2 underline-offset-[6px] hover:text-white hover:underline sm:px-3 ${
                      isActive ? "text-white underline decoration-2" : "text-on-navy"
                    }`}
                  >
                    {label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      </div>
    </header>
  );
}
