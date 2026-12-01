export const CATEGORY_ORDER = [
  "Plastic bottles",
  "Polyethylene carrier bags",
  "Food & snack wrappers",
  "Straws & micro-cutlery",
  "Expanded polystyrene (EPS)",
  "Fishing nets",
  "Other plastics",
];
export const CATEGORY_COLORS = [
  "#00BFA5",
  "#FFB000",
  "#586CCB",
  "#22A99A",
  "#FF7043",
  "#75A99A",
  "#9AA6B2",
];
export function canonicalCategory(name) {
  const x = String(name || "").toLowerCase();
  if (x.includes("cap") || x.includes("lid") || x.includes("cup"))
    return CATEGORY_ORDER[6];
  if (x.includes("bottle")) return CATEGORY_ORDER[0];
  if (x.includes("bag") || x.includes("polythene")) return CATEGORY_ORDER[1];
  if (x.includes("wrapper") || x.includes("packaging"))
    return CATEGORY_ORDER[2];
  if (x.includes("straw") || x.includes("cutlery")) return CATEGORY_ORDER[3];
  if (x.includes("eps") || x.includes("styro") || x.includes("foam"))
    return CATEGORY_ORDER[4];
  if (x.includes("net") || x.includes("fishing") || x.includes("line"))
    return CATEGORY_ORDER[5];
  return CATEGORY_ORDER[6];
}
export function countsFor(analyses) {
  const counts = Object.fromEntries(CATEGORY_ORDER.map((name) => [name, 0]));
  analyses.forEach((a) =>
    Object.entries(a.categoryCounts || {}).forEach(([name, count]) => {
      counts[canonicalCategory(name)] += Number(count) || 0;
    }),
  );
  return counts;
}
