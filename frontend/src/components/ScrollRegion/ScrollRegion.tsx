import type { ReactNode } from "react";

type Props = { className?: string; label: string; children: ReactNode };

/** Horizontally scrolling box (wide tables on a phone); focusable so the keyboard can scroll it. */
export function ScrollRegion({ className, label, children }: Props) {
  return (
    <div className={className} role="region" aria-label={label} tabIndex={0}>
      {children}
    </div>
  );
}
