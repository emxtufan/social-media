import { QueryClient, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
export type Space = { id: string; name: string; role: string };
export type Me = {
  id: string;
  name: string;
  email: string;
  workspace: string;
  workspaces: Space[];
  role: string;
  csrf: string;
  linkedin: boolean;
  instagram?: boolean;
  instagram_notice?: string | null;
  instagram_callback?: string | null;
  linkedin_notice?: string | null;
  linkedin_callback?: string | null;
  local_setup?: boolean;
  org_notice?: string | null;
  org: boolean;
  timezone: string;
  model: string | null;
  hooks: boolean;
};
export type Platform = "linkedin" | "instagram";
export type Account = {
  id: string;
  provider: Platform;
  name: string;
  photo: string;
  active: boolean;
  scope: string;
  org: boolean;
  connected: string;
  expires: string;
};
export type Media = {
  id: string;
  kind: string;
  url: string;
  name: string;
  mime?: string;
};
export type Post = {
  id: string;
  platform: Platform;
  body: string;
  media: Media[];
  status: string;
  revision: number;
  account: string | null;
  updated: string;
  scheduled: string;
  published: string;
  error: string;
  generated: boolean;
  url: string;
  urn: string;
};
export const statuses: Record<string, string> = {
  DRAFT: "Draft",
  SCHEDULED: "Programată",
  PROCESSING: "În curs",
  PUBLISHED: "Publicată",
  CANCELLED: "Anulată",
  REQUIRES_RECONNECTION: "Reconectare",
  FAILED: "Eșuată",
  UNKNOWN_RESULT: "Rezultat incert",
};
export const editable = (p: Post) =>
  !["PUBLISHED", "PROCESSING", "UNKNOWN_RESULT"].includes(p.status);
export const query = new QueryClient({
  defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
});
export let me: Me;
export function identify(value: Me) {
  me = value;
}
export function nav(path: string) {
  location.hash = "/" + path;
}
export function toast(message: string, bad = false) {
  window.dispatchEvent(new CustomEvent("esa", { detail: { message, bad } }));
}
let leaving = false;
export async function api<T = any>(
  path: string,
  method = "GET",
  data?: any,
): Promise<T> {
  const headers: Record<string, string> = { "X-ESA": "1" };
  if (me) {
    headers["X-CSRF-Token"] = me.csrf;
    headers["X-Workspace"] = me.workspace;
  }
  const form = data instanceof FormData;
  if (!form && data !== undefined) headers["Content-Type"] = "application/json";
  const res = await fetch("/api" + path, {
    method,
    headers,
    body: form ? data : JSON.stringify(data),
  });
  if (res.status === 401 && me) {
    location.reload();
    throw new Error("Sesiune expirată");
  }
  const payload = await res.json().catch(() => null);
  if (!res.ok)
    throw Object.assign(
      new Error(payload?.detail || "Cererea nu a putut fi procesată."),
      { status: res.status },
    );
  if (path === "/auth/logout" || path.startsWith("/workspaces")) leaving = true;
  return payload;
}
export function useList<T>(path: string, enabled = true, interval?: number) {
  return useQuery<T>({
    queryKey: [path],
    queryFn: () => api<T>(path),
    enabled,
    refetchInterval: interval,
  });
}
export function refresh() {
  return query.invalidateQueries({ predicate: (q) => q.queryKey[0] != "/me" });
}
export async function action(fn: () => Promise<unknown>, message?: string) {
  try {
    await fn();
    if (message) toast(message);
    if (!leaving) await refresh();
    return true;
  } catch (e) {
    toast((e as Error).message, true);
    return false;
  }
}
export const admin = () => ["Admin", "Owner"].includes(me.role);
export const canEdit = () => me.role !== "Viewer";
export function useRoute() {
  const [path, set] = useState(location.hash);
  useEffect(() => {
    const on = () => {
      set(location.hash);
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return path.replace(/^#\/?/, "").split("?")[0].split("/");
}
export function date(
  t: string | Date | number,
  opts: Intl.DateTimeFormatOptions = {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  },
) {
  return t
    ? new Intl.DateTimeFormat("ro-RO", {
        ...opts,
        timeZone: me?.timezone || "Europe/Bucharest",
      }).format(new Date(t))
    : "—";
}
export function local(t: string | Date | number) {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-GB", {
      timeZone: me.timezone,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
    })
      .formatToParts(new Date(t))
      .map((x) => [x.type, x.value]),
  );
  return (
    parts.year +
    "-" +
    parts.month +
    "-" +
    parts.day +
    "T" +
    parts.hour +
    ":" +
    parts.minute
  );
}
export function utc(t: string) {
  const wanted = Date.parse(t + "Z");
  if (!Number.isFinite(wanted)) throw Error("Alege data și ora.");
  let ts = wanted;
  for (let i = 0; i < 3; i++) ts += wanted - Date.parse(local(ts) + "Z");
  if (local(ts) !== t) throw Error("Ora aleasă nu există în acest fus orar.");
  return new Date(ts).toISOString();
}
export const initials = (name: string) =>
  name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((x) => x[0])
    .join("")
    .toUpperCase();
export const wk = ["Lu", "Ma", "Mi", "Jo", "Vi", "Sâ", "Du"];
