import { NavLink } from "react-router";
import styles from "./Logo.module.css";

/** The mark of `public/favicon.svg` without its background square (the view box is cropped
 * to the drawing, so it matches the capitals at 18 px): the orbit takes the text
 * colour (`currentColor`), the satellite the accent, so the night theme turns both red. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="4 4 24 24" aria-hidden="true" focusable="false">
      <ellipse
        cx="16"
        cy="16"
        rx="11"
        ry="5"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        transform="rotate(-30 16 16)"
      />
      <circle cx="24.5" cy="10.5" r="2.5" fill="var(--accent)" />
    </svg>
  );
}

/** Mark and name, one link to the home page; the name is the accessible text. */
export function Logo({ className }: { className?: string }) {
  return (
    <NavLink to="/" className={[styles.logo, className].filter(Boolean).join(" ")}>
      <LogoMark className={styles.mark} />
      НАДНЕБО
    </NavLink>
  );
}
