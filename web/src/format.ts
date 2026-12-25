/** Works on text only, so large amounts are never rounded. */
export function amount(value: string | null): string {
  if (!value) return "";
  const [whole = "", paise = ""] = value.replace("-", "").split(".");
  const tail = whole.slice(-3);
  const head = whole.slice(0, -3).replace(/\B(?=(\d{2})+$)/g, ",");
  return (value.startsWith("-") ? "-" : "") + (head ? `${head},` : "") + tail + (paise ? `.${paise}` : "");
}

export function plainNumber(value: string | null): string {
  if (!value) return "";
  return value.includes(".") ? value.replace(/\.?0+$/, "") : value;
}

export function day(value: string | null): string {
  return value ? value.split("-").reverse().join("-") : "";
}
