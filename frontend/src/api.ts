import Constants from "expo-constants";

import { storage } from "@/src/utils/storage";
import type { AppearanceAnalysis, FashionRecommendation, Fitness, Profile, Session, TryOnConfig, TryOnJob, User, WeightLog } from "@/src/types";

const configuredUrl = Constants.expoConfig?.extra?.EXPO_PUBLIC_BACKEND_URL || process.env.EXPO_PUBLIC_BACKEND_URL;
export const BACKEND_URL: string = configuredUrl || "";
const API_BASE = `${BACKEND_URL}/api`;
export const TOKEN_KEY = "vybe_auth_token";

/** Backend returns relative, token-signed media paths; prefix them with the configured backend URL. */
export function mediaUrl(path: string | null | undefined): string | null {
  if (!path) return null;
  return path.startsWith("http") ? path : `${BACKEND_URL}${path}`;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = await storage.secureGet(TOKEN_KEY, null);
  const headers = new Headers(options.headers || {});
  headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || "Something went wrong. Please try again.");
  return payload as T;
}

async function upload<T>(path: string, form: FormData): Promise<T> {
  const token = await storage.secureGet(TOKEN_KEY, null);
  const headers = new Headers();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`${API_BASE}${path}`, { method: "POST", body: form, headers });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof payload.detail === "string" ? payload.detail : "Upload failed. Please check your files and try again.");
  return payload as T;
}

async function storeSession(session: Session): Promise<Session> {
  await storage.secureSet(TOKEN_KEY, session.token);
  return session;
}

export const api = {
  register: async (body: { email: string; password: string; name: string }) => storeSession(await request<Session>("/auth/register", { method: "POST", body: JSON.stringify(body) })),
  login: async (body: { email: string; password: string }) => storeSession(await request<Session>("/auth/login", { method: "POST", body: JSON.stringify(body) })),
  demo: async () => storeSession(await request<Session>("/auth/demo", { method: "POST", body: "{}" })),
  me: () => request<{ user: User; profile: Profile | null }>("/me"),
  updateProfile: (body: Profile) => request<{ profile: Profile; fitness: Fitness }>("/profile", { method: "PUT", body: JSON.stringify(body) }),
  fitness: () => request<{ fitness: Fitness; profile: Profile | null }>("/fitness"),
  addWeight: (body: { weight_kg: number; logged_date?: string }) => request<WeightLog>("/weight-logs", { method: "POST", body: JSON.stringify(body) }),
  weightLogs: () => request<WeightLog[]>("/weight-logs"),
  analyzeAppearance: (image_base64?: string) => request<AppearanceAnalysis>("/appearance/analyze", { method: "POST", body: JSON.stringify({ image_base64 }) }),
  hairstyle: (preference: string) => request<{ mode: string; suggestion: string; preference: string; result: string; explanation: string }>("/hairstyle", { method: "POST", body: JSON.stringify({ preference }) }),
  fashion: (body: { styles: string[]; style_note: string; occasion: string }) => request<FashionRecommendation>("/fashion/recommend", { method: "POST", body: JSON.stringify(body) }),
  latestAppearance: () => request<AppearanceAnalysis | null>("/appearance/latest"),
  latestFashion: () => request<FashionRecommendation | null>("/fashion/latest"),
  tryonConfig: () => request<TryOnConfig>("/tryon/config"),
  tryonCreate: (form: FormData) => upload<TryOnJob>("/tryon", form),
  tryonStatus: (id: string) => request<TryOnJob>(`/tryon/${id}`),
  tryonSave: (id: string) => request<TryOnJob>(`/tryon/${id}/save`, { method: "POST", body: "{}" }),
  tryonLooks: () => request<TryOnJob[]>("/tryon/looks"),
  logout: () => storage.secureRemove(TOKEN_KEY),
};