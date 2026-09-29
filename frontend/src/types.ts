export type User = { id: string; email: string; name: string };

export type SkincarePreferences = {
  budget?: "budget" | "mid_range" | "premium" | "any" | string;
  fragrance_preference?: "fragrance_free" | "no_preference" | string;
  routine_complexity?: "minimal" | "balanced" | "advanced" | string;
  preferred_brands?: string[];
  avoided_ingredients?: string[];
};

export type NutritionTargetMode = "ai_recommended" | "custom";

export type ActiveNutritionTargets = {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  source: NutritionTargetMode;
};

export type AIRecommendedTargets = {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  bmr: number;
  maintenance_calories: number;
  water_l: number;
};

export type CustomNutritionTargets = {
  calories: number | null;
  protein_g: number | null;
  carbs_g: number | null;
  fat_g: number | null;
};

export type Profile = {
  user_id?: string;
  name?: string;
  age?: number;
  gender?: string;
  height_cm?: number;
  weight_kg?: number;
  activity_level?: string;
  goal?: string;
  nutrition_target_mode?: NutritionTargetMode;
  custom_calorie_target?: number | null;
  custom_protein_g?: number | null;
  custom_carbs_g?: number | null;
  custom_fat_g?: number | null;
  hair_length?: string;
  hair_type?: string;
  hair_texture?: string;
  hair_thickness?: string;
  styles?: string[];
  preferred_styles?: string[];
  preferred_colors?: string[];
  preferred_fit?: string;
  preferred_occasions?: string[];
  fashion_budget?: string;
  preferred_fashion_brands?: string[];
  avoided_styles?: string[];
  style_note?: string;
  appearance_preferences?: string;
  hairstyle_preference?: string;
  hairstyle_result?: string;
  skin_type?: string;
  skin_tone?: string;
  undertone?: string;
  likes?: string[];
  dislikes?: string[];
  preferred_budget?: string;
  preferred_brands?: string[];
  avoided_products_or_ingredients?: string[];
  personalization_enabled?: boolean;
  fitness_preferences?: string[];
  calorie_target?: number;
  macro_targets?: { protein_g: number; carbs_g: number; fat_g: number };
  skincare_preferences?: SkincarePreferences;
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
  nutrition_target_mode?: NutritionTargetMode;
  active_source?: NutritionTargetMode;
  active_targets?: ActiveNutritionTargets;
  ai_recommended_targets?: AIRecommendedTargets;
  custom_targets?: CustomNutritionTargets | null;
  macro_calories?: number;
  macro_difference?: number;
  has_macro_warning?: boolean;
  macro_warning_message?: string | null;
  disclaimer?: string;
};

export type SkinProfile = {
  skin_type: string;
  skin_tone: string;
  undertone: string;
  oiliness: string;
  dryness: string;
  visible_texture: string;
  redness: string;
  pores: string;
  blemish_prone_appearance: string;
  uneven_tone: string;
  confidence: number;
};

export type CareStep = {
  step?: string;
  title: string;
  detail: string;
};

export type CareRoutine = {
  am: CareStep[];
  pm: CareStep[];
};

export type ProductLinkDetails = {
  url: string;
  original_url: string;
  is_affiliate: boolean;
  partner?: string | null;
  disclosure: string;
};

export type Product = {
  id: string;
  name: string;
  brand: string;
  category: "cleanser" | "moisturizer" | "sunscreen" | "serum" | "treatment" | string;
  step: "am_pm" | "am" | "pm" | string;
  price_inr: number;
  price_tier: "budget" | "mid_range" | "premium" | string;
  skin_types: string[];
  concerns_targeted: string[];
  key_ingredients: string[];
  fragrance_free: boolean;
  image_url: string;
  purchase_url: string;
  affiliate_url?: string;
  affiliate_partner?: string;
  description: string;
  match_score?: number;
  why_recommended?: string;
  link_details?: ProductLinkDetails;
};

export type DermatologistClinic = {
  id: string;
  name: string;
  doctor_name?: string;
  clinic_name?: string;
  address: string;
  city?: string;
  lat?: number;
  lng?: number;
  rating: number;
  review_count: number;
  phone?: string;
  website?: string;
  specialties?: string[];
  distance_km?: number;
  source: "google_places" | "verified_directory" | string;
};

