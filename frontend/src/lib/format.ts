import type { NumberText } from "../types/models";

const BST_FORMAT = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Dhaka",
  year: "numeric",
  month: "short",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hour12: false,
});

const BST_SHORT = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Dhaka",
  month: "short",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

export function formatBst(iso: string | null | undefined): string {
  if (!iso) return "Unavailable";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return `${BST_FORMAT.format(date)} BST`;
}

export function formatBstShort(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return `${BST_SHORT.format(date)} BST`;
}

export function formatRelativeAge(isoOrSeconds: string | number | null | undefined): string {
  if (isoOrSeconds === null || isoOrSeconds === undefined) return "Unknown";
  let seconds: number;
  if (typeof isoOrSeconds === "number") {
    seconds = Math.max(0, Math.round(isoOrSeconds));
  } else {
    const date = new Date(isoOrSeconds);
    if (Number.isNaN(date.getTime())) return isoOrSeconds;
    seconds = Math.max(0, Math.round((Date.now() - date.getTime()) / 1000));
  }
  if (seconds < 60) return `${seconds}s ago`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ${seconds % 60}s ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m ago`;
  return `${Math.floor(seconds / 86400)}d ago`;
}

export function shortId(id: string | null | undefined, keep = 14): string {
  if (!id) return "—";
  if (id.length <= keep + 4) return id;
  return `${id.slice(0, keep)}…${id.slice(-4)}`;
}

export function formatPct(value: NumberText | number | undefined, decimals = 2): string {
  if (value === null || value === undefined || value === "") return "Unavailable";
  const num = typeof value === "number" ? value : Number(value);
  if (Number.isNaN(num)) return "Unavailable";
  return `${(num * 100).toFixed(decimals)}%`;
}

export function formatBurn(value: NumberText | number | undefined): string {
  if (value === null || value === undefined || value === "") return "Unavailable";
  const num = typeof value === "number" ? value : Number(value);
  if (Number.isNaN(num)) return "Unavailable";
  return `${num.toFixed(2)}x`;
}

export function formatMs(value: NumberText | number | undefined): string {
  if (value === null || value === undefined || value === "") return "—";
  const num = typeof value === "number" ? value : Number(value);
  if (Number.isNaN(num)) return "—";
  return `${Math.round(num)} ms`;
}

export function formatHumanLabel(value: string | null | undefined): string {
  if (!value) return "—";
  return value.replaceAll("_", " ");
}
