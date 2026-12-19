/** Share of the requirement used by the worst case, 0..1 (can exceed 1 if the requirement is broken). */
export function requirementShare(max: number, requirement: number): number {
  return requirement > 0 ? max / requirement : 0;
}

/** Two significant digits, no scientific notation below 1e-6 grouping surprises: 0,0117 · 2,8·10⁻⁹. */
export function formatError(value: number): string {
  if (value === 0) return "0";
  const abs = Math.abs(value);
  if (abs >= 1e-3) {
    return new Intl.NumberFormat("uk-UA", { maximumSignificantDigits: 3 }).format(value);
  }
  const exp = Math.floor(Math.log10(abs));
  const mantissa = new Intl.NumberFormat("uk-UA", { maximumSignificantDigits: 2 }).format(value / 10 ** exp);
  const sup = String(exp)
    .split("")
    .map((c) => ({ "-": "⁻", "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹" })[c] ?? c)
    .join("");
  return `${mantissa}·10${sup}`;
}
