import Constants from "expo-constants";

import { storage } from "@/src/utils/storage";
import type {
  AppearanceAnalysis,
  DermatologistSearchResponse,
  FashionRecommendation,
  Fitness,
  FullProfileResponse,
  HairstyleLook,
  HomeSummary,
  PersonalizationSettings,
  Product,
  Profile,
  Session,
  SkincarePreferences,
  TryOnConfig,
  TryOnJob,
  User,
  WeightLog,
} from "@/src/types";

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
  homeSummary: () => request<HomeSummary>("/home/summary"),
  getProfile: () => request<FullProfileResponse>("/profile"),
  updateProfile: (body: Profile) => request<{ profile: Profile; full_profile?: any; fitness: Fitness }>("/profile", { method: "PUT", body: JSON.stringify(body) }),
  getPersonalization: () => request<PersonalizationSettings>("/profile/personalization"),
  updatePersonalization: (body: Partial<PersonalizationSettings["preferences"]> & { personalization_enabled?: boolean }) => request<{ personalization_enabled: boolean; profile: Profile }>("/profile/personalization", { method: "PUT", body: JSON.stringify(body) }),
  resetPersonalization: () => request<{ message: string; profile: Profile; full_profile: any }>("/profile/personalization", { method: "DELETE" }),
  fitness: () => request<{ fitness: Fitness; profile: Profile | null }>("/fitness"),
  getNutritionTargets: () => request<Fitness>("/fitness/nutrition-targets"),
  updateNutritionTargets: (body: { nutrition_target_mode?: string; custom_calorie_target?: number | null; custom_protein_g?: number | null; custom_carbs_g?: number | null; custom_fat_g?: number | null }) => request<Fitness>("/fitness/nutrition-targets", { method: "PUT", body: JSON.stringify(body) }),
  recalculateNutritionTargets: () => request<{ ai_recommended_targets: any; current_active_targets: any; nutrition_target_mode: string; message: string }>("/fitness/nutrition-targets/recalculate", { method: "POST", body: "{}" }),
  addWeight: (body: { weight_kg: number; logged_date?: string }) => request<WeightLog>("/weight-logs", { method: "POST", body: JSON.stringify(body) }),
  weightLogs: () => request<WeightLog[]>("/weight-logs"),

  // Skin & Face Intelligence
  analyzeAppearance: (image_base64?: string) => request<AppearanceAnalysis>("/appearance/analyze", { method: "POST", body: JSON.stringify({ image_base64 }) }),
  analyzeFace: (image_base64?: string) => request<AppearanceAnalysis>("/face/analyze", { method: "POST", body: JSON.stringify({ image_base64 }) }),
  getSkinProfile: () => request<AppearanceAnalysis>("/skin-profile"),
  updateSkinPreferences: (body: SkincarePreferences) => request<{ preferences: SkincarePreferences; recommended_products: Product[]; affiliate_disclosure?: string }>("/skin-profile/preferences", { method: "PUT", body: JSON.stringify(body) }),
  getProductRecommendations: () => request<{ recommendations: Product[]; count: number; affiliate_disclosure?: string }>("/products/recommendations"),
  getProductDetails: (id: string) => request<Product>(`/products/${id}`),
  getNearbyDermatologists: (params: { lat?: number; lng?: number; query?: string; radius_km?: number } = {}) => {
    const searchParams = new URLSearchParams();
    if (params.lat !== undefined && params.lat !== null) searchParams.set("lat", String(params.lat));
    if (params.lng !== undefined && params.lng !== null) searchParams.set("lng", String(params.lng));
    if (params.query) searchParams.set("query", params.query);
    if (params.radius_km !== undefined) searchParams.set("radius_km", String(params.radius_km));
    const qs = searchParams.toString();
    return request<DermatologistSearchResponse>(`/dermatologists/nearby${qs ? `?${qs}` : ""}`);
  },

  // Hairstyle AI
  hairstyle: (preference: string) => request<{ mode: string; suggestion: string; preference: string; result: string; explanation: string }>("/hairstyle", { method: "POST", body: JSON.stringify({ preference }) }),
  generateHairstyleLook: (body: { user_image_base64?: string; preference: string; reference_image_base64?: string; face_shape?: string; gender?: string }) => request<HairstyleLook>("/hairstyle/generate-look", { method: "POST", body: JSON.stringify(body) }),
  saveHairstyleLook: (id: string) => request<{ id: string; saved: boolean }>(`/hairstyle/looks/${id}/save`, { method: "POST", body: "{}" }),
  getHairstyleLooks: () => request<HairstyleLook[]>("/hairstyle/looks"),

  // Fashion AI
  fashion: (body: { styles: string[]; style_note: string; occasion: string }) => request<FashionRecommendation>("/fashion/recommend", { method: "POST", body: JSON.stringify(body) }),
  latestAppearance: () => request<AppearanceAnalysis | null>("/appearance/latest"),
  latestFashion: () => request<FashionRecommendation | null>("/fashion/latest"),

  // Virtual Try-On
  tryonConfig: () => request<TryOnConfig>("/tryon/config"),
  tryonCreate: (form: FormData) => upload<TryOnJob>("/tryon", form),
  tryonStatus: (id: string) => request<TryOnJob>(`/tryon/${id}`),
  tryonSave: (id: string) => request<TryOnJob>(`/tryon/${id}/save`, { method: "POST", body: "{}" }),
  tryonLooks: () => request<TryOnJob[]>("/tryon/looks"),
  logout: () => storage.secureRemove(TOKEN_KEY),
};
