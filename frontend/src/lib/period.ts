export function meanAvailable(values: Array<number | null | undefined>): number | null {
  const measured = values.filter((value): value is number => value != null && Number.isFinite(value));
  return measured.length ? measured.reduce((sum, value) => sum + value, 0) / measured.length : null;
}

export function periodDelta(
  current: number | null,
  previous: number | null,
  unit: string,
  digits = 1,
): string {
  if (current == null || previous == null) return "Comparaison indisponible";
  const difference = current - previous;
  const sign = difference > 0 ? "+" : "";
  return `Δ ${sign}${difference.toFixed(digits)} ${unit} vs période précédente`;
}
