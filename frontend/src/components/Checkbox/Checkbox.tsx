import type { ComponentProps, ReactNode } from "react";
import styles from "./Checkbox.module.css";

type Props = Omit<ComponentProps<"input">, "type"> & {
  /** Visible text; the whole label toggles the box. Without it, pass `aria-label` (table cells). */
  label?: ReactNode;
  /** Extra class for the wrapping `<label>`. */
  labelClassName?: string;
};

/** The one checkbox of the app (DESIGN.md): a native input restyled with tokens, so forms,
 * react-hook-form (`ref` from `register`), keyboard and screen readers work as usual. */
export function Checkbox({ label, labelClassName, className, ...input }: Props) {
  const box = <input type="checkbox" className={[styles.box, className].filter(Boolean).join(" ")} {...input} />;
  if (label === undefined) return box;
  return (
    <label className={[styles.label, labelClassName].filter(Boolean).join(" ")}>
      {box}
      <span>{label}</span>
    </label>
  );
}
