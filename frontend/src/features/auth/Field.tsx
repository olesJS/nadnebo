import type { InputHTMLAttributes } from "react";
import styles from "./AuthForm.module.css";

type Props = InputHTMLAttributes<HTMLInputElement> & { label: string; error?: string; name: string };

export function Field({ label, error, name, ...input }: Props) {
  const errorId = `${name}-error`;
  return (
    <label className={styles.field}>
      <span className={styles.fieldLabel}>{label}</span>
      <input
        {...input}
        name={name}
        className={styles.input}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
      />
      {error && (
        <span id={errorId} className={styles.fieldError}>
          {error}
        </span>
      )}
    </label>
  );
}
