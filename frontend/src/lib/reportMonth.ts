// The years the report API accepts (backend `services/reports.py`: MIN_YEAR, MAX_YEAR).
export const MIN_REPORT_MONTH = "2000-01";
export const MAX_REPORT_MONTH = "2100-12";

/** "YYYY-MM" strings compare in calendar order; a 5-digit year never matches the pattern. */
export function isReportMonth(month: string): boolean {
  return /^\d{4}-(0[1-9]|1[0-2])$/.test(month) && month >= MIN_REPORT_MONTH && month <= MAX_REPORT_MONTH;
}
