export type User = { id: string; email: string; name: string };

export type Profile = {
  user_id?: string;
  name?: string;
  age?: number;
  gender?: string;
  height_cm?: number;
  weight_kg?: number;
  activity_level?: string;
  goal?: string;
  hair_length?: string;
  hair_type?: string;
  hair_thickness?: string;
  styles?: string[];
  style_note?: string;
  appearance_preferences?: string;
  hairstyle_preference?: string;
  hairstyle_result?: string;
};

export type Session = { token: string; user: User; profile: Profile | null };
export type Fitness = {
  bmi: number;
  bmr: number;
  maintenance_calories: number;
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  water_l: number;
  goal: string;
  activity_level: string;
  estimated: boolean;
};

export type AppearanceAnalysis = {
  mode: string;
  face_shape: string;
  skin_type: string;
  hair_texture: string;
  hair_thickness: string;
  hair_length: string;
  visible_concerns: string[];
  care: { title: string; detail: string }[];
};

export type FashionRecommendation = {
  mode: string;
  style_match: string;
  occasion: string;
  top: string;
  bottom: string;
  shoes: string;
  accessories: string;
  colors: string;
  fit: string;
  signals: { fit: string; color: string; proportion: string; style_match: string };
  explanation: string;
};

export type WeightLog = { id: string; weight_kg: number; logged_date: string; created_at: string };

export type TryOnStatus = "queued" | "processing" | "completed" | "failed";

export type TryOnJob = {
  id: string;
  status: TryOnStatus;
  mode: "LUCY" | "DEMO";
  provider: string;
  model: string;
  garment_slot: "top" | "bottom" | "full";
  preference: string;
  prompt: string;
  error: string | null;
  fallback_reason: string | null;
  progress: number | null;
  saved: boolean;
  created_at: string;
  updated_at?: string;
  garment_url: string;
  video_url: string | null;
};

export type TryOnConfig = {
  configured: boolean;
  mode: "LUCY" | "DEMO";
  provider: string;
  model: string;
  limits: { video_max_mb: number; image_max_mb: number; video_formats: string[]; image_formats: string[] };
  garment_slots: string[];
};