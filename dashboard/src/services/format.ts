export const levelLabel: Record<string, string> = { critical: "Critical", high: "High", review_required: "Review Required", no_known_match: "No Known Match" };
export const levelMark: Record<string, string> = { critical: "!!! ", high: "!! ", review_required: "? ", no_known_match: "i " };
export function fmtDate(s?: string | null) { return s ? new Date(s).toLocaleString() : "-"; }
export function pagesFor(total: number, size: number) { return Math.max(1, Math.ceil(total / size)); }