export type DermatologistSearchResponse = {
  disclaimer: string;
  results: DermatologistClinic[];
  count: number;
  source?: string;
};

export type SkinAnalysisResponse = {
  id?: string;
  analysis_mode?: "ai" | "demo" | "error" | string;
  mode: string;
  error_message?: string;
  skin_profile: SkinProfile;
  visible_concerns: string[];
  visible_concern_severity?: "none" | "mild" | "moderate" | "significant" | "uncertain" | string;
  routine_level: "basic_routine" | "professional_review" | string;
  skin_analysis_status?: "routine" | "professional_review" | "uncertain" | string;
  professional_review_recommended?: boolean;
  professional_review_reason?: string;
  analysis_notes: string;
  care_routine: CareRoutine;
  recommended_products: Product[];
  preferences?: SkincarePreferences;
  disclaimer?: string;
  affiliate_disclosure?: string;
  face_shape?: string;
  skin_type?: string;
  hair_texture?: string;
  hair_thickness?: string;
  hair_length?: string;
  care?: { title: string; detail: string }[];
  created_at?: string;
};

export type AppearanceAnalysis = SkinAnalysisResponse;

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

export type HairstyleLook = {
  id: string;
  status: "completed" | "failed" | "fallback";
  source: "gemini" | "demo";
  mode: string;
  image_url: string;
  image_base64?: string;
  preference: string;
  style_title: string;
  suggestion: string;
  result: string;
  explanation: string;
  breakdown: string[];
  styling_tips: string[];
  recommended_products: string[];
  why_it_works: string;
  saved: boolean;
  created_at: string;
};

export type HomeSummary = {
  user: User;
  profile: Profile | null;
  fitness: Fitness | null;
  has_fitness_profile: boolean;
  weight_logs: WeightLog[];
  latest_appearance: AppearanceAnalysis | null;
  latest_fashion: FashionRecommendation | null;
  latest_hairstyle_look: HairstyleLook | null;
  saved_hairstyle_looks: HairstyleLook[];
  saved_tryon_looks: TryOnJob[];
};

export type PersonalizationSettings = {
  personalization_enabled: boolean;
  preferences: {
    likes: string[];
    dislikes: string[];
    preferred_budget: string;
    preferred_brands: string[];
    avoided_products_or_ingredients: string[];
    skincare_preferences: SkincarePreferences;
    preferred_styles: string[];
    preferred_colors: string[];
    preferred_fit?: string;
    preferred_occasions: string[];
    fashion_budget?: string;
    preferred_fashion_brands: string[];
    avoided_styles: string[];
    style_note: string;
    appearance_preferences: string;
    hairstyle_preference: string;
    fitness_preferences: string[];
  };
  contexts: {
    hairstyle: any;
    skincare: any;
    fashion: any;
    fitness: any;
  };
};

export type FullProfileResponse = {
  user: User;
  profile: Profile;
  full_profile: {
    user_id: string;
    name: string;
    email: string;
    basic: { name: string; age?: number; gender?: string; height_cm?: number; weight_kg?: number };
    fitness: { fitness_goal?: string; activity_level?: string; calorie_target?: number; macro_targets?: any; fitness_preferences?: string[] };
    appearance: { skin_type?: string; skin_tone?: string; undertone?: string; hair_texture?: string; hair_length?: string; hair_thickness?: string; hairstyle_preference?: string; hairstyle_result?: string; appearance_preferences?: string; latest_skin_analysis?: any };
    fashion: { preferred_styles?: string[]; preferred_colors?: string[]; preferred_fit?: string; preferred_occasions?: string[]; fashion_budget?: string; preferred_brands?: string[]; avoided_styles?: string[]; style_note?: string; latest_recommendation?: any };
    preferences: { personalization_enabled: boolean; likes?: string[]; dislikes?: string[]; preferred_budget?: string; preferred_brands?: string[]; avoided_products_or_ingredients?: string[]; skincare_preferences?: SkincarePreferences };
    saved_content: { saved_hairstyles: HairstyleLook[]; saved_outfits: FashionRecommendation[]; saved_tryons: TryOnJob[]; saved_skincare_routines: any[] };
    personalization_enabled: boolean;
  };
  fitness: Fitness;
};