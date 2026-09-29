import { Ionicons } from "@expo/vector-icons";
import * as ImagePicker from "expo-image-picker";
import { LinearGradient } from "expo-linear-gradient";
import { useEffect, useState } from "react";
import {
  ActivityIndicator,
  Image,
  Keyboard,
  KeyboardAvoidingView,
  Linking,
  Modal,
  Platform,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { api, mediaUrl, TOKEN_KEY } from "@/src/api";
import { VirtualTryOn } from "@/src/components/virtual-tryon";
import type {
  AppearanceAnalysis,
  DermatologistClinic,
  FashionRecommendation,
  Fitness,
  FullProfileResponse,
  HairstyleLook,
  HomeSummary,
  NutritionTargetMode,
  Product,
  Profile,
  Session,
  SkincarePreferences,
  SkinProfile,
  TryOnJob,
  User,
  WeightLog,
} from "@/src/types";

import { storage } from "@/src/utils/storage";
import { makeStyles, useTheme } from "@/src/theme";

type Tab = "home" | "fitness" | "appearance" | "fashion" | "profile";
type Phase = "loading" | "welcome" | "login" | "signup" | "onboarding" | "app";

const GOALS = ["Fat Loss", "Maintain", "Weight Gain"];
const ACTIVITIES = ["Sedentary", "Lightly Active", "Moderately Active", "Very Active", "Extremely Active"];
const STYLES = ["Old Money", "Quiet Luxury", "Classic", "Smart Casual", "Minimalist", "Streetwear", "Oversized", "Korean", "Japanese Minimal", "Vintage", "Y2K", "Grunge", "Dark Academia", "Light Academia", "Ethnic", "Indo-Western", "Formal", "Athleisure"];
const OCCASIONS = ["College", "Casual", "Date", "Party", "Wedding", "Formal", "Travel", "Gym"];
const SKIN_TYPES = ["Oily", "Dry", "Combination", "Normal", "Sensitive"];
const SKIN_TONES = ["Fair", "Light", "Medium", "Tan", "Deep"];
const UNDERTONES = ["Warm", "Cool", "Neutral"];
const HAIR_TEXTURES = ["Straight", "Wavy", "Curly", "Coily"];
const HAIR_LENGTHS = ["Short", "Medium", "Long"];
const HAIR_THICKNESS = ["Fine", "Medium", "Thick"];
const FITS = ["Relaxed", "Oversized", "Slim", "Regular", "Tailored"];

const DEFAULT_PROFILE: Profile = {
  name: "Abhishek",
  age: 21,
  gender: "Male",
  height_cm: 180,
  weight_kg: 72,
  activity_level: "Moderately Active",
  goal: "Fat Loss",
  hair_length: "Long",
  hair_type: "Straight",
  hair_texture: "Straight",
  hair_thickness: "Thick",
  styles: ["Oversized", "Streetwear"],
  preferred_styles: ["Oversized", "Streetwear"],
  preferred_colors: ["Black", "Charcoal", "Olive", "Cool White"],
  preferred_fit: "Relaxed",
  preferred_occasions: ["College", "Casual", "Date"],
  fashion_budget: "mid_range",
  preferred_fashion_brands: ["Uniqlo", "Zara", "H&M"],
  avoided_styles: ["Ultra-skinny"],
  style_note: "I like oversized clothes but I don't want extremely baggy outfits.",
  appearance_preferences: "Keep my hair long with a clean, textured shape.",
  hairstyle_preference: "Long hair wolf cut with textured layers",
  hairstyle_result: "Customized Long Wolf Cut",
  skin_type: "Combination",
  skin_tone: "Medium",
  undertone: "Warm",
  likes: ["Layered cuts", "Earth tones", "Minimalist skincare"],
  dislikes: ["Harsh fragrance", "Skinny fit"],
  preferred_budget: "mid_range",
  preferred_brands: ["Minimalist", "Cetaphil", "Dot & Key", "Uniqlo"],
  avoided_products_or_ingredients: [],
  fitness_preferences: ["High Protein", "Strength Training"],
  personalization_enabled: true,
};

const useStyles = makeStyles((colors) => StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  centered: { flex: 1, backgroundColor: colors.surface, alignItems: "center", justifyContent: "center", padding: 24 },
  appArea: { flex: 1, backgroundColor: colors.surface },
  scroll: { paddingHorizontal: 18, paddingTop: 12, paddingBottom: 28, gap: 18, width: "100%", maxWidth: 620, alignSelf: "center" },
  header: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginBottom: 4 },
  logo: { color: colors.onSurface, fontSize: 30, fontWeight: "900", letterSpacing: 2 },
  logoAccent: { color: colors.brandPrimary },
  eyebrow: { color: colors.muted, fontSize: 12, letterSpacing: 1.2, textTransform: "uppercase", fontWeight: "700" },
  title: { color: colors.onSurface, fontSize: 28, fontWeight: "800", letterSpacing: -0.5 },
  subtitle: { color: colors.onSurfaceSecondary, fontSize: 15, lineHeight: 22 },
  sectionTitle: { color: colors.onSurface, fontSize: 18, fontWeight: "800" },
  sectionRow: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginBottom: 4 },
  card: { backgroundColor: colors.surfaceSecondary, borderRadius: 20, borderWidth: 1, borderColor: colors.border, padding: 16 },
  cardStrong: { backgroundColor: colors.surfaceTertiary, borderRadius: 20, borderWidth: 1, borderColor: colors.borderStrong, padding: 18 },
  glowCard: { borderRadius: 22, overflow: "hidden", borderWidth: 1, borderColor: colors.borderStrong },
  smallText: { color: colors.muted, fontSize: 12, lineHeight: 17 },
  body: { color: colors.onSurfaceSecondary, fontSize: 14, lineHeight: 21 },
  button: { minHeight: 50, borderRadius: 16, alignItems: "center", justifyContent: "center", paddingHorizontal: 18, flexDirection: "row", gap: 8 },
  primaryButton: { backgroundColor: colors.brandPrimary },
  secondaryButton: { backgroundColor: colors.surfaceTertiary, borderWidth: 1, borderColor: colors.border },
  buttonText: { color: colors.onBrandPrimary, fontSize: 15, fontWeight: "800" },
  secondaryText: { color: colors.onSurface, fontSize: 15, fontWeight: "700" },
  input: { minHeight: 50, borderRadius: 14, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceTertiary, paddingHorizontal: 15, color: colors.onSurface, fontSize: 15 },
  label: { color: colors.onSurfaceSecondary, fontSize: 13, fontWeight: "700", marginBottom: 7 },
  form: { gap: 14 },
  chipWrap: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: { paddingHorizontal: 13, minHeight: 38, borderRadius: 20, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceTertiary, justifyContent: "center" },
  chipActive: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipText: { color: colors.onSurfaceSecondary, fontSize: 13, fontWeight: "700" },
  chipTextActive: { color: colors.onBrandPrimary },
  nav: { backgroundColor: colors.surfaceSecondary, borderTopWidth: 1, borderTopColor: colors.divider, flexDirection: "row", justifyContent: "space-around", paddingHorizontal: 4, paddingTop: 8 },
  navItem: { alignItems: "center", justifyContent: "center", minHeight: 54, minWidth: 58, gap: 2 },
  navLabel: { color: colors.muted, fontSize: 10, fontWeight: "700" },
  navLabelActive: { color: colors.brandPrimary },
  avatar: { width: 44, height: 44, borderRadius: 22, alignItems: "center", justifyContent: "center", backgroundColor: colors.brandSecondary, borderWidth: 2, borderColor: colors.borderStrong },
  avatarText: { color: colors.onBrandSecondary, fontWeight: "900", fontSize: 16 },
  metricRow: { flexDirection: "row", gap: 10 },
  metric: { flex: 1, minWidth: 0, backgroundColor: colors.surfaceTertiary, borderRadius: 15, padding: 13, borderWidth: 1, borderColor: colors.border },
  metricValue: { color: colors.onSurface, fontSize: 21, fontWeight: "800", marginTop: 7 },
  metricLabel: { color: colors.muted, fontSize: 11, marginTop: 3 },
  progressTrack: { height: 8, borderRadius: 8, backgroundColor: colors.divider, overflow: "hidden", flex: 1 },
  progressFill: { height: "100%", borderRadius: 8, backgroundColor: colors.brandPrimary },
  progressRow: { flexDirection: "row", alignItems: "center", gap: 10, marginTop: 7 },
  percent: { width: 42, color: colors.onSurfaceSecondary, fontSize: 12, textAlign: "right", fontWeight: "800" },
  quickGrid: { flexDirection: "row", gap: 9 },
  quickCard: { flex: 1, minHeight: 116, borderRadius: 17, padding: 12, borderWidth: 1, borderColor: colors.border },
  quickTitle: { color: colors.onSurface, fontSize: 14, fontWeight: "800", marginTop: 12 },
  quickBody: { color: colors.muted, fontSize: 11, lineHeight: 15, marginTop: 5 },
  imageBox: { height: 210, borderRadius: 18, borderWidth: 1, borderColor: colors.borderStrong, overflow: "hidden", backgroundColor: colors.surfaceTertiary, alignItems: "center", justifyContent: "center" },
  image: { width: "100%", height: "100%" },
  uploadText: { color: colors.onSurface, fontSize: 16, fontWeight: "800", marginTop: 12 },
  resultLine: { flexDirection: "row", alignItems: "center", gap: 11, paddingVertical: 12, borderBottomWidth: 1, borderBottomColor: colors.divider },
  resultLabel: { color: colors.muted, fontSize: 12, flex: 1 },
  resultValue: { color: colors.onSurface, fontSize: 14, fontWeight: "800", maxWidth: "58%", textAlign: "right" },
  iconCircle: { width: 36, height: 36, borderRadius: 18, alignItems: "center", justifyContent: "center", backgroundColor: colors.surfaceTertiary },
  authWrap: { flex: 1, width: "100%", maxWidth: 520, alignSelf: "center" },
  authScroll: { padding: 24, paddingTop: 32, gap: 24 },
  heroOrb: { height: 260, borderRadius: 130, marginVertical: 8, alignItems: "center", justifyContent: "center", borderWidth: 1, borderColor: colors.borderStrong },
  goalOrb: { width: 96, height: 96, borderRadius: 48, alignItems: "center", justifyContent: "center", borderWidth: 5, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  heroWord: { color: colors.onSurface, fontSize: 44, fontWeight: "900", letterSpacing: 5 },
  heroTag: { color: colors.onSurfaceSecondary, fontSize: 15, textAlign: "center", marginTop: 12 },
  authTitle: { color: colors.onSurface, fontSize: 30, fontWeight: "900" },
  back: { minHeight: 44, flexDirection: "row", alignItems: "center", gap: 4 },
  backText: { color: colors.onSurfaceSecondary, fontSize: 14, fontWeight: "700" },
  banner: { borderRadius: 14, padding: 12, backgroundColor: colors.surfaceTertiary, borderWidth: 1, borderColor: colors.error },
  bannerText: { color: colors.onSurface, fontSize: 13, lineHeight: 19 },
  stepBar: { height: 5, borderRadius: 5, backgroundColor: colors.divider, overflow: "hidden" },
  stepFill: { height: "100%", backgroundColor: colors.brandPrimary, borderRadius: 5 },
  hairFlow: { flexDirection: "row", alignItems: "center", gap: 8 },
  hairStep: { flex: 1, minHeight: 150, padding: 12, borderRadius: 15, backgroundColor: colors.surfaceTertiary, borderWidth: 1, borderColor: colors.border },
  hairStepTitle: { color: colors.onSurface, fontSize: 12, fontWeight: "800", marginBottom: 10 },
  hairStepText: { color: colors.onSurfaceSecondary, fontSize: 13, lineHeight: 18 },
  settingsRow: { flexDirection: "row", alignItems: "center", paddingVertical: 14, borderBottomWidth: 1, borderBottomColor: colors.divider, gap: 12 },
  chartRow: { flexDirection: "row", alignItems: "flex-end", justifyContent: "space-between", gap: 6, height: 110, marginTop: 10 },
  chartBar: { flex: 1, borderRadius: 6, backgroundColor: colors.brandPrimary, minHeight: 4 },
  chartLabel: { color: colors.muted, fontSize: 10, textAlign: "center", marginTop: 6 },
  stageRow: { flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 8 },
  stageDot: { width: 22, height: 22, borderRadius: 11, alignItems: "center", justifyContent: "center", backgroundColor: colors.surfaceTertiary, borderWidth: 1, borderColor: colors.border },
  stageDotActive: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  stageText: { color: colors.onSurfaceSecondary, fontSize: 13, fontWeight: "700", flex: 1 },
  stageTextActive: { color: colors.onSurface },
  toggleTrack: { width: 46, height: 26, borderRadius: 13, backgroundColor: colors.divider, padding: 3, justifyContent: "center" },
  toggleTrackActive: { backgroundColor: colors.brandPrimary },
  toggleThumb: { width: 20, height: 20, borderRadius: 10, backgroundColor: colors.onSurface },
}));

function Loading({ label = "Loading your VYBE" }: { label?: string }) {
  const styles = useStyles();
  const { colors } = useTheme();
  return <View style={styles.centered}><View style={styles.iconCircle}><Ionicons name="sparkles" size={20} color={colors.brandPrimary} /></View><ActivityIndicator color={colors.brandPrimary} style={{ marginTop: 16 }} /><Text style={[styles.smallText, { marginTop: 10 }]}>{label}</Text></View>;
}

function Logo({ compact = false }: { compact?: boolean }) {
  const styles = useStyles();
  return <Text style={[styles.logo, compact && { fontSize: 24 }]}><Text style={styles.logoAccent}>VY</Text>BE</Text>;
}

function Button({ label, onPress, secondary = false, loading = false, icon, testID }: { label: string; onPress: () => void; secondary?: boolean; loading?: boolean; icon?: keyof typeof Ionicons.glyphMap; testID?: string }) {
  const styles = useStyles();
  const { colors } = useTheme();
  return <Pressable testID={testID} accessibilityRole="button" onPress={onPress} disabled={loading} style={({ pressed }) => [styles.button, secondary ? styles.secondaryButton : styles.primaryButton, pressed && { opacity: 0.78 }, loading && { opacity: 0.6 }]}>{loading ? <ActivityIndicator color={secondary ? colors.onSurface : colors.onBrandPrimary} /> : <>{icon ? <Ionicons name={icon} size={18} color={secondary ? colors.onSurface : colors.onBrandPrimary} /> : null}<Text style={secondary ? styles.secondaryText : styles.buttonText}>{label}</Text></>}</Pressable>;
}

function Chip({ label, active, onPress, testID }: { label: string; active: boolean; onPress: () => void; testID?: string }) {
  const styles = useStyles();
  return <Pressable testID={testID} accessibilityRole="button" onPress={onPress} style={({ pressed }) => [styles.chip, active && styles.chipActive, pressed && { opacity: 0.75 }]}><Text style={[styles.chipText, active && styles.chipTextActive]}>{label}</Text></Pressable>;
}

function Field({ label, value, onChangeText, placeholder, secureTextEntry = false, keyboardType = "default", multiline = false, testID }: { label: string; value: string; onChangeText: (value: string) => void; placeholder?: string; secureTextEntry?: boolean; keyboardType?: "default" | "numeric" | "email-address"; multiline?: boolean; testID?: string }) {
  const styles = useStyles();
  const { colors } = useTheme();
  return <View><Text style={styles.label}>{label}</Text><TextInput testID={testID} accessibilityLabel={label} value={value} onChangeText={onChangeText} placeholder={placeholder} placeholderTextColor={colors.muted} secureTextEntry={secureTextEntry} keyboardType={keyboardType} multiline={multiline} style={[styles.input, multiline && { minHeight: 92, paddingTop: 14, textAlignVertical: "top" }]} /></View>;
}

function Toggle({ value, onChange, testID }: { value: boolean; onChange: (next: boolean) => void; testID?: string }) {
  const styles = useStyles();
  return <Pressable testID={testID} accessibilityRole="switch" accessibilityState={{ checked: value }} onPress={() => onChange(!value)} style={[styles.toggleTrack, value && styles.toggleTrackActive]}>
    <View style={[styles.toggleThumb, value ? { alignSelf: "flex-end" } : { alignSelf: "flex-start" }]} />
  </Pressable>;
}

function WeightChart({ logs, goal }: { logs: WeightLog[]; goal?: string }) {
  const styles = useStyles();
  const { colors } = useTheme();
  if (!logs.length) return <Text style={styles.smallText}>Log your weight to see the shape of your progress.</Text>;
  const values = logs.map((item) => item.weight_kg);
  const max = Math.max(...values);
  const min = Math.min(...values);
  const range = Math.max(1, max - min);
  const trendColor = goal === "Weight Gain" ? colors.brandTertiary : colors.brandPrimary;
  return <View>
    <View style={styles.chartRow}>
      {logs.slice(-10).map((item, index) => {
        const height = 20 + ((item.weight_kg - min) / range) * 78;
        return <View key={item.id || index} style={{ flex: 1, alignItems: "center" }}>
          <View style={[styles.chartBar, { height, backgroundColor: trendColor, opacity: 0.55 + (index / 20) }]} />
          <Text style={styles.chartLabel}>{item.weight_kg}</Text>
        </View>;
      })}
    </View>
    <Text style={[styles.smallText, { marginTop: 8 }]}>Range {min.toFixed(1)}–{max.toFixed(1)} kg · {logs.length} entries</Text>
  </View>;
}

function Welcome({ onLogin, onSignup, onDemo, busy }: { onLogin: () => void; onSignup: () => void; onDemo: () => void; busy: boolean }) {
  const styles = useStyles();
  const { colors } = useTheme();
  return <View style={styles.centered}>
    <LinearGradient colors={[colors.surfaceSecondary, colors.surface]} style={styles.authWrap}>
      <ScrollView contentContainerStyle={styles.authScroll} showsVerticalScrollIndicator={false}>
        <Logo />
        <LinearGradient colors={[colors.brandSecondary, colors.brandPrimary, colors.surfaceTertiary]} style={styles.heroOrb}>
          <Ionicons name="sparkles" size={48} color={colors.onSurface} />
          <Text style={styles.heroWord}>VYBE</Text>
          <Text style={styles.heroTag}>One AI profile that understands you.</Text>
        </LinearGradient>
        <View style={{ gap: 9 }}><Text style={styles.title}>Personalized for you.</Text><Text style={styles.subtitle}>Powered by AI. Fitness, appearance and style — tuned to the person you are becoming.</Text></View>
        <Button label="Try Demo Profile · Abhishek" onPress={onDemo} loading={busy} icon="sparkles" testID="welcome-demo-button" />
        <View style={{ flexDirection: "row", gap: 10 }}><View style={{ flex: 1 }}><Button label="Log in" onPress={onLogin} secondary testID="welcome-login-button" /></View><View style={{ flex: 1 }}><Button label="Sign up" onPress={onSignup} secondary testID="welcome-signup-button" /></View></View>
        <Text style={[styles.smallText, { textAlign: "center" }]}>Your profile stays yours. VYBE provides guidance, not medical diagnoses.</Text>
      </ScrollView>
    </LinearGradient>
  </View>;
}

function AuthForm({ mode, onBack, onSubmit, onDemo, busy, error }: { mode: "login" | "signup"; onBack: () => void; onSubmit: (values: { email: string; password: string; name?: string }) => void; onDemo: () => void; busy: boolean; error: string }) {
  const styles = useStyles();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  return <KeyboardAvoidingView style={styles.authWrap} behavior={Platform.OS === "ios" ? "padding" : "height"}>
    <ScrollView contentContainerStyle={styles.authScroll} keyboardShouldPersistTaps="handled">
      <Pressable onPress={onBack} style={styles.back}><Ionicons name="arrow-back" size={20} color={useTheme().colors.onSurfaceSecondary} /><Text style={styles.backText}>Back</Text></Pressable>
      <Logo compact />
      <View style={{ gap: 8 }}><Text style={styles.authTitle}>{mode === "login" ? "Welcome back." : "Start your VYBE."}</Text><Text style={styles.subtitle}>{mode === "login" ? "Your personal transformation profile is ready." : "Create one profile across fitness, face and fashion."}</Text></View>
      {error ? <View style={styles.banner}><Text style={styles.bannerText}>{error}</Text></View> : null}
      <View style={styles.form}>{mode === "signup" ? <Field label="Name" value={name} onChangeText={setName} placeholder="Your name" testID="auth-name-input" /> : null}<Field label="Email" value={email} onChangeText={setEmail} placeholder="you@example.com" keyboardType="email-address" testID="auth-email-input" /><Field label="Password" value={password} onChangeText={setPassword} placeholder="8+ characters" secureTextEntry testID="auth-password-input" /><Button label={mode === "login" ? "Log in" : "Create account"} onPress={() => onSubmit({ email, password, name })} loading={busy} icon="arrow-forward" testID="auth-submit-button" /></View>
      <Button label="Use Abhishek demo profile" onPress={onDemo} secondary loading={busy} icon="sparkles" testID="auth-demo-button" />
      <Pressable onPress={() => Keyboard.dismiss()}><Text style={[styles.smallText, { textAlign: "center" }]}>By continuing, you agree to keep your profile information private.</Text></Pressable>
    </ScrollView>
  </KeyboardAvoidingView>;
}

function Onboarding({ initial, onComplete, onBack }: { initial: Profile | null; onComplete: (profile: Profile) => void; onBack: () => void }) {
  const styles = useStyles();
  const { colors } = useTheme();
  const [step, setStep] = useState(0);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [draft, setDraft] = useState<Profile>({ ...DEFAULT_PROFILE, ...(initial || {}), styles: initial?.styles || [] });
  const set = (key: keyof Profile, value: string | number | string[]) => setDraft((current) => ({ ...current, [key]: value }));
  const next = async () => {
    setError("");
    if (step < 3) return setStep(step + 1);
    if (!draft.name || !draft.age || !draft.height_cm || !draft.weight_kg) return setError("Add the essentials so VYBE can personalize your targets.");
    setSaving(true);
    try { const response = await api.updateProfile(draft); onComplete(response.profile); } catch (err) { setError(err instanceof Error ? err.message : "Could not save your profile."); } finally { setSaving(false); }
  };
  return <KeyboardAvoidingView style={styles.appArea} behavior={Platform.OS === "ios" ? "padding" : "height"}><ScrollView contentContainerStyle={styles.scroll} keyboardShouldPersistTaps="handled">
    <View style={styles.header}><Pressable onPress={step ? () => setStep(step - 1) : onBack} style={styles.back}><Ionicons name="arrow-back" size={20} color={colors.onSurfaceSecondary} /><Text style={styles.backText}>Back</Text></Pressable><Text style={styles.eyebrow}>STEP {step + 1} OF 4</Text></View>
    <View style={styles.stepBar}><View style={[styles.stepFill, { width: `${((step + 1) / 4) * 100}%` }]} /></View>
    <View style={{ gap: 8 }}><Text style={styles.title}>{["Make it yours.", "Build your baseline.", "Your appearance, your rules.", "Tell VYBE your style."][step]}</Text><Text style={styles.subtitle}>{["A few details help VYBE understand the person behind the goals.", "We use estimates to shape your daily targets.", "Start with your hair profile. You can refine it later.", "AI suggests. You choose. VYBE adapts."][step]}</Text></View>
    {error ? <View style={styles.banner}><Text style={styles.bannerText}>{error}</Text></View> : null}
    <View style={styles.card}>{step === 0 ? <View style={styles.form}><Field label="Name" value={String(draft.name || "")} onChangeText={(v) => set("name", v)} placeholder="Your name" /><View style={styles.metricRow}><View style={{ flex: 1 }}><Field label="Age" value={String(draft.age || "")} onChangeText={(v) => set("age", Number(v.replace(/[^0-9]/g, "")) || 0)} keyboardType="numeric" placeholder="21" /></View><View style={{ flex: 1 }}><Field label="Gender" value={String(draft.gender || "")} onChangeText={(v) => set("gender", v)} placeholder="Male" /></View></View></View> : null}
      {step === 1 ? <View style={styles.form}><Text style={styles.label}>Activity level</Text><View style={styles.chipWrap}>{ACTIVITIES.map((item) => <Chip key={item} label={item} active={draft.activity_level === item} onPress={() => set("activity_level", item)} />)}</View><Text style={styles.label}>Primary goal</Text><View style={styles.chipWrap}>{GOALS.map((item) => <Chip key={item} label={item} active={draft.goal === item} onPress={() => set("goal", item)} />)}</View><View style={styles.metricRow}><View style={{ flex: 1 }}><Field label="Height (cm)" value={String(draft.height_cm || "")} onChangeText={(v) => set("height_cm", Number(v.replace(/[^0-9.]/g, "")) || 0)} keyboardType="numeric" /></View><View style={{ flex: 1 }}><Field label="Weight (kg)" value={String(draft.weight_kg || "")} onChangeText={(v) => set("weight_kg", Number(v.replace(/[^0-9.]/g, "")) || 0)} keyboardType="numeric" /></View></View></View> : null}
      {step === 2 ? <View style={styles.form}><Text style={styles.label}>Hair length</Text><View style={styles.chipWrap}>{["Short", "Medium", "Long"].map((item) => <Chip key={item} label={item} active={draft.hair_length === item} onPress={() => set("hair_length", item)} />)}</View><Text style={styles.label}>Hair type</Text><View style={styles.chipWrap}>{["Straight", "Wavy", "Curly"].map((item) => <Chip key={item} label={item} active={draft.hair_type === item} onPress={() => set("hair_type", item)} />)}</View><Text style={styles.label}>Thickness</Text><View style={styles.chipWrap}>{["Fine", "Medium", "Thick"].map((item) => <Chip key={item} label={item} active={draft.hair_thickness === item} onPress={() => set("hair_thickness", item)} />)}</View><Field label="Appearance preferences (optional)" value={String(draft.appearance_preferences || "")} onChangeText={(v) => set("appearance_preferences", v)} placeholder="Keep my hair long..." multiline /></View> : null}
      {step === 3 ? <View style={styles.form}><Text style={styles.label}>Styles you like</Text><View style={styles.chipWrap}>{STYLES.map((item) => <Chip key={item} label={item} active={(draft.styles || []).includes(item)} onPress={() => set("styles", (draft.styles || []).includes(item) ? (draft.styles || []).filter((style) => style !== item) : [...(draft.styles || []), item])} />)}</View><Field label="Describe your style" value={String(draft.style_note || "")} onChangeText={(v) => set("style_note", v)} placeholder="I like oversized clothes, but not extremely baggy..." multiline /></View> : null}
    </View>
    <Button label={step === 3 ? "Create my VYBE profile" : "Continue"} onPress={next} loading={saving} icon="arrow-forward" />
  </ScrollView></KeyboardAvoidingView>;
}

function Header({ profile, title, subtitle }: { profile: Profile; title?: string; subtitle?: string }) {
  const styles = useStyles();
  const initials = (profile.name || "V").slice(0, 1).toUpperCase();
  return <View style={styles.header}><View><Logo compact />{title ? <Text style={[styles.eyebrow, { marginTop: 4 }]}>{title}</Text> : <Text style={styles.smallText}>{subtitle || "Personalized for you. Powered by AI."}</Text>}</View><View style={styles.avatar}><Text style={styles.avatarText}>{initials}</Text></View></View>;
}

function SectionTitle({ title, action }: { title: string; action?: string }) {
  const styles = useStyles();
  const { colors } = useTheme();
  return <View style={styles.sectionRow}><Text style={styles.sectionTitle}>{title}</Text>{action ? <Text style={{ color: colors.brandPrimary, fontSize: 13, fontWeight: "800" }}>{action}</Text> : null}</View>;
}

function Progress({ value, label, current, target, color }: { value: number; label: string; current: string; target: string; color?: string }) {
  const styles = useStyles();
  const { colors } = useTheme();
  const percent = Math.min(100, Math.round(value * 100));
  return <View><View style={{ flexDirection: "row", justifyContent: "space-between" }}><Text style={styles.body}>{label}</Text><Text style={styles.smallText}>{current} / {target}</Text></View><View style={styles.progressRow}><View style={styles.progressTrack}><View style={[styles.progressFill, { width: `${percent}%`, backgroundColor: color || colors.brandPrimary }]} /></View><Text style={styles.percent}>{percent}%</Text></View></View>;
}

function Home({ profile, fitness, go }: { profile: Profile; fitness: Fitness | null; go: (tab: Tab) => void }) {
  const styles = useStyles();
  const { colors } = useTheme();
  const [summary, setSummary] = useState<HomeSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");

  const loadSummary = async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true);
    else setLoading(true);
    setError("");
    try {
      const data = await api.homeSummary();
      setSummary(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load dashboard data.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    loadSummary();
  }, [profile.user_id, profile.name]);

  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning," : hour < 17 ? "Good afternoon," : "Good evening,";

  // Fitness data & checks
  const userFitness = summary?.fitness || fitness;
  const currentWeight = profile.weight_kg || summary?.profile?.weight_kg;
  const hasFitnessData = Boolean(summary?.has_fitness_profile || currentWeight || userFitness);
  const currentGoal = profile.goal || summary?.profile?.goal || userFitness?.goal || "Fat Loss";
  const rawHomeCal = userFitness?.calories ?? userFitness?.active_targets?.calories;
  const calories = typeof rawHomeCal === "number" && !isNaN(rawHomeCal) ? rawHomeCal : 2100;
  const rawHomeProtein = userFitness?.protein_g ?? userFitness?.active_targets?.protein_g;
  const homeProtein = typeof rawHomeProtein === "number" && !isNaN(rawHomeProtein) ? `${rawHomeProtein}g` : "—";

  // Appearance & Skin data & checks
  const appearanceData = summary?.latest_appearance;
  const hasAppearanceData = Boolean(appearanceData || profile.skin_type);
  const skinType = appearanceData?.skin_profile?.skin_type || appearanceData?.skin_type || profile.skin_type;
  const skinTone = appearanceData?.skin_profile?.skin_tone || profile.skin_tone;
  const undertone = appearanceData?.skin_profile?.undertone || profile.undertone;
  const concerns = appearanceData?.visible_concerns || [];
  const confidence = appearanceData?.skin_profile?.confidence ? Math.round(appearanceData.skin_profile.confidence * 100) : null;

  // Hairstyle data & checks
  const latestHairLook = summary?.latest_hairstyle_look;
  const hasHairData = Boolean(latestHairLook || profile.hair_length || profile.hairstyle_result || profile.hairstyle_preference);
  const hairDetails = [profile.hair_length, profile.hair_type, profile.hair_thickness].filter(Boolean).join(" · ");

  // Fashion data & checks
  const latestFashion = summary?.latest_fashion;
  const userStyles = profile.styles || summary?.profile?.styles || [];
  const styleNote = profile.style_note || summary?.profile?.style_note || "";
  const hasStyleData = Boolean(latestFashion || userStyles.length > 0 || styleNote);

  // Saved looks
  const savedHair = summary?.saved_hairstyle_looks || [];
  const savedTryon = summary?.saved_tryon_looks || [];
  const totalSaved = savedHair.length + savedTryon.length + (latestFashion ? 1 : 0);
  const hasSavedLooks = totalSaved > 0;

  if (loading && !summary) {
    return (
      <View style={styles.appArea}>
        <ScrollView contentContainerStyle={styles.scroll}>
          <Header profile={profile} />
          <Loading label="Loading your personal dashboard..." />
        </ScrollView>
      </View>
    );
  }

  return (
    <ScrollView
      contentContainerStyle={styles.scroll}
      showsVerticalScrollIndicator={false}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={() => loadSummary(true)} tintColor={colors.brandPrimary} />}
    >
      <Header profile={profile} />

      {/* Header & Personalized Greeting */}
      <View style={{ gap: 4 }}>
        <Text style={styles.subtitle} testID="home-header-greeting">{greeting}</Text>
        <Text style={styles.title}>{profile.name || "there"}</Text>
        <Text style={styles.subtitle}>Let&apos;s keep your progress going.</Text>
      </View>

      {error ? (
        <View style={styles.banner}>
          <Text style={styles.bannerText}>{error}</Text>
          <View style={{ marginTop: 8 }}>
            <Button label="Retry" onPress={() => loadSummary()} secondary testID="home-retry-button" />
          </View>
        </View>
      ) : null}

      {/* Quick Actions Bar */}
      <View style={{ gap: 8 }}>
        <SectionTitle title="Quick actions" />
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 9, paddingVertical: 4 }}>
          <Pressable testID="home-quick-fitness" onPress={() => go("fitness")} style={[styles.chip, { flexDirection: "row", alignItems: "center", gap: 6, backgroundColor: colors.surfaceTertiary, minHeight: 42, paddingHorizontal: 15 }]}>
            <Ionicons name="barbell-outline" size={17} color={colors.brandTertiary} />
            <Text style={[styles.chipText, { color: colors.onSurface }]}>Fitness</Text>
          </Pressable>
          <Pressable testID="home-quick-appearance" onPress={() => go("appearance")} style={[styles.chip, { flexDirection: "row", alignItems: "center", gap: 6, backgroundColor: colors.surfaceTertiary, minHeight: 42, paddingHorizontal: 15 }]}>
            <Ionicons name="sparkles-outline" size={17} color={colors.brandSecondary} />
            <Text style={[styles.chipText, { color: colors.onSurface }]}>Appearance</Text>
          </Pressable>
          <Pressable testID="home-quick-hairstyle" onPress={() => go("appearance")} style={[styles.chip, { flexDirection: "row", alignItems: "center", gap: 6, backgroundColor: colors.surfaceTertiary, minHeight: 42, paddingHorizontal: 15 }]}>
            <Ionicons name="cut-outline" size={17} color={colors.brandSecondary} />
            <Text style={[styles.chipText, { color: colors.onSurface }]}>Hairstyle</Text>
          </Pressable>
          <Pressable testID="home-quick-fashion" onPress={() => go("fashion")} style={[styles.chip, { flexDirection: "row", alignItems: "center", gap: 6, backgroundColor: colors.surfaceTertiary, minHeight: 42, paddingHorizontal: 15 }]}>
            <Ionicons name="shirt-outline" size={17} color={colors.brandPrimary} />
            <Text style={[styles.chipText, { color: colors.onSurface }]}>Fashion</Text>
          </Pressable>
          <Pressable testID="home-quick-tryon" onPress={() => go("fashion")} style={[styles.chip, { flexDirection: "row", alignItems: "center", gap: 6, backgroundColor: colors.surfaceTertiary, minHeight: 42, paddingHorizontal: 15 }]}>
            <Ionicons name="videocam-outline" size={17} color={colors.warning} />
            <Text style={[styles.chipText, { color: colors.onSurface }]}>Try It On</Text>
          </Pressable>
        </ScrollView>
      </View>

      {/* 1. FITNESS SNAPSHOT */}
      <View style={{ gap: 8 }}>
        <SectionTitle title="Fitness Snapshot" action="View Details" />
        {hasFitnessData ? (
          <View style={styles.card} testID="home-fitness-card">
            <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginBottom: 12 }}>
              <View style={{ gap: 4 }}>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
                  <Text style={styles.eyebrow}>PRIMARY GOAL</Text>
                  <View style={[styles.chip, { backgroundColor: (userFitness?.active_source || userFitness?.nutrition_target_mode) === "custom" ? colors.brandPrimary + "22" : colors.surfaceTertiary, paddingHorizontal: 7, paddingVertical: 1, minHeight: 20, height: 20 }]}>
                    <Text style={[styles.smallText, { fontSize: 9, fontWeight: "800", color: (userFitness?.active_source || userFitness?.nutrition_target_mode) === "custom" ? colors.brandPrimary : colors.brandTertiary }]}>
                      {(userFitness?.active_source || userFitness?.nutrition_target_mode) === "custom" ? "CUSTOM" : "AI RECOMMENDED"}
                    </Text>
                  </View>
                </View>
                <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                  <Ionicons name="flame" size={20} color={colors.warning} />
                  <Text style={styles.sectionTitle}>{currentGoal}</Text>
                </View>
              </View>
              <View style={{ alignItems: "flex-end" }}>
                <Text style={styles.eyebrow}>CURRENT WEIGHT</Text>
                <Text style={[styles.metricValue, { marginTop: 0 }]}>{currentWeight ? `${currentWeight} kg` : "—"}</Text>
              </View>
            </View>
            <View style={styles.metricRow}>
              <View style={styles.metric}>
                <Ionicons name="flame" size={17} color={colors.warning} />
                <Text style={styles.metricValue}>{userFitness ? calories.toLocaleString() : "—"}</Text>
                <Text style={styles.metricLabel}>Daily kcal</Text>
              </View>
              <View style={styles.metric}>
                <Ionicons name="analytics" size={17} color={colors.brandTertiary} />
                <Text style={styles.metricValue}>{userFitness?.bmi ? userFitness.bmi : "—"}</Text>
                <Text style={styles.metricLabel}>BMI</Text>
              </View>
              <View style={styles.metric}>
                <Ionicons name="leaf" size={17} color={colors.brandSecondary} />
                <Text style={styles.metricValue}>{homeProtein}</Text>
                <Text style={styles.metricLabel}>Protein</Text>
              </View>
            </View>
            <View style={{ marginTop: 14 }}>
              <Button label="View Fitness" onPress={() => go("fitness")} secondary icon="barbell" testID="home-cta-fitness" />
            </View>
          </View>
        ) : (
          <View style={styles.card} testID="home-fitness-empty-card">
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12, marginBottom: 10 }}>
              <View style={styles.iconCircle}><Ionicons name="barbell-outline" size={19} color={colors.brandTertiary} /></View>
              <Text style={styles.sectionTitle}>Track Your Fitness Journey</Text>
            </View>
            <Text style={styles.body}>Log your weight and primary goal to calculate your personalized daily calorie targets, BMR, and macro breakdown.</Text>
            <View style={{ marginTop: 14 }}>
              <Button label="Set Up Targets" onPress={() => go("fitness")} icon="arrow-forward" testID="home-cta-fitness-setup" />
            </View>
          </View>
        )}
      </View>

      {/* 2. APPEARANCE SNAPSHOT */}
      <View style={{ gap: 8 }}>
        <SectionTitle title="Appearance & Skin Snapshot" action="Analyze" />
        {hasAppearanceData ? (
          <View style={styles.card} testID="home-appearance-card">
            <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginBottom: 10 }}>
              <View style={{ gap: 4 }}>
                <Text style={styles.eyebrow}>SKIN PROFILE</Text>
                <Text style={styles.sectionTitle}>{skinType || "Skin Profile Ready"}</Text>
              </View>
              {confidence ? (
                <View style={[styles.chip, { backgroundColor: colors.surfaceTertiary, paddingHorizontal: 10, minHeight: 30 }]}>
                  <Text style={[styles.smallText, { color: colors.brandSecondary, fontWeight: "800" }]}>{confidence}% Confidence</Text>
                </View>
              ) : null}
            </View>
            <View style={styles.resultLine}>
              <Ionicons name="color-palette-outline" size={18} color={colors.brandSecondary} />
              <Text style={styles.resultLabel}>Skin Tone & Undertone</Text>
              <Text style={styles.resultValue}>{skinTone ? `${skinTone}${undertone ? ` · ${undertone}` : ""}` : "Not scanned yet"}</Text>
            </View>
            {concerns.length > 0 ? (
              <View style={{ marginTop: 10, gap: 6 }}>
                <Text style={styles.eyebrow}>VISIBLE CHARACTERISTICS</Text>
                <View style={styles.chipWrap}>
                  {concerns.slice(0, 3).map((concern, idx) => (
                    <View key={idx} style={[styles.chip, { backgroundColor: colors.surfaceTertiary, minHeight: 32, paddingHorizontal: 10 }]}>
                      <Text style={styles.smallText}>{concern}</Text>
                    </View>
                  ))}
                </View>
              </View>
            ) : null}
            <View style={{ marginTop: 14 }}>
              <Button label="Analyze Appearance" onPress={() => go("appearance")} secondary icon="sparkles" testID="home-cta-appearance" />
            </View>
          </View>
        ) : (
          <View style={styles.card} testID="home-appearance-empty-card">
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12, marginBottom: 10 }}>
              <View style={styles.iconCircle}><Ionicons name="sparkles-outline" size={19} color={colors.brandSecondary} /></View>
              <Text style={styles.sectionTitle}>Discover Your Skin Profile</Text>
            </View>
            <Text style={styles.body}>Take or upload a portrait to identify your cosmetic skin type, tone, and receive a customized AM/PM routine.</Text>
            <View style={{ marginTop: 14 }}>
              <Button label="Analyze Appearance" onPress={() => go("appearance")} icon="sparkles" testID="home-cta-appearance-setup" />
            </View>
          </View>
        )}
      </View>

      {/* 3. HAIR SNAPSHOT */}
      <View style={{ gap: 8 }}>
        <SectionTitle title="Hairstyle Snapshot" action="Studio" />
        {hasHairData ? (
          <View style={styles.card} testID="home-hair-card">
            <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginBottom: 8 }}>
              <View style={{ gap: 4, flex: 1 }}>
                <Text style={styles.eyebrow}>HAIRSTYLE PREVIEW</Text>
                <Text style={styles.sectionTitle}>{latestHairLook?.style_title || profile.hairstyle_result || "Personalized Hairstyle"}</Text>
              </View>
              {latestHairLook?.image_url ? (
                <View style={{ width: 56, height: 56, borderRadius: 12, overflow: "hidden", backgroundColor: colors.surfaceTertiary, borderWidth: 1, borderColor: colors.borderStrong }}>
                  <Image source={{ uri: mediaUrl(latestHairLook.image_url) || latestHairLook.image_url }} style={{ width: "100%", height: "100%" }} resizeMode="cover" />
                </View>
              ) : null}
            </View>
            {hairDetails ? (
              <View style={styles.resultLine}>
                <Ionicons name="cut-outline" size={18} color={colors.brandSecondary} />
                <Text style={styles.resultLabel}>Current Texture & Length</Text>
                <Text style={styles.resultValue}>{hairDetails}</Text>
              </View>
            ) : null}
            {latestHairLook?.preference || profile.hairstyle_preference ? (
              <View style={styles.resultLine}>
                <Ionicons name="sparkles-outline" size={18} color={colors.brandPrimary} />
                <Text style={styles.resultLabel}>Preference</Text>
                <Text style={styles.resultValue}>{latestHairLook?.preference || profile.hairstyle_preference}</Text>
              </View>
            ) : null}
            <View style={{ marginTop: 14 }}>
              <Button label="Hairstyle Studio" onPress={() => go("appearance")} secondary icon="cut-outline" testID="home-cta-hairstyle" />
            </View>
          </View>
        ) : (
          <View style={styles.card} testID="home-hair-empty-card">
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12, marginBottom: 10 }}>
              <View style={styles.iconCircle}><Ionicons name="cut-outline" size={19} color={colors.brandSecondary} /></View>
              <Text style={styles.sectionTitle}>Try AI Hairstyle Previews</Text>
            </View>
            <Text style={styles.body}>Preview wolf cuts, fades, and textured layers on your own portrait with Gemini AI visual look generation.</Text>
            <View style={{ marginTop: 14 }}>
              <Button label="Open Hairstyle Studio" onPress={() => go("appearance")} icon="cut-outline" testID="home-cta-hairstyle-setup" />
            </View>
          </View>
        )}
      </View>

      {/* 4. STYLE SNAPSHOT */}
      <View style={{ gap: 8 }}>
        <SectionTitle title="Style Snapshot" action="Fashion AI" />
        {hasStyleData ? (
          <View style={styles.card} testID="home-style-card">
            <View style={{ gap: 4, marginBottom: 10 }}>
              <Text style={styles.eyebrow}>PREFERRED AESTHETICS</Text>
              <View style={styles.chipWrap}>
                {userStyles.length > 0 ? (
                  userStyles.map((item) => (
                    <View key={item} style={[styles.chip, { backgroundColor: colors.surfaceTertiary, minHeight: 32, paddingHorizontal: 12 }]}>
                      <Text style={[styles.chipText, { color: colors.brandPrimary }]}>{item}</Text>
                    </View>
                  ))
                ) : (
                  <Text style={styles.body}>No style tags selected yet</Text>
                )}
              </View>
            </View>
            {styleNote ? (
              <View style={styles.resultLine}>
                <Ionicons name="document-text-outline" size={18} color={colors.brandPrimary} />
                <Text style={styles.resultLabel}>Style Note</Text>
                <Text style={styles.resultValue} numberOfLines={2}>&quot;{styleNote}&quot;</Text>
              </View>
            ) : null}
            {latestFashion ? (
              <View style={{ marginTop: 8, padding: 12, backgroundColor: colors.surfaceTertiary, borderRadius: 14, gap: 6 }}>
                <Text style={[styles.eyebrow, { color: colors.brandPrimary }]}>LATEST RECOMMENDATION · {latestFashion.occasion}</Text>
                <Text style={[styles.body, { color: colors.onSurface, fontWeight: "700" }]}>{latestFashion.top}</Text>
                <Text style={styles.smallText}>{latestFashion.bottom} · {latestFashion.shoes}</Text>
              </View>
            ) : null}
            <View style={{ marginTop: 14 }}>
              <Button label="Explore Fashion" onPress={() => go("fashion")} secondary icon="shirt-outline" testID="home-cta-fashion" />
            </View>
          </View>
        ) : (
          <View style={styles.card} testID="home-style-empty-card">
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12, marginBottom: 10 }}>
              <View style={styles.iconCircle}><Ionicons name="shirt-outline" size={19} color={colors.brandPrimary} /></View>
              <Text style={styles.sectionTitle}>Define Your Fashion Style</Text>
            </View>
            <Text style={styles.body}>Select your preferred aesthetics to receive daily outfit combinations tailored to your proportions.</Text>
            <View style={{ marginTop: 14 }}>
              <Button label="Explore Fashion" onPress={() => go("fashion")} icon="shirt-outline" testID="home-cta-fashion-setup" />
            </View>
          </View>
        )}
      </View>

      {/* 5. LUCY TRY-ON CARD */}
      <View style={{ gap: 8 }}>
        <SectionTitle title="Virtual Try-On" action="Lucy 2.1" />
        <Pressable onPress={() => go("fashion")} testID="home-tryon-card">
          <LinearGradient colors={[colors.surfaceTertiary, colors.surfaceSecondary]} style={[styles.glowCard, { padding: 18, gap: 12 }]}>
            <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
              <View style={{ gap: 4, flex: 1 }}>
                <Text style={styles.eyebrow}>AI VIRTUAL TRY-ON</Text>
                <Text style={styles.title}>Try It On</Text>
                <Text style={styles.subtitle}>See how your outfit looks on you.</Text>
              </View>
              <View style={[styles.iconCircle, { width: 50, height: 50, borderRadius: 25, backgroundColor: colors.brandPrimary }]}>
                <Ionicons name="videocam" size={24} color={colors.onBrandPrimary} />
              </View>
            </View>
            <Text style={styles.body}>Upload a video and any garment to generate realistic AI video try-ons in seconds powered by Decart Lucy 2.1.</Text>
            <Button label="Try It On" onPress={() => go("fashion")} icon="videocam-outline" testID="home-cta-tryon" />
          </LinearGradient>
        </Pressable>
      </View>

      {/* 6. SAVED LOOKS */}
      <View style={{ gap: 8 }} testID="home-saved-looks-section">
        <SectionTitle title="Saved Looks" action={hasSavedLooks ? `${totalSaved} saved` : undefined} />
        {hasSavedLooks ? (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 12, paddingVertical: 4 }}>
            {savedHair.map((item) => (
              <Pressable key={item.id} onPress={() => go("appearance")} style={[styles.card, { width: 220, padding: 12, gap: 8 }]} testID={`home-saved-hair-${item.id}`}>
                <View style={{ height: 120, borderRadius: 12, overflow: "hidden", backgroundColor: colors.surfaceTertiary }}>
                  {item.image_url ? (
                    <Image source={{ uri: mediaUrl(item.image_url) || item.image_url }} style={{ width: "100%", height: "100%" }} resizeMode="cover" />
                  ) : (
                    <View style={{ flex: 1, alignItems: "center", justifyContent: "center" }}><Ionicons name="cut-outline" size={32} color={colors.brandSecondary} /></View>
                  )}
                </View>
                <View style={{ gap: 2 }}>
                  <Text style={[styles.eyebrow, { color: colors.brandSecondary }]}>HAIRSTYLE</Text>
                  <Text style={[styles.body, { fontWeight: "800", color: colors.onSurface }]} numberOfLines={1}>{item.style_title}</Text>
                  <Text style={styles.smallText} numberOfLines={1}>{item.preference}</Text>
                </View>
              </Pressable>
            ))}
            {savedTryon.map((job) => (
              <Pressable key={job.id} onPress={() => go("fashion")} style={[styles.card, { width: 220, padding: 12, gap: 8 }]} testID={`home-saved-tryon-${job.id}`}>
                <View style={{ height: 120, borderRadius: 12, overflow: "hidden", backgroundColor: colors.surfaceTertiary, alignItems: "center", justifyContent: "center" }}>
                  {job.garment_url ? (
                    <Image source={{ uri: mediaUrl(job.garment_url) || job.garment_url }} style={{ width: "100%", height: "100%" }} resizeMode="cover" />
                  ) : (
                    <Ionicons name="videocam-outline" size={32} color={colors.warning} />
                  )}
                </View>
                <View style={{ gap: 2 }}>
                  <Text style={[styles.eyebrow, { color: colors.warning }]}>VIRTUAL TRY-ON · {job.garment_slot.toUpperCase()}</Text>
                  <Text style={[styles.body, { fontWeight: "800", color: colors.onSurface }]} numberOfLines={1}>{job.preference || "Try-On Look"}</Text>
                  <Text style={styles.smallText}>{job.mode} · Completed</Text>
                </View>
              </Pressable>
            ))}
            {latestFashion ? (
              <Pressable onPress={() => go("fashion")} style={[styles.card, { width: 220, padding: 12, gap: 8 }]} testID="home-saved-fashion">
                <View style={{ height: 120, borderRadius: 12, overflow: "hidden", backgroundColor: colors.surfaceTertiary, alignItems: "center", justifyContent: "center", padding: 12 }}>
                  <Ionicons name="shirt-outline" size={36} color={colors.brandPrimary} />
                  <Text style={[styles.eyebrow, { marginTop: 8 }]}>{latestFashion.occasion}</Text>
                </View>
                <View style={{ gap: 2 }}>
                  <Text style={[styles.eyebrow, { color: colors.brandPrimary }]}>OUTFIT</Text>
                  <Text style={[styles.body, { fontWeight: "800", color: colors.onSurface }]} numberOfLines={1}>{latestFashion.top}</Text>
                  <Text style={styles.smallText} numberOfLines={1}>{latestFashion.bottom}</Text>
                </View>
              </Pressable>
            ) : null}
          </ScrollView>
        ) : (
          <View style={styles.card} testID="home-saved-looks-empty">
            <View style={{ flexDirection: "row", alignItems: "center", gap: 12, marginBottom: 10 }}>
              <View style={styles.iconCircle}><Ionicons name="bookmark-outline" size={19} color={colors.brandPrimary} /></View>
              <Text style={styles.sectionTitle}>Your saved looks will appear here.</Text>
            </View>
            <Text style={styles.body}>Save hairstyle generations, virtual try-on videos, and outfits to build your personal lookbook.</Text>
            <View style={{ marginTop: 14 }}>
              <Button label="Explore VYBE" onPress={() => go("fashion")} secondary icon="sparkles" testID="home-cta-explore-vybe" />
            </View>
          </View>
        )}
      </View>

      <Text style={[styles.smallText, { textAlign: "center", marginTop: 8 }]}>
        Personalized for you. Powered by Google Gemini AI & Lucy 2.1.
      </Text>
    </ScrollView>
  );
}

function FitnessScreen({
  profile,
  fitness,
  onSaved,
}: {
  profile: Profile;
  fitness: Fitness | null;
  onSaved: (profile: Profile, fitness: Fitness) => void;
}) {
  const styles = useStyles();
  const { colors } = useTheme();

  // Baseline Profile Inputs
  const [weight, setWeight] = useState(String(profile.weight_kg || 72));
  const [goal, setGoal] = useState(profile.goal || "Fat Loss");
  const [activity, setActivity] = useState(profile.activity_level || "Moderately Active");

  // Nutrition Target Mode
  const [mode, setMode] = useState<NutritionTargetMode>(
    fitness?.nutrition_target_mode || profile.nutrition_target_mode || "ai_recommended"
  );

  // Custom Targets State
  const initialCustomCal =
    fitness?.custom_targets?.calories ?? profile.custom_calorie_target ?? (fitness?.calories || 2100);
  const initialCustomP =
    fitness?.custom_targets?.protein_g ?? profile.custom_protein_g ?? (fitness?.protein_g || 150);
  const initialCustomC =
    fitness?.custom_targets?.carbs_g ?? profile.custom_carbs_g ?? (fitness?.carbs_g || 240);
  const initialCustomF =
    fitness?.custom_targets?.fat_g ?? profile.custom_fat_g ?? (fitness?.fat_g || 80);

  const [customCalories, setCustomCalories] = useState(String(initialCustomCal));
  const [customProtein, setCustomProtein] = useState(String(initialCustomP));
  const [customCarbs, setCustomCarbs] = useState(String(initialCustomC));
  const [customFat, setCustomFat] = useState(String(initialCustomF));

  const [logs, setLogs] = useState<WeightLog[]>([]);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");

  // Recalculation Modal State
  const [showRecalcModal, setShowRecalcModal] = useState(false);
  const [recalculating, setRecalculating] = useState(false);
  const [recalcResult, setRecalcResult] = useState<any>(null);

  useEffect(() => {
    api.weightLogs().then(setLogs).catch(() => undefined);
  }, []);

  // Live Macro Calculations
  const numCal = Number(customCalories) || 0;
  const numP = Number(customProtein) || 0;
  const numC = Number(customCarbs) || 0;
  const numF = Number(customFat) || 0;
  const liveMacroCalories = Math.round(numP * 4 + numC * 4 + numF * 9);
  const liveMacroDiff = Math.abs(liveMacroCalories - numCal);
  const isMacroMismatch =
    mode === "custom" && numCal > 0 && (liveMacroDiff > 150 || liveMacroDiff / numCal > 0.08);

  const data =
    fitness ||
    ({
      calories: 2100,
      protein_g: 150,
      carbs_g: 240,
      fat_g: 80,
      water_l: 3,
      bmi: 22.4,
      bmr: 1650,
      maintenance_calories: 2350,
      nutrition_target_mode: "ai_recommended",
      active_source: "ai_recommended",
    } as Fitness);

  const activeSource = data.active_source || data.nutrition_target_mode || mode;

  const activeCalories =
    typeof data.calories === "number" && !isNaN(data.calories)
      ? data.calories
      : typeof data.active_targets?.calories === "number" && !isNaN(data.active_targets.calories)
      ? data.active_targets.calories
      : mode === "custom" && numCal > 0
      ? numCal
      : 2100;

  const proteinG =
    typeof data.protein_g === "number" && !isNaN(data.protein_g)
      ? data.protein_g
      : typeof data.active_targets?.protein_g === "number" && !isNaN(data.active_targets.protein_g)
      ? data.active_targets.protein_g
      : mode === "custom" && numP > 0
      ? numP
      : 150;

  const carbsG =
    typeof data.carbs_g === "number" && !isNaN(data.carbs_g)
      ? data.carbs_g
      : typeof data.active_targets?.carbs_g === "number" && !isNaN(data.active_targets.carbs_g)
      ? data.active_targets.carbs_g
      : mode === "custom" && numC > 0
      ? numC
      : 240;

  const fatG =
    typeof data.fat_g === "number" && !isNaN(data.fat_g)
      ? data.fat_g
      : typeof data.active_targets?.fat_g === "number" && !isNaN(data.active_targets.fat_g)
      ? data.active_targets.fat_g
      : mode === "custom" && numF > 0
      ? numF
      : 80;

  const waterL = typeof data.water_l === "number" && !isNaN(data.water_l) ? data.water_l : 3;
  const bmiVal = data.bmi != null ? String(data.bmi) : "22.4";
  const bmrVal = data.bmr != null ? String(data.bmr) : "1,650";
  const maintVal = data.maintenance_calories != null ? String(data.maintenance_calories) : "2,350";

  // Save Baseline Profile (Weight, Goal, Activity Level)
  const saveBaseline = async () => {
    setSaving(true);
    setNotice("");
    try {
      const response = await api.updateProfile({
        weight_kg: Number(weight),
        goal,
        activity_level: activity,
        nutrition_target_mode: mode,
        ...(mode === "custom"
          ? {
              custom_calorie_target: numCal,
              custom_protein_g: numP,
              custom_carbs_g: numC,
              custom_fat_g: numF,
            }
          : {}),
      });
      onSaved({ ...profile, ...response.profile }, response.fitness);
      setNotice(
        mode === "custom"
          ? "Profile baseline and custom targets saved."
          : "Your AI recommended targets updated around your choices."
      );
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not update targets.");
    } finally {
      setSaving(false);
    }
  };

  // Switch to or Save Custom Targets
  const saveCustom = async () => {
    if (numCal < 1000 || numCal > 6000) {
      setNotice("Calorie target must be between 1,000 and 6,000 kcal.");
      return;
    }
    setSaving(true);
    setNotice("");
    try {
      const res = await api.updateNutritionTargets({
        nutrition_target_mode: "custom",
        custom_calorie_target: numCal,
        custom_protein_g: numP,
        custom_carbs_g: numC,
        custom_fat_g: numF,
      });
      setMode("custom");
      onSaved(
        {
          ...profile,
          nutrition_target_mode: "custom",
          custom_calorie_target: numCal,
          custom_protein_g: numP,
          custom_carbs_g: numC,
          custom_fat_g: numF,
        },
        res
      );
      setNotice("Custom targets saved and active.");
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not save custom targets.");
    } finally {
      setSaving(false);
    }
  };

  // Switch to AI Recommended Mode
  const switchToAIRecommended = async () => {
    setSaving(true);
    setNotice("");
    try {
      const res = await api.updateNutritionTargets({
        nutrition_target_mode: "ai_recommended",
      });
      setMode("ai_recommended");
      onSaved({ ...profile, nutrition_target_mode: "ai_recommended" }, res);
      setNotice("Switched to AI Recommended targets.");
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not switch mode.");
    } finally {
      setSaving(false);
    }
  };

  // Recalculate with AI
  const handleRecalculateAI = async () => {
    setRecalculating(true);
    setNotice("");
    try {
      const res = await api.recalculateNutritionTargets();
      setRecalcResult(res);
      setShowRecalcModal(true);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not recalculate AI targets.");
    } finally {
      setRecalculating(false);
    }
  };

  // Modal: Apply AI Recommended Targets
  const applyAITargetsFromModal = async () => {
    setShowRecalcModal(false);
    await switchToAIRecommended();
  };

  // Modal: Keep My Custom Targets
  const keepCustomTargetsFromModal = () => {
    setShowRecalcModal(false);
    setNotice("AI recalculation noted. Keeping your custom targets active.");
  };

  const log = async () => {
    try {
      const item = await api.addWeight({ weight_kg: Number(weight) });
      setLogs((items) => [...items, item]);
      setNotice("Progress saved.");
      const fitRes = await api.fitness();
      if (fitRes.fitness) {
        onSaved({ ...profile, weight_kg: item.weight_kg }, fitRes.fitness);
      }
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not save progress.");
    }
  };

  return (
    <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}>
      <Header profile={profile} title="FITNESS AI · TARGET CONTROL" />

      <View style={{ gap: 6 }}>
        <Text style={styles.title}>Nutrition & Targets</Text>
        <Text style={styles.subtitle}>
          AI suggests. You choose. VYBE adapts.
        </Text>
      </View>

      {/* Target Mode Selector Card */}
      <View style={styles.card} testID="fitness-target-mode-card">
        <Text style={styles.label}>NUTRITION TARGET CONTROL</Text>
        <View style={{ flexDirection: "row", gap: 10, marginTop: 4 }}>
          <Pressable
            testID="fitness-mode-ai"
            onPress={switchToAIRecommended}
            style={[
              styles.chip,
              { flex: 1, alignItems: "center", justifyContent: "center", minHeight: 46 },
              mode === "ai_recommended" && styles.chipActive,
            ]}
          >
            <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
              <Ionicons
                name="sparkles"
                size={16}
                color={mode === "ai_recommended" ? colors.onBrandPrimary : colors.brandPrimary}
              />
              <Text
                style={[
                  styles.chipText,
                  mode === "ai_recommended" && styles.chipTextActive,
                  { fontWeight: "800" },
                ]}
              >
                AI Recommended
              </Text>
            </View>
          </Pressable>

          <Pressable
            testID="fitness-mode-custom"
            onPress={() => setMode("custom")}
            style={[
              styles.chip,
              { flex: 1, alignItems: "center", justifyContent: "center", minHeight: 46 },
              mode === "custom" && styles.chipActive,
            ]}
          >
            <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
              <Ionicons
                name="settings-outline"
                size={16}
                color={mode === "custom" ? colors.onBrandPrimary : colors.brandTertiary}
              />
              <Text
                style={[
                  styles.chipText,
                  mode === "custom" && styles.chipTextActive,
                  { fontWeight: "800" },
                ]}
              >
                Custom Targets
              </Text>
            </View>
          </Pressable>
        </View>

        {/* Mode Explanations and Controls */}
        {mode === "ai_recommended" ? (
          <View style={{ marginTop: 14, gap: 10 }}>
            <View
              style={{
                flexDirection: "row",
                alignItems: "center",
                gap: 8,
                backgroundColor: colors.surfaceTertiary,
                padding: 12,
                borderRadius: 14,
              }}
            >
              <Ionicons name="bulb-outline" size={18} color={colors.brandSecondary} />
              <Text style={[styles.smallText, { flex: 1, color: colors.onSurfaceSecondary }]}>
                AI targets are personalized from your profile: {profile.age || 25}y,{" "}
                {profile.gender || "male"}, {profile.height_cm || 180}cm, {weight}kg, {activity},{" "}
                and {goal}.
              </Text>
            </View>

            <Button
              label="Recalculate with AI"
              onPress={handleRecalculateAI}
              loading={recalculating}
              secondary
              icon="sparkles"
              testID="fitness-recalc-ai-btn"
            />
          </View>
        ) : (
          <View style={{ marginTop: 14, gap: 12 }} testID="fitness-custom-controls">
            <View
              style={{
                flexDirection: "row",
                alignItems: "center",
                gap: 8,
                backgroundColor: colors.surfaceTertiary,
                padding: 12,
                borderRadius: 14,
              }}
            >
              <Ionicons name="lock-closed-outline" size={18} color={colors.brandPrimary} />
              <Text style={[styles.smallText, { flex: 1, color: colors.onSurfaceSecondary }]}>
                Custom targets active. Your manually configured calories and macros will not be
                overwritten by AI.
              </Text>
            </View>

            {/* Custom inputs */}
            <View style={{ gap: 10 }}>
              <Field
                label="Daily Calorie Target (kcal)"
                value={customCalories}
                onChangeText={setCustomCalories}
                keyboardType="numeric"
                placeholder="2100"
                testID="fitness-custom-calories"
              />

              <View style={styles.metricRow}>
                <View style={{ flex: 1 }}>
                  <Field
                    label="Protein (g)"
                    value={customProtein}
                    onChangeText={setCustomProtein}
                    keyboardType="numeric"
                    placeholder="150"
                    testID="fitness-custom-protein"
                  />
                </View>
                <View style={{ flex: 1 }}>
                  <Field
                    label="Carbs (g)"
                    value={customCarbs}
                    onChangeText={setCustomCarbs}
                    keyboardType="numeric"
                    placeholder="240"
                    testID="fitness-custom-carbs"
                  />
                </View>
                <View style={{ flex: 1 }}>
                  <Field
                    label="Fat (g)"
                    value={customFat}
                    onChangeText={setCustomFat}
                    keyboardType="numeric"
                    placeholder="80"
                    testID="fitness-custom-fat"
                  />
                </View>
              </View>
            </View>

            {/* Macro Consistency Calculator Card */}
            <View
              style={{
                backgroundColor: colors.surfaceTertiary,
                borderRadius: 14,
                padding: 12,
                gap: 6,
                borderWidth: 1,
                borderColor: isMacroMismatch ? colors.warning : colors.border,
              }}
              testID="fitness-macro-consistency"
            >
              <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
                <Text style={styles.eyebrow}>MACRO CONSISTENCY CALCULATOR</Text>
                <Text style={[styles.smallText, { fontWeight: "800", color: isMacroMismatch ? colors.warning : colors.brandTertiary }]}>
                  {liveMacroCalories.toLocaleString()} kcal from macros
                </Text>
              </View>

              <Text style={styles.smallText}>
                (P: {numP}g × 4) + (C: {numC}g × 4) + (F: {numF}g × 9) = {liveMacroCalories.toLocaleString()} kcal
              </Text>

              {isMacroMismatch ? (
                <View style={{ flexDirection: "row", alignItems: "center", gap: 6, marginTop: 4 }}>
                  <Ionicons name="warning-outline" size={16} color={colors.warning} />
                  <Text style={[styles.smallText, { color: colors.warning, flex: 1, fontWeight: "700" }]}>
                    Macro mismatch: Your macros sum to {liveMacroCalories.toLocaleString()} kcal, but your calorie target
                    is {numCal.toLocaleString()} kcal ({liveMacroDiff} kcal difference). Consider adjusting your macros.
                  </Text>
                </View>
              ) : (
                <View style={{ flexDirection: "row", alignItems: "center", gap: 6, marginTop: 4 }}>
                  <Ionicons name="checkmark-circle-outline" size={16} color={colors.brandTertiary} />
                  <Text style={[styles.smallText, { color: colors.brandTertiary, flex: 1 }]}>
                    Macros balanced within {liveMacroDiff} kcal of calorie target.
                  </Text>
                </View>
              )}
            </View>

            <View style={{ flexDirection: "row", gap: 10 }}>
              <View style={{ flex: 1 }}>
                <Button
                  label="Save Custom Targets"
                  onPress={saveCustom}
                  loading={saving}
                  icon="checkmark"
                  testID="fitness-save-custom-btn"
                />
              </View>
              <View style={{ flex: 1 }}>
                <Button
                  label="Recalculate AI"
                  onPress={handleRecalculateAI}
                  loading={recalculating}
                  secondary
                  icon="sparkles"
                  testID="fitness-recalc-ai-custom-btn"
                />
              </View>
            </View>
          </View>
        )}
      </View>

      {notice ? (
        <View style={styles.banner}>
          <Text style={styles.bannerText}>{notice}</Text>
        </View>
      ) : null}

      {/* Active Daily Targets Glow Card */}
      <LinearGradient
        colors={[colors.surfaceTertiary, colors.surfaceSecondary]}
        style={styles.glowCard}
      >
        <View style={{ padding: 18, flexDirection: "row", alignItems: "center", gap: 18 }}>
          <View
            style={{
              width: 118,
              height: 118,
              borderRadius: 59,
              borderWidth: 10,
              borderColor: activeSource === "custom" ? colors.brandTertiary : colors.brandPrimary,
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <Text style={styles.metricValue}>{activeCalories.toLocaleString()}</Text>
            <Text style={styles.smallText}>kcal / day</Text>
          </View>

          <View style={{ flex: 1, gap: 6 }}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
              <View
                style={[
                  styles.chip,
                  {
                    backgroundColor:
                      activeSource === "custom"
                        ? colors.brandTertiary + "22"
                        : colors.brandPrimary + "22",
                    paddingHorizontal: 8,
                    paddingVertical: 2,
                    minHeight: 22,
                    height: 22,
                  },
                ]}
              >
                <Text
                  style={[
                    styles.smallText,
                    {
                      fontSize: 10,
                      fontWeight: "800",
                      color:
                        activeSource === "custom" ? colors.brandTertiary : colors.brandPrimary,
                    },
                  ]}
                >
                  {activeSource === "custom" ? "CUSTOM ACTIVE" : "AI RECOMMENDED"}
                </Text>
              </View>
            </View>
            <Text style={styles.sectionTitle}>Active Daily Target</Text>
            <Text style={styles.body}>
              {activeSource === "custom"
                ? "Manually configured custom daily targets."
                : "A practical estimate built from your profile, goal, and movement."}
            </Text>
            <Text style={styles.eyebrow}>{data.goal || profile.goal || "Fat Loss"}</Text>
          </View>
        </View>
      </LinearGradient>

      {/* Macros & Hydration Section */}
      <SectionTitle
        title="Macros & Hydration"
        action={activeSource === "custom" ? "Custom Targets" : "Estimated"}
      />
      <View style={styles.card}>
        <Progress
          label="Protein"
          current={`${proteinG}g`}
          target={`${Math.round(proteinG * 1.4)}g`}
          value={0.71}
          color={colors.brandTertiary}
        />
        <View style={{ height: 16 }} />
        <Progress
          label="Carbs"
          current={`${carbsG}g`}
          target={`${Math.round(carbsG * 1.65)}g`}
          value={0.6}
          color={colors.warning}
        />
        <View style={{ height: 16 }} />
        <Progress
          label="Fat"
          current={`${fatG}g`}
          target={`${Math.round(fatG * 1.3)}g`}
          value={0.65}
          color={colors.brandPrimary}
        />
        <View style={{ height: 16 }} />
        <Progress
          label="Water"
          current={`${waterL}L`}
          target={`${Math.max(4, Math.round(waterL + 1))}L`}
          value={0.75}
          color={colors.brandSecondary}
        />
      </View>

      {/* Key Metrics Section */}
      <SectionTitle title="Key Metrics" />
      <View style={styles.metricRow}>
        <View style={styles.metric}>
          <Ionicons name="analytics" size={17} color={colors.brandTertiary} />
          <Text style={styles.metricValue}>{bmiVal}</Text>
          <Text style={styles.metricLabel}>BMI</Text>
        </View>
        <View style={styles.metric}>
          <Ionicons name="flame" size={17} color={colors.warning} />
          <Text style={styles.metricValue}>{bmrVal}</Text>
          <Text style={styles.metricLabel}>BMR</Text>
        </View>
        <View style={styles.metric}>
          <Ionicons name="speedometer" size={17} color={colors.brandPrimary} />
          <Text style={styles.metricValue}>{maintVal}</Text>
          <Text style={styles.metricLabel}>Maintenance</Text>
        </View>
      </View>

      {/* Profile Baseline & Goals Card */}
      <View style={styles.card}>
        <Text style={styles.sectionTitle}>Profile Baseline & Goal</Text>
        <Text style={[styles.body, { marginBottom: 12 }]}>
          Your baseline measurements used for AI calculations.
        </Text>

        <Text style={styles.label}>Primary Goal</Text>
        <View style={styles.chipWrap}>
          {GOALS.map((item) => (
            <Chip key={item} label={item} active={goal === item} onPress={() => setGoal(item)} />
          ))}
        </View>

        <View style={{ marginTop: 16 }}>
          <Text style={styles.label}>Activity Level</Text>
          <View style={styles.chipWrap}>
            {ACTIVITIES.slice(0, 4).map((item) => (
              <Chip
                key={item}
                label={item}
                active={activity === item}
                onPress={() => setActivity(item)}
              />
            ))}
          </View>
        </View>

        <View style={{ marginTop: 15 }}>
          <Field
            label="Current Weight (kg)"
            value={weight}
            onChangeText={setWeight}
            keyboardType="numeric"
            testID="fitness-weight-input"
          />
        </View>

        <View style={{ marginTop: 14 }}>
          <Button
            label="Update Profile & Baseline"
            onPress={saveBaseline}
            loading={saving}
            icon="sync"
            testID="fitness-update-button"
          />
        </View>
      </View>

      {/* Weight Progress & Logging */}
      <View style={styles.card}>
        <SectionTitle
          title="Weight Progress"
          action={logs.length ? `${logs.length} logs` : undefined}
        />
        <Text style={styles.body}>
          {logs.length
            ? `Current ${logs[logs.length - 1].weight_kg} kg · Starting ${logs[0].weight_kg} kg`
            : "Start tracking your progress with your first weigh-in."}
        </Text>
        <WeightChart logs={logs} goal={profile.goal} />
        {logs.length ? (
          <View style={{ marginTop: 10 }}>
            {logs
              .slice(-4)
              .reverse()
              .map((item) => (
                <View key={item.id} style={styles.settingsRow}>
                  <Ionicons name="trending-down" size={18} color={colors.brandTertiary} />
                  <Text style={styles.body}>{item.logged_date}</Text>
                  <Text style={[styles.body, { marginLeft: "auto", fontWeight: "800" }]}>
                    {item.weight_kg} kg
                  </Text>
                </View>
              ))}
          </View>
        ) : null}
        <View style={{ marginTop: 10 }}>
          <Button
            label="Log today's weight"
            onPress={log}
            secondary
            icon="add"
            testID="fitness-log-weight-button"
          />
        </View>
      </View>

      {/* Recalculation Modal */}
      <Modal
        visible={showRecalcModal}
        transparent
        animationType="fade"
        onRequestClose={() => setShowRecalcModal(false)}
      >
        <View
          style={{
            flex: 1,
            backgroundColor: "rgba(0,0,0,0.75)",
            justifyContent: "center",
            padding: 20,
          }}
        >
          <View style={[styles.card, { gap: 14, maxWidth: 500, alignSelf: "center", width: "100%" }]}>
            <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
              <View style={styles.iconCircle}>
                <Ionicons name="sparkles" size={20} color={colors.brandPrimary} />
              </View>
              <View style={{ flex: 1 }}>
                <Text style={styles.sectionTitle}>AI Targets Recalculated</Text>
                <Text style={styles.smallText}>
                  Based on your latest profile & baseline measurements
                </Text>
              </View>
            </View>

            {recalcResult?.ai_recommended_targets ? (
              <View
                style={{
                  backgroundColor: colors.surfaceTertiary,
                  padding: 14,
                  borderRadius: 16,
                  gap: 8,
                }}
              >
                <View style={{ flexDirection: "row", justifyContent: "space-between" }}>
                  <Text style={styles.body}>Recommended Calories:</Text>
                  <Text style={[styles.body, { fontWeight: "800", color: colors.brandPrimary }]}>
                    {recalcResult.ai_recommended_targets.calories.toLocaleString()} kcal / day
                  </Text>
                </View>
                <View style={{ flexDirection: "row", justifyContent: "space-between" }}>
                  <Text style={styles.body}>Protein:</Text>
                  <Text style={[styles.body, { fontWeight: "800" }]}>
                    {recalcResult.ai_recommended_targets.protein_g}g
                  </Text>
                </View>
                <View style={{ flexDirection: "row", justifyContent: "space-between" }}>
                  <Text style={styles.body}>Carbohydrates:</Text>
                  <Text style={[styles.body, { fontWeight: "800" }]}>
                    {recalcResult.ai_recommended_targets.carbs_g}g
                  </Text>
                </View>
                <View style={{ flexDirection: "row", justifyContent: "space-between" }}>
                  <Text style={styles.body}>Fat:</Text>
                  <Text style={[styles.body, { fontWeight: "800" }]}>
                    {recalcResult.ai_recommended_targets.fat_g}g
                  </Text>
                </View>
                <View style={{ flexDirection: "row", justifyContent: "space-between" }}>
                  <Text style={styles.body}>Maintenance / BMR:</Text>
                  <Text style={styles.smallText}>
                    {recalcResult.ai_recommended_targets.maintenance_calories} kcal /{" "}
                    {recalcResult.ai_recommended_targets.bmr} kcal
                  </Text>
                </View>
              </View>
            ) : null}

            <Text style={styles.body}>
              Would you like to switch to these AI recommended targets or keep your custom targets?
            </Text>

            <View style={{ gap: 8, marginTop: 4 }}>
              <Button
                label="Use AI Targets"
                onPress={applyAITargetsFromModal}
                icon="checkmark"
                testID="fitness-modal-use-ai-btn"
              />
              <Button
                label="Keep My Custom Targets"
                onPress={keepCustomTargetsFromModal}
                secondary
                testID="fitness-modal-keep-custom-btn"
              />
            </View>
          </View>
        </View>
      </Modal>

      {/* Medical Safety Disclaimer */}
      <Text style={[styles.smallText, { textAlign: "center", marginTop: 4 }]}>
        Nutrition targets are estimates for fitness planning and are not medical advice.
      </Text>
    </ScrollView>
  );
}

const AVAILABLE_BRANDS = [
  "Minimalist",
  "Cetaphil",
  "The Derma Co",
  "Dot & Key",
  "Plum",
  "CeraVe",
  "Bioderma",
  "Re'equil",
  "Foxtale",
  "COSRX",
  "Sebamed",
  "The Ordinary",
];

const BUDGET_TIERS = [
  { id: "budget", label: "Budget (<₹500)" },
  { id: "mid_range", label: "Mid-Range (₹500-₹1200)" },
  { id: "premium", label: "Premium (₹1200+)" },
  { id: "any", label: "Any Budget" },
];

const COMPLEXITY_TIERS = [
  { id: "minimal", label: "Minimal (3 steps: Cleanse, Moisturize, SPF)" },
  { id: "balanced", label: "Balanced (4 steps: +Serum)" },
  { id: "advanced", label: "Advanced (5 steps: +Treatment)" },
];

function AppearanceScreen({ profile }: { profile: Profile }) {
  const styles = useStyles();
  const { colors } = useTheme();
  const [image, setImage] = useState<string | undefined>();
  const [base64, setBase64] = useState<string | undefined>();
  const [refImage, setRefImage] = useState<string | undefined>();
  const [refBase64, setRefBase64] = useState<string | undefined>();
  const [analysis, setAnalysis] = useState<AppearanceAnalysis | null>(null);
  const [preference, setPreference] = useState(profile.hairstyle_preference || "Long hair wolf cut");
  const [busy, setBusy] = useState(false);
  const [stage, setStage] = useState(0);
  const [message, setMessage] = useState("");
  const [look, setLook] = useState<HairstyleLook | null>(null);
  const [generatingLook, setGeneratingLook] = useState(false);
  const [lookStage, setLookStage] = useState(0);
  const [lookSaved, setLookSaved] = useState(false);
  const [lookMessage, setLookMessage] = useState("");

  // Skincare preferences state
  const [showPreferences, setShowPreferences] = useState(false);
  const [budget, setBudget] = useState<string>(profile.skincare_preferences?.budget || "budget");
  const [fragrancePref, setFragrancePref] = useState<string>(profile.skincare_preferences?.fragrance_preference || "fragrance_free");
  const [complexity, setComplexity] = useState<string>(profile.skincare_preferences?.routine_complexity || "balanced");
  const [selectedBrands, setSelectedBrands] = useState<string[]>(
    profile.skincare_preferences?.preferred_brands || ["Minimalist", "Cetaphil", "Dot & Key"]
  );
  const [avoidedIngredientsStr, setAvoidedIngredientsStr] = useState<string>(
    (profile.skincare_preferences?.avoided_ingredients || []).join(", ")
  );
  const [savingPrefs, setSavingPrefs] = useState(false);
  const [prefsMessage, setPrefsMessage] = useState("");

  // Dermatologist search state
  const [dermatologists, setDermatologists] = useState<DermatologistClinic[]>([]);
  const [searchingDerm, setSearchingDerm] = useState(false);
  const [cityQuery, setCityQuery] = useState("");
  const [dermDisclaimer, setDermDisclaimer] = useState("");
  const [dermMessage, setDermMessage] = useState("");
  const [hasSearchedDerm, setHasSearchedDerm] = useState(false);

  const stageLabels = [
    "Uploading photo",
    "Analyzing skin barrier & tone",
    "Assessing cosmetic characteristics",
    "Curating catalog match & routine",
    "Skin intelligence ready",
  ];
  const lookStages = [
    "Uploading portrait",
    "Preserving facial identity",
    "Styling look with Google Gemini",
    "Fine-tuning hair texture & volume",
    "Preview ready",
  ];

  const HAIRSTYLE_PRESETS = [
    "Long hair wolf cut",
    "Textured modern crop",
    "Curtain bangs & flow",
    "Korean textured perm",
    "Side-part taper fade",
    "Layered shag",
    "Buzz fade with texture",
  ];

  useEffect(() => {
    api.latestAppearance().then((data) => data && setAnalysis(data)).catch(() => undefined);
  }, []);

  const pick = async () => {
    setMessage("");
    const permission = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!permission.granted) { setMessage("Allow photo access to upload a private photo."); return; }
    const result = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ImagePicker.MediaTypeOptions.Images, allowsEditing: true, quality: 0.75, base64: true });
    if (!result.canceled && result.assets[0]) {
      setImage(result.assets[0].uri);
      setBase64(result.assets[0].base64 || undefined);
      setAnalysis(null);
    }
  };

  const pickRef = async () => {
    setLookMessage("");
    const permission = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!permission.granted) { setLookMessage("Allow photo access to upload an inspiration photo."); return; }
    const result = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ImagePicker.MediaTypeOptions.Images, allowsEditing: true, quality: 0.75, base64: true });
    if (!result.canceled && result.assets[0]) {
      setRefImage(result.assets[0].uri);
      setRefBase64(result.assets[0].base64 || undefined);
    }
  };

  const removeRef = () => {
    setRefImage(undefined);
    setRefBase64(undefined);
  };

  const analyze = async (useDemo = false) => {
    setBusy(true); setMessage(""); setStage(1);
    const stageTimer = setInterval(() => setStage((current) => Math.min(current + 1, 4)), 800);
    try {
      const result = await api.analyzeAppearance(useDemo ? undefined : base64);
      setStage(5);
      setAnalysis(result);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Something went wrong while analyzing your photo.");
    } finally {
      clearInterval(stageTimer);
      setBusy(false);
      setTimeout(() => setStage(0), 800);
    }
  };

  const savePreferences = async () => {
    setSavingPrefs(true);
    setPrefsMessage("");
    const avoidedList = avoidedIngredientsStr
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    try {
      const res = await api.updateSkinPreferences({
        budget,
        fragrance_preference: fragrancePref,
        routine_complexity: complexity,
        preferred_brands: selectedBrands,
        avoided_ingredients: avoidedList,
      });
      if (analysis) {
        setAnalysis({
          ...analysis,
          recommended_products: res.recommended_products,
          preferences: res.preferences,
        });
      }
      setPrefsMessage("Preferences updated & products re-curated!");
      setTimeout(() => setPrefsMessage(""), 3000);
    } catch (err) {
      setPrefsMessage(err instanceof Error ? err.message : "Failed to update preferences.");
    } finally {
      setSavingPrefs(false);
    }
  };

  const searchDermatologists = async (useGps = true) => {
    setSearchingDerm(true);
    setDermMessage("");
    try {
      let lat: number | undefined;
      let lng: number | undefined;
      let query: string | undefined = cityQuery.trim() || undefined;

      if (useGps) {
        query = undefined;
        if (typeof navigator !== "undefined" && navigator.geolocation) {
          try {
            const pos = await new Promise<GeolocationPosition>((resolve, reject) => {
              navigator.geolocation.getCurrentPosition(resolve, reject, { timeout: 4000, enableHighAccuracy: true });
            });
            lat = pos.coords.latitude;
            lng = pos.coords.longitude;
          } catch (e) {
            setDermMessage("GPS location access was unavailable. Please search by entering your city name below.");
            setSearchingDerm(false);
            return;
          }
        } else {
          setDermMessage("Geolocation is not supported on this device. Please search by entering your city name below.");
          setSearchingDerm(false);
          return;
        }
      }

      const res = await api.getNearbyDermatologists({
        lat,
        lng,
        query,
        radius_km: 25,
      });
      setDermatologists(res.results || []);
      setDermDisclaimer(res.disclaimer || "");
      setHasSearchedDerm(true);
      if (!res.results || res.results.length === 0) {
        setDermMessage("No verified clinics found for this location. Try searching a nearby major city.");
      }
    } catch (err) {
      setDermMessage(err instanceof Error ? err.message : "Could not find nearby clinics. Please search by city name.");
    } finally {
      setSearchingDerm(false);
    }
  };

  const generateLook = async () => {
    if (!preference.trim()) {
      setLookMessage("Please enter a hairstyle preference.");
      return;
    }
    setGeneratingLook(true);
    setLookMessage("");
    setLookSaved(false);
    setLookStage(1);
    const timer = setInterval(() => setLookStage((curr) => Math.min(curr + 1, 3)), 1100);

    try {
      const res = await api.generateHairstyleLook({
        user_image_base64: base64,
        preference: preference.trim(),
        reference_image_base64: refBase64,
        face_shape: analysis?.face_shape,
        gender: profile.gender,
      });
      setLookStage(4);
      setLook(res);
      if (res.source === "demo") {
        setLookMessage("Gemini image preview generated with high-contrast studio mode.");
      }
    } catch (err) {
      setLookMessage(err instanceof Error ? err.message : "Image generation unavailable. Your hairstyle recommendation is still available.");
    } finally {
      clearInterval(timer);
      setGeneratingLook(false);
      setTimeout(() => setLookStage(0), 1000);
    }
  };

  const saveLook = async () => {
    if (!look) return;
    try {
      await api.saveHairstyleLook(look.id);
      setLookSaved(true);
    } catch (err) {
      setLookMessage("Could not save this look. Please try again.");
    }
  };

  const displayImageUri = look ? (look.image_base64 || mediaUrl(look.image_url)) : null;

  const sp = analysis?.skin_profile;
  const isError = analysis?.analysis_mode === "error" || analysis?.mode === "ERROR";
  const isDemo = analysis?.analysis_mode === "demo" || analysis?.mode === "DEMO MODE";
  const modeLabel = isDemo ? "Demo Preview" : "AI Analysis";

  // Strict UI priority: professional_review > uncertain > routine
  const isProfessionalReview = !isError && (
    analysis?.skin_analysis_status === "professional_review" ||
    analysis?.professional_review_recommended === true ||
    analysis?.routine_level === "professional_review" ||
    analysis?.visible_concern_severity === "significant"
  );

  const isUncertain = !isError && !isProfessionalReview && (
    analysis?.skin_analysis_status === "uncertain" ||
    sp?.skin_type === "Uncertain" ||
    (sp?.confidence !== undefined && sp.confidence < 0.5) ||
    analysis?.visible_concern_severity === "uncertain"
  );

  const isRoutine = !isError && !isProfessionalReview && !isUncertain;

  const status = isProfessionalReview
    ? "professional_review"
    : isUncertain
    ? "uncertain"
    : "routine";

  return <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}>
    <Header profile={profile} title="SKIN & APPEARANCE AI" />
    <View style={{ gap: 6 }}>
      <Text style={styles.title}>AI Skin Intelligence & Look Studio</Text>
      <Text style={styles.subtitle}>
        Vision-powered cosmetic skin profile, routine builder, non-hallucinated product curation, and hairstyle studio with Google Gemini.
      </Text>
    </View>

    {/* MANDATORY MEDICAL DISCLAIMER BANNER */}
    <View style={[styles.card, { borderColor: colors.borderStrong, backgroundColor: colors.surfaceTertiary, padding: 14 }]}>
      <View style={{ flexDirection: "row", alignItems: "flex-start", gap: 10 }}>
        <Ionicons name="shield-checkmark" size={20} color={colors.brandPrimary} />
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={[styles.smallText, { fontWeight: "800", color: colors.onSurface }]}>Medical Safety & Cosmetic Scope Notice</Text>
          <Text style={styles.smallText}>
            VYBE provides cosmetic skin appearance observations and skincare product curation for educational purposes only. VYBE does not provide medical diagnosis, treatment, or prescription advice. Always consult a qualified dermatologist for skin health concerns.
          </Text>
        </View>
      </View>
    </View>

    {/* PORTRAIT UPLOAD & FACE ANALYSIS CARD */}
    <View style={styles.card}>
      <SectionTitle title="Your face portrait" action="Vision Anchor" />
      <View style={styles.imageBox}>
        {image ? (
          <View style={{ width: "100%", height: "100%" }}>
            <Image source={{ uri: image }} style={styles.image} resizeMode="cover" accessibilityLabel="Selected private appearance photo" />
            <Pressable onPress={pick} testID="appearance-replace-button" style={{ position: "absolute", zIndex: 2, right: 12, top: 12 }}>
              <Text style={[styles.smallText, { backgroundColor: colors.surfaceSecondary, padding: 7, borderRadius: 10 }]}>Replace photo</Text>
            </Pressable>
          </View>
        ) : (
          <Pressable onPress={pick} testID="appearance-pick-button" style={{ alignItems: "center" }}>
            <Ionicons name="scan-outline" size={36} color={colors.brandSecondary} />
            <Text style={styles.uploadText}>Choose your portrait photo</Text>
            <Text style={styles.smallText}>Used to analyze skin cosmetic attributes and generate hair previews.</Text>
          </Pressable>
        )}
      </View>

      {stage > 0 ? <View style={{ marginTop: 14, gap: 2 }}>{stageLabels.map((label, index) => {
        const active = index < stage;
        const current = index === stage - 1;
        return <View style={styles.stageRow} key={label}>
          <View style={[styles.stageDot, active && styles.stageDotActive]}>{active ? <Ionicons name={current && busy ? "sync" : "checkmark"} size={12} color={colors.onBrandPrimary} /> : null}</View>
          <Text style={[styles.stageText, active && styles.stageTextActive]}>{label}...</Text>
        </View>;
      })}</View> : null}

      {image ? (
        <Button label="Analyze skin & appearance" onPress={() => analyze(false)} loading={busy} icon="scan" testID="appearance-analyze-button" />
      ) : (
        <View style={{ gap: 10 }}>
          <Button label="Select photo" onPress={pick} secondary icon="image" testID="appearance-select-photo-button" />
          <Button label="Use demo scan" onPress={() => analyze(true)} loading={busy} icon="sparkles" testID="appearance-demo-scan-button" />
        </View>
      )}

      {isError ? (
        <View style={[styles.banner, { borderColor: colors.error, backgroundColor: colors.surfaceTertiary, marginTop: 12, gap: 10 }]} testID="appearance-error-card">
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
            <Ionicons name="alert-circle-outline" size={20} color={colors.error} />
            <Text style={[styles.body, { color: colors.onSurface, fontWeight: "700", flex: 1 }]}>
              {analysis?.error_message || "AI skin analysis is temporarily unavailable."}
            </Text>
          </View>
          <Button label="Try again" onPress={() => analyze(false)} secondary icon="refresh" testID="appearance-retry-button" />
        </View>
      ) : message ? (
        <View style={styles.banner}>
          <Text style={styles.bannerText}>{message}</Text>
          <Button label="Try again" onPress={() => analyze(!base64)} secondary icon="refresh" testID="appearance-retry-button" />
        </View>
      ) : null}
    </View>

    {/* AI SKIN PROFILE CARD */}
    {analysis && sp && !isError ? (
      <View style={styles.card} testID="skin-profile-card">
        <View style={styles.sectionRow}>
          <Text style={styles.sectionTitle}>Your AI Skin Profile</Text>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
            <Text style={[styles.eyebrow, { color: colors.brandPrimary }]} testID="skin-confidence-badge">
              {Math.round((sp.confidence || 0.85) * 100)}% Confidence
            </Text>
            <Text style={styles.eyebrow} testID="skin-mode-badge">{modeLabel}</Text>
          </View>
        </View>

        {isUncertain ? (
          <View style={[styles.banner, { borderColor: colors.warning, backgroundColor: colors.surfaceTertiary, marginVertical: 8, gap: 10 }]} testID="skin-uncertain-card">
            <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
              <Ionicons name="sunny-outline" size={20} color={colors.warning} />
              <View style={{ flex: 1 }}>
                <Text style={[styles.body, { color: colors.warning, fontWeight: "900" }]}>
                  Skin Analysis Uncertain
                </Text>
                <Text style={[styles.smallText, { marginTop: 2 }]}>
                  Image contrast was low, blurred, or lighting was ambiguous. For the most accurate cosmetic assessment, please retake your photo in bright, diffused natural daylight.
                </Text>
              </View>
            </View>
            <Button
              label="Retake Photo (Natural Daylight)"
              onPress={pick}
              secondary
              icon="camera-reverse-outline"
              testID="skin-retake-photo-button"
            />
          </View>
        ) : null}

        {/* Structured Grid of Observations */}
        <View style={{ marginTop: 8 }}>
          {[
            ["Skin Type", sp.skin_type, "water-outline"],
            ["Tone & Undertone", `${sp.skin_tone} · ${sp.undertone}`, "color-palette-outline"],
            ["Oiliness Level", sp.oiliness, "flame-outline"],
            ["Dryness Level", sp.dryness, "leaf-outline"],
            ["Visible Texture", sp.visible_texture, "finger-print-outline"],
            ["Pores Appearance", sp.pores, "apps-outline"],
            ["Visible Redness", sp.redness, "heart-outline"],
            ["Blemish-Prone Appearance", sp.blemish_prone_appearance, "sparkles-outline"],
            ["Tone Uniformity", sp.uneven_tone, "contrast-outline"],
          ].map(([label, value, icon]) => (
            <View style={{ paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: colors.divider, gap: 4 }} key={label}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
                <View style={styles.iconCircle}>
                  <Ionicons name={icon as keyof typeof Ionicons.glyphMap} size={17} color={colors.brandSecondary} />
                </View>
                <Text style={[styles.resultLabel, { fontWeight: "800", color: colors.onSurface, fontSize: 13 }]}>{label}</Text>
                <Text style={[styles.body, { fontWeight: "700", color: colors.onSurface, textAlign: "right", flex: 1 }]}>{value}</Text>
              </View>
            </View>
          ))}
        </View>

        {analysis.analysis_notes ? (
          <View style={{ marginTop: 14, padding: 12, borderRadius: 14, backgroundColor: colors.surfaceTertiary }}>
            <Text style={[styles.smallText, { fontWeight: "800", color: colors.onSurface, marginBottom: 4 }]}>Observation Summary</Text>
            <Text style={styles.body}>{analysis.analysis_notes}</Text>
          </View>
        ) : null}
      </View>
    ) : null}

    {/* VISIBLE CONCERNS & ROUTINE LEVEL CARD */}
    {analysis ? (
      <View style={styles.card}>
        <View style={styles.sectionRow}>
          <Text style={styles.sectionTitle}>Visible Cosmetic Concerns</Text>
          <View
            style={[
              styles.chip,
              {
                backgroundColor: isProfessionalReview ? colors.error : isUncertain ? colors.warning : colors.brandSecondary,
                borderColor: isProfessionalReview ? colors.error : isUncertain ? colors.warning : colors.brandSecondary,
                minHeight: 28,
                paddingHorizontal: 10,
              },
            ]}
            testID="skin-routine-level-badge"
          >
            <Text style={[styles.smallText, { color: "#ffffff", fontWeight: "900" }]}>
              {isProfessionalReview ? "Professional Review Recommended" : isUncertain ? "Uncertain Quality" : "Basic Routine"}
            </Text>
          </View>
        </View>

        <View style={[styles.chipWrap, { marginTop: 10 }]}>
          {analysis.visible_concerns.map((concern, idx) => (
            <View key={idx} style={[styles.chip, { backgroundColor: colors.surfaceTertiary }]}>
              <Text style={styles.smallText}>• {concern}</Text>
            </View>
          ))}
        </View>

        {isProfessionalReview ? (
          <View style={[styles.banner, { marginTop: 12, borderColor: colors.brandPrimary }]}>
            <Text style={styles.bannerText}>
              VYBE noticed significant visible skin changes that may benefit from evaluation by a qualified dermatologist before introducing active cosmetic treatments.
            </Text>
          </View>
        ) : null}
      </View>
    ) : null}

    {/* DERMATOLOGIST ESCALATION / CLINIC FINDER (PROMINENTLY SHOWN ON-DEMAND FOR SIGNIFICANT CONCERNS) */}
    {analysis && isProfessionalReview ? (
      <View style={[styles.card, { borderColor: colors.brandPrimary }]} testID="dermatologist-finder-card">
        <SectionTitle title="Consider a Professional Review" action="Dermatology Finder" />
        <Text style={styles.subtitle}>
          VYBE noticed significant visible skin changes that may benefit from evaluation by a qualified dermatologist.
        </Text>

        <View style={{ marginTop: 12, gap: 10 }}>
          <Button
            label={searchingDerm ? "Locating nearby clinics..." : "📍 Find Dermatologists Near Me"}
            onPress={() => searchDermatologists(true)}
            loading={searchingDerm}
            icon="location"
            testID="dermatologist-gps-button"
          />

          {/* Manual City / Area Search */}
          <View style={{ flexDirection: "row", gap: 8, alignItems: "center" }}>
            <View style={{ flex: 1 }}>
              <TextInput
                value={cityQuery}
                onChangeText={setCityQuery}
                placeholder="Or enter city / area (e.g. Gwalior, Mumbai)"
                placeholderTextColor={colors.muted}
                style={styles.input}
                testID="dermatologist-city-input"
              />
            </View>
            <Button
              label="Search"
              onPress={() => searchDermatologists(false)}
              secondary
              loading={searchingDerm}
              icon="search"
              testID="dermatologist-search-button"
            />
          </View>

          <Text style={[styles.smallText, { color: colors.muted }]}>
            🔒 Privacy Notice: Location coordinates are used solely on-demand to calculate clinic distance and are never stored or sent to AI.
          </Text>
        </View>

        {dermMessage ? (
          <View style={[styles.banner, { marginTop: 10 }]}>
            <Text style={styles.bannerText}>{dermMessage}</Text>
          </View>
        ) : null}

        {/* Empty State when searched but 0 results */}
        {hasSearchedDerm && dermatologists.length === 0 ? (
          <View style={{ marginTop: 14, padding: 14, borderRadius: 14, backgroundColor: colors.surfaceTertiary, alignItems: "center", gap: 6 }}>
            <Ionicons name="location-outline" size={24} color={colors.muted} />
            <Text style={[styles.body, { fontWeight: "800", color: colors.onSurface, textAlign: "center" }]}>
              No verified clinics found for this location
            </Text>
            <Text style={[styles.smallText, { textAlign: "center" }]}>
              Try searching a nearby major city (e.g. Gwalior, Mumbai, Bengaluru, Delhi, Pune).
            </Text>
          </View>
        ) : null}

        {/* Clinic Results */}
        {hasSearchedDerm && dermatologists.length > 0 ? (
          <View style={{ marginTop: 14, gap: 12 }}>
            <Text style={[styles.label, { color: colors.onSurface }]}>Verified Dermatology Clinics ({dermatologists.length})</Text>
            {dermatologists.map((clinic) => (
              <View
                key={clinic.id}
                style={{
                  padding: 14,
                  borderRadius: 16,
                  backgroundColor: colors.surfaceTertiary,
                  borderWidth: 1,
                  borderColor: colors.border,
                  gap: 6,
                }}
              >
                <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start" }}>
                  <View style={{ flex: 1 }}>
                    <Text style={[styles.body, { fontWeight: "900", color: colors.onSurface }]}>{clinic.name}</Text>
                    {clinic.doctor_name ? (
                      <Text style={[styles.smallText, { color: colors.brandPrimary, fontWeight: "700" }]}>{clinic.doctor_name}</Text>
                    ) : null}
                  </View>
                  <View style={{ flexDirection: "row", alignItems: "center", gap: 4 }}>
                    <Ionicons name="star" size={15} color={colors.warning} />
                    <Text style={[styles.smallText, { fontWeight: "900", color: colors.onSurface }]}>{clinic.rating}</Text>
                    <Text style={[styles.smallText, { color: colors.muted }]}>({clinic.review_count})</Text>
                  </View>
                </View>

                <Text style={styles.smallText}>📍 {clinic.address}</Text>

                {clinic.distance_km !== undefined ? (
                  <Text style={[styles.smallText, { color: colors.brandSecondary, fontWeight: "800" }]}>
                    🚗 ~{clinic.distance_km} km away
                  </Text>
                ) : null}

                <View style={{ flexDirection: "row", gap: 8, marginTop: 8 }}>
                  {clinic.phone ? (
                    <View style={{ flex: 1 }}>
                      <Button
                        label="Call Clinic"
                        onPress={() => Linking.openURL(`tel:${clinic.phone}`).catch(() => undefined)}
                        secondary
                        icon="call-outline"
                      />
                    </View>
                  ) : null}
                  {clinic.website ? (
                    <View style={{ flex: 1 }}>
                      <Button
                        label="Website / Directions"
                        onPress={() => Linking.openURL(clinic.website || "").catch(() => undefined)}
                        secondary
                        icon="globe-outline"
                      />
                    </View>
                  ) : null}
                </View>
              </View>
            ))}
          </View>
        ) : null}
      </View>
    ) : null}

    {/* PERSONALIZED AM & PM ROUTINE */}
    {analysis?.care_routine ? (
      <View style={styles.card} testID="skin-care-routine-card">
        <SectionTitle title="Personalized Daily Care Routine" action="AM & PM" />
        <Text style={styles.subtitle}>Curated cosmetic steps calibrated to support and maintain your skin barrier.</Text>

        {/* AM Routine */}
        <View style={{ marginTop: 14 }}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8, marginBottom: 8 }}>
            <Ionicons name="sunny" size={20} color={colors.warning} />
            <Text style={[styles.sectionTitle, { fontSize: 16 }]}>Morning Routine (AM)</Text>
          </View>
          <View style={{ gap: 8 }}>
            {analysis.care_routine.am.map((step, idx) => (
              <View key={idx} style={{ padding: 12, borderRadius: 14, backgroundColor: colors.surfaceTertiary, gap: 4 }}>
                <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
                  <Text style={[styles.smallText, { color: colors.brandPrimary, fontWeight: "900" }]}>STEP {idx + 1} · {step.step || "CARE"}</Text>
                  <Text style={[styles.smallText, { color: colors.muted }]}>Morning</Text>
                </View>
                <Text style={[styles.body, { fontWeight: "800", color: colors.onSurface }]}>{step.title}</Text>
                <Text style={styles.smallText}>{step.detail}</Text>
              </View>
            ))}
          </View>
        </View>

        {/* PM Routine */}
        <View style={{ marginTop: 18 }}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8, marginBottom: 8 }}>
            <Ionicons name="moon" size={20} color={colors.brandSecondary} />
            <Text style={[styles.sectionTitle, { fontSize: 16 }]}>Night Routine (PM)</Text>
          </View>
          <View style={{ gap: 8 }}>
            {analysis.care_routine.pm.map((step, idx) => (
              <View key={idx} style={{ padding: 12, borderRadius: 14, backgroundColor: colors.surfaceTertiary, gap: 4 }}>
                <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
                  <Text style={[styles.smallText, { color: colors.brandSecondary, fontWeight: "900" }]}>STEP {idx + 1} · {step.step || "CARE"}</Text>
                  <Text style={[styles.smallText, { color: colors.muted }]}>Evening</Text>
                </View>
                <Text style={[styles.body, { fontWeight: "800", color: colors.onSurface }]}>{step.title}</Text>
                <Text style={styles.smallText}>{step.detail}</Text>
              </View>
            ))}
          </View>
        </View>
      </View>
    ) : null}

    {/* CURATED PRODUCTS SECTION */}
    {analysis?.recommended_products && analysis.recommended_products.length > 0 ? (
      <View style={styles.card} testID="products-carousel-card">
        <View style={styles.sectionRow}>
          <Text style={styles.sectionTitle}>Products Matched For You</Text>
          <Text style={[styles.eyebrow, { color: colors.brandPrimary }]}>Verified Catalog</Text>
        </View>
        <Text style={styles.subtitle}>
          Strictly matched from our verified catalog for your skin type and budget. Gemini analyzes; backend catalog guarantees real items.
        </Text>

        <View style={{ marginTop: 14, gap: 14 }}>
          {analysis.recommended_products.map((prod) => (
            <View
              key={prod.id}
              style={{
                borderRadius: 16,
                backgroundColor: colors.surfaceTertiary,
                borderWidth: 1,
                borderColor: colors.border,
                padding: 14,
                gap: 10,
              }}
            >
              <View style={{ flexDirection: "row", gap: 12 }}>
                <Image
                  source={{ uri: prod.image_url }}
                  style={{ width: 75, height: 75, borderRadius: 12, backgroundColor: colors.surfaceSecondary }}
                  resizeMode="cover"
                />
                <View style={{ flex: 1, gap: 4 }}>
                  <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
                    <Text style={[styles.smallText, { color: colors.brandPrimary, fontWeight: "900", textTransform: "uppercase" }]}>
                      {prod.brand} · {prod.category}
                    </Text>
                    <Text style={[styles.body, { fontWeight: "900", color: colors.onSurface }]}>₹{prod.price_inr}</Text>
                  </View>
                  <Text style={[styles.body, { fontWeight: "800", color: colors.onSurface }]}>{prod.name}</Text>
                  <Text style={styles.smallText}>Actives: {prod.key_ingredients.slice(0, 3).join(" · ")}</Text>
                </View>
              </View>

              {prod.why_recommended ? (
                <View style={{ backgroundColor: colors.surfaceSecondary, padding: 10, borderRadius: 10 }}>
                  <Text style={[styles.smallText, { fontWeight: "800", color: colors.brandSecondary, marginBottom: 2 }]}>
                    Why VYBE Recommends This:
                  </Text>
                  <Text style={styles.smallText}>{prod.why_recommended}</Text>
                </View>
              ) : null}

              <View style={{ flexDirection: "row", gap: 8, alignItems: "center", marginTop: 4 }}>
                <View style={{ flex: 1 }}>
                  <Button
                    label="View / Buy Product"
                    onPress={() => {
                      const targetUrl = prod.link_details?.url || prod.purchase_url;
                      if (targetUrl) Linking.openURL(targetUrl).catch(() => undefined);
                    }}
                    secondary
                    icon="open-outline"
                    testID={`product-buy-button-${prod.id}`}
                  />
                </View>
              </View>
            </View>
          ))}
        </View>

        {/* Affiliate Disclosure Footer */}
        <View style={{ marginTop: 14, padding: 10, borderRadius: 12, backgroundColor: colors.surfaceSecondary }}>
          <Text style={[styles.smallText, { color: colors.muted, textAlign: "center" }]}>
            {analysis.affiliate_disclosure ||
              "VYBE may earn a commission on qualifying purchases made through affiliate links at no extra cost to you. Product recommendations are selected solely on skin profile suitability."}
          </Text>
        </View>
      </View>
    ) : null}

    {/* CUSTOMIZE SKINCARE PREFERENCES TOGGLE CARD */}
    <View style={styles.card}>
      <Pressable
        onPress={() => setShowPreferences(!showPreferences)}
        style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}
        testID="preferences-toggle-button"
      >
        <View style={{ flex: 1, gap: 2 }}>
          <Text style={styles.sectionTitle}>Skincare Preferences</Text>
          <Text style={styles.smallText}>Budget tier, fragrance, complexity & avoided ingredients.</Text>
        </View>
        <Ionicons name={showPreferences ? "chevron-up" : "chevron-down"} size={22} color={colors.onSurface} />
      </Pressable>

      {showPreferences ? (
        <View style={{ marginTop: 16, gap: 14 }}>
          {/* Budget */}
          <View>
            <Text style={styles.label}>Budget Tier</Text>
            <View style={styles.chipWrap}>
              {BUDGET_TIERS.map((tier) => (
                <Chip
                  key={tier.id}
                  label={tier.label}
                  active={budget === tier.id}
                  onPress={() => setBudget(tier.id)}
                />
              ))}
            </View>
          </View>

          {/* Fragrance */}
          <View>
            <Text style={styles.label}>Fragrance Preference</Text>
            <View style={styles.chipWrap}>
              {[
                { id: "fragrance_free", label: "Fragrance-Free Only" },
                { id: "no_preference", label: "No Preference" },
              ].map((f) => (
                <Chip
                  key={f.id}
                  label={f.label}
                  active={fragrancePref === f.id}
                  onPress={() => setFragrancePref(f.id)}
                />
              ))}
            </View>
          </View>

          {/* Routine Complexity */}
          <View>
            <Text style={styles.label}>Routine Complexity</Text>
            <View style={styles.chipWrap}>
              {COMPLEXITY_TIERS.map((c) => (
                <Chip
                  key={c.id}
                  label={c.label}
                  active={complexity === c.id}
                  onPress={() => setComplexity(c.id)}
                />
              ))}
            </View>
          </View>

          {/* Preferred Brands */}
          <View>
            <Text style={styles.label}>Preferred Brands</Text>
            <View style={styles.chipWrap}>
              {AVAILABLE_BRANDS.map((brand) => {
                const active = selectedBrands.includes(brand);
                return (
                  <Chip
                    key={brand}
                    label={brand}
                    active={active}
                    onPress={() =>
                      setSelectedBrands((curr) =>
                        active ? curr.filter((b) => b !== brand) : [...curr, brand]
                      )
                    }
                  />
                );
              })}
            </View>
          </View>

          {/* Avoided Ingredients */}
          <View>
            <Field
              label="Avoided Ingredients (comma separated)"
              value={avoidedIngredientsStr}
              onChangeText={setAvoidedIngredientsStr}
              placeholder="e.g. salicylic acid, fragrance, retinol"
            />
          </View>

          <Button
            label="Save & Re-Curate Products"
            onPress={savePreferences}
            loading={savingPrefs}
            icon="save-outline"
            testID="preferences-save-button"
          />

          {prefsMessage ? (
            <Text style={[styles.smallText, { color: colors.brandPrimary, textAlign: "center" }]}>
              {prefsMessage}
            </Text>
          ) : null}
        </View>
      ) : null}
    </View>

    {/* VISUAL HAIRSTYLE GENERATOR SECTION */}
    <View style={styles.card}>
      <SectionTitle title="Hairstyle Studio" action="Gemini Visual AI" />
      <Text style={styles.subtitle}>Choose or type a cut. Gemini generates an actual visual preview with your exact facial identity.</Text>

      {/* Preset Chips */}
      <Text style={[styles.label, { marginTop: 14 }]}>Popular styles</Text>
      <View style={styles.chipWrap}>
        {HAIRSTYLE_PRESETS.map((preset) => (
          <Chip
            key={preset}
            label={preset}
            active={preference.toLowerCase() === preset.toLowerCase()}
            onPress={() => setPreference(preset)}
            testID={`hairstyle-preset-${preset.toLowerCase().replace(/[^a-z0-9]/g, "-")}`}
          />
        ))}
      </View>

      {/* Custom Preference Input */}
      <View style={{ marginTop: 14 }}>
        <Field
          label="Your style preference"
          value={preference}
          onChangeText={setPreference}
          placeholder="e.g. Long hair wolf cut with textured layers..."
          multiline
          testID="hairstyle-preference-input"
        />
      </View>

      {/* Optional Style Inspiration Photo Picker */}
      <View style={{ marginTop: 12 }}>
        <Text style={styles.label}>Style inspiration photo (Optional)</Text>
        {refImage ? (
          <View style={{ flexDirection: "row", alignItems: "center", gap: 12, backgroundColor: colors.surfaceTertiary, padding: 10, borderRadius: 14, borderWidth: 1, borderColor: colors.border }}>
            <Image source={{ uri: refImage }} style={{ width: 60, height: 60, borderRadius: 10 }} resizeMode="cover" />
            <View style={{ flex: 1 }}>
              <Text style={[styles.smallText, { fontWeight: "800", color: colors.onSurface }]}>Style reference active</Text>
              <Text style={styles.smallText}>Haircut style will be adapted to your face.</Text>
            </View>
            <Pressable onPress={removeRef} style={{ padding: 8 }}>
              <Ionicons name="trash-outline" size={20} color={colors.error} />
            </Pressable>
          </View>
        ) : (
          <Button
            label="Add style inspiration photo"
            onPress={pickRef}
            secondary
            icon="camera-outline"
            testID="hairstyle-ref-photo-button"
          />
        )}
      </View>

      {/* Progress Stage Tracker */}
      {lookStage > 0 ? (
        <View style={{ marginTop: 14, gap: 2 }}>
          {lookStages.map((lbl, idx) => {
            const isDone = idx < lookStage;
            const isCurr = idx === lookStage - 1;
            return (
              <View style={styles.stageRow} key={lbl}>
                <View style={[styles.stageDot, isDone && styles.stageDotActive]}>
                  {isDone ? <Ionicons name={isCurr && generatingLook ? "sync" : "checkmark"} size={12} color={colors.onBrandPrimary} /> : null}
                </View>
                <Text style={[styles.stageText, isDone && styles.stageTextActive]}>{lbl}...</Text>
              </View>
            );
          })}
        </View>
      ) : null}

      {/* Primary CTA */}
      <View style={{ marginTop: 16 }}>
        <Button
          label={generatingLook ? "Styling your look..." : "✨ Generate My Look"}
          onPress={generateLook}
          loading={generatingLook}
          icon="sparkles"
          testID="hairstyle-generate-look-button"
        />
      </View>

      {lookMessage ? (
        <View style={[styles.banner, { marginTop: 10, borderColor: colors.brandPrimary }]}>
          <Text style={styles.bannerText}>{lookMessage}</Text>
        </View>
      ) : null}
    </View>

    {/* "YOUR HAIRSTYLE PREVIEW" CARD */}
    {look && displayImageUri ? (
      <View style={[styles.card, { borderColor: colors.brandPrimary }]} testID="hairstyle-preview-card">
        <View style={styles.sectionRow}>
          <Text style={styles.sectionTitle}>Your Hairstyle Preview</Text>
          <Text style={[styles.eyebrow, { color: colors.brandPrimary }]}>{look.mode} · PREVIEW</Text>
        </View>
        <Text style={[styles.subtitle, { marginBottom: 12 }]}>{look.style_title}</Text>

        {/* Large Visual Image Preview */}
        <View style={[styles.imageBox, { height: 320, borderColor: colors.brandPrimary, borderWidth: 2 }]}>
          <Image
            source={{ uri: displayImageUri }}
            style={styles.image}
            resizeMode="cover"
            accessibilityLabel={`Generated hairstyle look preview for ${look.style_title}`}
            testID="hairstyle-preview-image"
          />
        </View>

        {/* Action Buttons: Regenerate, Try Another, Save */}
        <View style={{ flexDirection: "row", gap: 8, marginTop: 14 }}>
          <View style={{ flex: 1 }}>
            <Button
              label="Regenerate"
              onPress={generateLook}
              secondary
              loading={generatingLook}
              icon="refresh"
              testID="hairstyle-regenerate-button"
            />
          </View>
          <View style={{ flex: 1 }}>
            <Button
              label={lookSaved ? "Saved ✓" : "Save Look"}
              onPress={saveLook}
              secondary={!lookSaved}
              icon={lookSaved ? "bookmark" : "bookmark-outline"}
              testID="hairstyle-save-look-button"
            />
          </View>
        </View>

        {/* Haircut Breakdown */}
        {look.breakdown && look.breakdown.length > 0 ? (
          <View style={{ marginTop: 16 }}>
            <Text style={[styles.label, { color: colors.onSurface }]}>Haircut Breakdown</Text>
            {look.breakdown.map((item: string, idx: number) => (
              <View key={idx} style={{ flexDirection: "row", alignItems: "flex-start", gap: 10, marginTop: 6 }}>
                <View style={[styles.iconCircle, { width: 24, height: 24, borderRadius: 12, backgroundColor: colors.surfaceTertiary }]}>
                  <Ionicons name="cut" size={13} color={colors.brandSecondary} />
                </View>
                <Text style={[styles.body, { flex: 1 }]}>{item}</Text>
              </View>
            ))}
          </View>
        ) : null}

        {/* Styling Tips */}
        {look.styling_tips && look.styling_tips.length > 0 ? (
          <View style={{ marginTop: 16 }}>
            <Text style={[styles.label, { color: colors.onSurface }]}>Daily Styling Tips</Text>
            {look.styling_tips.map((tip: string, idx: number) => (
              <View key={idx} style={{ flexDirection: "row", alignItems: "flex-start", gap: 10, marginTop: 6 }}>
                <View style={[styles.iconCircle, { width: 24, height: 24, borderRadius: 12, backgroundColor: colors.surfaceTertiary }]}>
                  <Text style={{ fontSize: 11, fontWeight: "900", color: colors.brandPrimary }}>{idx + 1}</Text>
                </View>
                <Text style={[styles.body, { flex: 1 }]}>{tip}</Text>
              </View>
            ))}
          </View>
        ) : null}

        {/* Recommended Products */}
        {look.recommended_products && look.recommended_products.length > 0 ? (
          <View style={{ marginTop: 16 }}>
            <Text style={[styles.label, { color: colors.onSurface }]}>Recommended Products</Text>
            <View style={styles.chipWrap}>
              {look.recommended_products.map((prod: string, idx: number) => (
                <View key={idx} style={[styles.chip, { backgroundColor: colors.surfaceTertiary }]}>
                  <Text style={styles.smallText}>🧴 {prod}</Text>
                </View>
              ))}
            </View>
          </View>
        ) : null}

        {/* Why it works */}
        {look.why_it_works ? (
          <View style={{ marginTop: 16, padding: 12, borderRadius: 14, backgroundColor: colors.surfaceTertiary }}>
            <Text style={[styles.smallText, { fontWeight: "800", color: colors.onSurface, marginBottom: 4 }]}>Why It Suits Your Face</Text>
            <Text style={styles.body}>{look.why_it_works}</Text>
          </View>
        ) : null}
      </View>
    ) : null}
  </ScrollView>;
}


function FashionScreen({ profile, onProfileUpdate }: { profile: Profile; onProfileUpdate: (profile: Profile) => void }) {
  const styles = useStyles();
  const { colors } = useTheme();
  const [selected, setSelected] = useState<string[]>(profile.styles || []);
  const [note, setNote] = useState(profile.style_note || "");
  const [occasion, setOccasion] = useState("College");
  const [result, setResult] = useState<FashionRecommendation | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const generate = async () => { setBusy(true); setMessage(""); try { const next = await api.fashion({ styles: selected, style_note: note, occasion }); setResult(next); onProfileUpdate({ ...profile, styles: selected, style_note: note }); } catch (err) { setMessage(err instanceof Error ? err.message : "Could not generate your recommendation."); } finally { setBusy(false); } };
  return <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}><Header profile={profile} title="FASHION AI" /><View style={{ gap: 6 }}><Text style={styles.title}>Your style. Your rules.</Text><Text style={styles.subtitle}>AI suggests a direction. Your preference decides the outfit.</Text></View>
    <View style={styles.card}><SectionTitle title="Style suggestions" action={`${selected.length} selected`} /><View style={styles.chipWrap}>{STYLES.map((item) => <Chip key={item} label={item} active={selected.includes(item)} onPress={() => setSelected((items) => items.includes(item) ? items.filter((value) => value !== item) : [...items, item])} testID={`fashion-style-chip-${item.toLowerCase().replace(/\s+/g, "-")}`} />)}</View><View style={{ marginTop: 16 }}><Field label="Your style note" value={note} onChangeText={setNote} placeholder="I prefer oversized streetwear, but not extremely baggy..." multiline testID="fashion-note-input" /></View><Text style={[styles.label, { marginTop: 2 }]}>Occasion</Text><ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>{OCCASIONS.map((item) => <Chip key={item} label={item} active={occasion === item} onPress={() => setOccasion(item)} testID={`fashion-occasion-chip-${item.toLowerCase()}`} />)}</ScrollView><Button label="Generate my outfit" onPress={generate} loading={busy} icon="sparkles" testID="fashion-generate-button" />{message ? <Text style={[styles.smallText, { color: colors.error }]}>{message}</Text> : null}</View>
    {result ? <View style={styles.card} testID="fashion-result-card"><View style={styles.sectionRow}><Text style={styles.sectionTitle}>Personalized outfit</Text><Text style={styles.eyebrow}>{result.mode}</Text></View><Text style={[styles.subtitle, { marginTop: 5 }]}>{result.style_match} · {result.occasion}</Text>{[["Top", result.top, "shirt"], ["Bottom", result.bottom, "layers"], ["Shoes", result.shoes, "footsteps"], ["Accessories", result.accessories, "sparkles"], ["Colors", result.colors, "color-palette"]].map(([label, value, icon]) => <View style={{ paddingVertical: 12, borderBottomWidth: 1, borderBottomColor: colors.divider, gap: 8 }} key={label}><View style={{ flexDirection: "row", alignItems: "center", gap: 11 }}><View style={styles.iconCircle}><Ionicons name={icon as keyof typeof Ionicons.glyphMap} size={18} color={colors.brandPrimary} /></View><Text style={[styles.resultLabel, { fontWeight: "800", color: colors.onSurface, fontSize: 13 }]}>{label}</Text></View><Text style={[styles.body, { marginLeft: 47 }]}>{value}</Text></View>)}<Text style={[styles.body, { marginTop: 15 }]}>{result.explanation}</Text><View style={[styles.metricRow, { marginTop: 15 }]}>{Object.entries(result.signals).map(([key, value]) => <View style={styles.metric} key={key}><Text style={styles.metricLabel}>{key.replace("_", " ").toUpperCase()}</Text><Text style={[styles.body, { color: colors.success, marginTop: 5, fontWeight: "800" }]}>{value}</Text></View>)}</View></View> : <View style={styles.card}><Ionicons name="shirt-outline" size={28} color={colors.brandPrimary} /><Text style={[styles.sectionTitle, { marginTop: 10 }]}>No outfit yet</Text><Text style={styles.body}>Tell VYBE what you like. Your first recommendation will adapt to it.</Text></View>}
    <VirtualTryOn profile={profile} />
  </ScrollView>;
}

function ProfileScreen({
  profile,
  user,
  onProfileUpdate,
  onEdit,
  onLogout,
  onSettings,
  go,
}: {
  profile: Profile;
  user: User;
  onProfileUpdate: (profile: Profile, fitness?: Fitness) => void;
  onEdit: () => void;
  onLogout: () => void;
  onSettings: () => void;
  go: (tab: Tab) => void;
}) {
  const styles = useStyles();
  const { colors } = useTheme();
  const [fullData, setFullData] = useState<FullProfileResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [editingSection, setEditingSection] = useState<string | null>(null);
  const [draft, setDraft] = useState<Profile>({ ...profile });
  const [personalizationEnabled, setPersonalizationEnabled] = useState<boolean>(
    profile.personalization_enabled !== false
  );
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");

  const loadFullProfile = async () => {
    try {
      setLoading(true);
      const res = await api.getProfile();
      setFullData(res);
      if (res.profile) {
        setDraft({ ...res.profile });
        setPersonalizationEnabled(res.profile.personalization_enabled !== false);
      }
    } catch {
      // Non-blocking fallback
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadFullProfile();
  }, [user.id]);

  const setField = (key: keyof Profile, value: any) => {
    setDraft((prev) => ({ ...prev, [key]: value }));
  };

  const handleTogglePersonalization = async (val: boolean) => {
    setPersonalizationEnabled(val);
    setField("personalization_enabled", val);
    try {
      const res = await api.updatePersonalization({ personalization_enabled: val });
      onProfileUpdate(res.profile);
      setNotice(val ? "AI personalization is active across VYBE." : "Personalization paused. AI will use only explicit request inputs.");
    } catch {
      setNotice("Could not update personalization toggle.");
    }
  };

  const saveSection = async () => {
    setSaving(true);
    setNotice("");
    try {
      const res = await api.updateProfile(draft);
      onProfileUpdate(res.profile, res.fitness);
      setEditingSection(null);
      setNotice("Profile section saved.");
      loadFullProfile();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Failed to save profile section.");
    } finally {
      setSaving(false);
    }
  };

  const handleResetPersonalization = async () => {
    setSaving(true);
    try {
      const res = await api.resetPersonalization();
      onProfileUpdate(res.profile);
      setDraft(res.profile);
      setPersonalizationEnabled(true);
      setNotice("Personalization preferences reset to neutral defaults.");
      loadFullProfile();
    } catch {
      setNotice("Could not reset personalization data.");
    } finally {
      setSaving(false);
    }
  };

  const currentProfile = fullData?.profile || profile;
  const currentFitness = fullData?.fitness;
  const savedContent = fullData?.full_profile?.saved_content;
  const stylesText = (currentProfile.preferred_styles || currentProfile.styles)?.length
    ? (currentProfile.preferred_styles || currentProfile.styles)!.join(" · ")
    : "No styles selected";

  const totalSaved =
    (savedContent?.saved_hairstyles?.length || 0) +
    (savedContent?.saved_tryons?.length || 0) +
    (savedContent?.saved_outfits?.length || 0) +
    (savedContent?.saved_skincare_routines?.length || 0);

  return (
    <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}>
      <Header profile={currentProfile} title="MY VYBE PROFILE" />

      {/* User Header & Avatar */}
      <View style={{ alignItems: "center", gap: 8 }}>
        <View style={[styles.avatar, { width: 74, height: 74, borderRadius: 37 }]}>
          <Text style={[styles.avatarText, { fontSize: 28 }]}>{(currentProfile.name || "V").slice(0, 1).toUpperCase()}</Text>
        </View>
        <Text style={styles.title}>{currentProfile.name || "Your VYBE Profile"}</Text>
        <Text style={styles.subtitle}>{currentProfile.age || "—"}y · {currentProfile.height_cm || "—"}cm · {currentProfile.weight_kg || "—"}kg</Text>
        <Text style={styles.smallText}>{user.email}</Text>
      </View>

      {/* Master Personalization Card */}
      <LinearGradient colors={[colors.surfaceTertiary, colors.surfaceSecondary]} style={[styles.glowCard, { padding: 16, gap: 10 }]}>
        <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 10, flex: 1 }}>
            <Ionicons name="sparkles" size={22} color={colors.brandPrimary} />
            <View style={{ flex: 1 }}>
              <Text style={styles.sectionTitle}>AI Personalization</Text>
              <Text style={styles.smallText}>Use my VYBE profile for recommendations</Text>
            </View>
          </View>
          <Toggle value={personalizationEnabled} onChange={handleTogglePersonalization} testID="profile-personalization-toggle" />
        </View>
        <Text style={[styles.body, { fontSize: 13 }]}>
          {personalizationEnabled
            ? "Active · Gemini uses your saved profile & preferences for seamless guidance across fitness, hair, skin, and fashion."
            : "Paused · AI will only use inputs explicitly entered in each request."}
        </Text>
      </LinearGradient>

      {notice ? (
        <View style={styles.banner}>
          <Text style={styles.bannerText}>{notice}</Text>
        </View>
      ) : null}

      {/* 1. BASIC INFORMATION */}
      <View style={styles.card} testID="profile-section-basic">
        <View style={styles.sectionRow}>
          <SectionTitle title="1. Basic Information" />
          {editingSection !== "basic" ? (
            <Pressable onPress={() => { setDraft({ ...currentProfile }); setEditingSection("basic"); }} testID="profile-edit-basic-btn">
              <Text style={{ color: colors.brandPrimary, fontSize: 13, fontWeight: "800" }}>Edit</Text>
            </Pressable>
          ) : null}
        </View>
        {editingSection === "basic" ? (
          <View style={{ gap: 12, marginTop: 8 }}>
            <Field label="Name" value={draft.name || ""} onChangeText={(v) => setField("name", v)} placeholder="Your name" testID="profile-input-name" />
            <View style={styles.metricRow}>
              <View style={{ flex: 1 }}>
                <Field label="Age" value={String(draft.age || "")} onChangeText={(v) => setField("age", Number(v.replace(/[^0-9]/g, "")) || 0)} keyboardType="numeric" placeholder="21" testID="profile-input-age" />
              </View>
              <View style={{ flex: 1 }}>
                <Field label="Gender" value={draft.gender || ""} onChangeText={(v) => setField("gender", v)} placeholder="Male" testID="profile-input-gender" />
              </View>
            </View>
            <View style={styles.metricRow}>
              <View style={{ flex: 1 }}>
                <Field label="Height (cm)" value={String(draft.height_cm || "")} onChangeText={(v) => setField("height_cm", Number(v.replace(/[^0-9.]/g, "")) || 0)} keyboardType="numeric" placeholder="180" testID="profile-input-height" />
              </View>
              <View style={{ flex: 1 }}>
                <Field label="Weight (kg)" value={String(draft.weight_kg || "")} onChangeText={(v) => setField("weight_kg", Number(v.replace(/[^0-9.]/g, "")) || 0)} keyboardType="numeric" placeholder="72" testID="profile-input-weight" />
              </View>
            </View>
            <View style={{ flexDirection: "row", gap: 10, marginTop: 4 }}>
              <View style={{ flex: 1 }}>
                <Button label="Save" onPress={saveSection} loading={saving} icon="checkmark" testID="profile-save-basic-btn" />
              </View>
              <View style={{ flex: 1 }}>
                <Button label="Cancel" onPress={() => setEditingSection(null)} secondary testID="profile-cancel-basic-btn" />
              </View>
            </View>
          </View>
        ) : (
          <View style={{ marginTop: 6 }}>
            <View style={styles.resultLine}><Ionicons name="person-outline" size={18} color={colors.brandPrimary} /><Text style={styles.resultLabel}>Full Name</Text><Text style={styles.resultValue}>{currentProfile.name || "—"}</Text></View>
            <View style={styles.resultLine}><Ionicons name="calendar-outline" size={18} color={colors.brandPrimary} /><Text style={styles.resultLabel}>Age & Gender</Text><Text style={styles.resultValue}>{currentProfile.age ? `${currentProfile.age}y` : "—"} · {currentProfile.gender || "—"}</Text></View>
            <View style={styles.resultLine}><Ionicons name="body-outline" size={18} color={colors.brandPrimary} /><Text style={styles.resultLabel}>Height & Weight</Text><Text style={styles.resultValue}>{currentProfile.height_cm ? `${currentProfile.height_cm}cm` : "—"} · {currentProfile.weight_kg ? `${currentProfile.weight_kg}kg` : "—"}</Text></View>
          </View>
        )}
      </View>

      {/* 2. FITNESS */}
      <View style={styles.card} testID="profile-section-fitness">
        <View style={styles.sectionRow}>
          <SectionTitle title="2. Fitness" />
          {editingSection !== "fitness" ? (
            <Pressable onPress={() => { setDraft({ ...currentProfile }); setEditingSection("fitness"); }} testID="profile-edit-fitness-btn">
              <Text style={{ color: colors.brandPrimary, fontSize: 13, fontWeight: "800" }}>Edit</Text>
            </Pressable>
          ) : null}
        </View>
        {editingSection === "fitness" ? (
          <View style={{ gap: 12, marginTop: 8 }}>
            <Text style={styles.label}>Primary Goal</Text>
            <View style={styles.chipWrap}>
              {GOALS.map((g) => (
                <Chip key={g} label={g} active={draft.goal === g} onPress={() => setField("goal", g)} />
              ))}
            </View>

            <Text style={styles.label}>Activity Level</Text>
            <View style={styles.chipWrap}>
              {ACTIVITIES.slice(0, 4).map((a) => (
                <Chip key={a} label={a} active={draft.activity_level === a} onPress={() => setField("activity_level", a)} />
              ))}
            </View>

            <Text style={styles.label}>Nutrition Target Mode</Text>
            <View style={{ flexDirection: "row", gap: 10 }}>
              <Pressable
                onPress={() => setField("nutrition_target_mode", "ai_recommended")}
                style={[
                  styles.chip,
                  { flex: 1, alignItems: "center", justifyContent: "center", minHeight: 40 },
                  (!draft.nutrition_target_mode || draft.nutrition_target_mode === "ai_recommended") && styles.chipActive,
                ]}
              >
                <Text
                  style={[
                    styles.chipText,
                    (!draft.nutrition_target_mode || draft.nutrition_target_mode === "ai_recommended") && styles.chipTextActive,
                    { fontWeight: "800" },
                  ]}
                >
                  AI Recommended
                </Text>
              </Pressable>

              <Pressable
                onPress={() => setField("nutrition_target_mode", "custom")}
                style={[
                  styles.chip,
                  { flex: 1, alignItems: "center", justifyContent: "center", minHeight: 40 },
                  draft.nutrition_target_mode === "custom" && styles.chipActive,
                ]}
              >
                <Text
                  style={[
                    styles.chipText,
                    draft.nutrition_target_mode === "custom" && styles.chipTextActive,
                    { fontWeight: "800" },
                  ]}
                >
                  Custom Targets
                </Text>
              </Pressable>
            </View>

            {draft.nutrition_target_mode === "custom" ? (
              <View style={{ gap: 10, padding: 12, backgroundColor: colors.surfaceTertiary, borderRadius: 14 }}>
                <Field
                  label="Custom Daily Calories (kcal)"
                  value={draft.custom_calorie_target ? String(draft.custom_calorie_target) : ""}
                  onChangeText={(v) => setField("custom_calorie_target", Number(v.replace(/[^0-9.]/g, "")) || 0)}
                  keyboardType="numeric"
                  placeholder="2100"
                  testID="profile-input-custom-calories"
                />
                <View style={styles.metricRow}>
                  <View style={{ flex: 1 }}>
                    <Field
                      label="Protein (g)"
                      value={draft.custom_protein_g ? String(draft.custom_protein_g) : ""}
                      onChangeText={(v) => setField("custom_protein_g", Number(v.replace(/[^0-9.]/g, "")) || 0)}
                      keyboardType="numeric"
                      placeholder="150"
                    />
                  </View>
                  <View style={{ flex: 1 }}>
                    <Field
                      label="Carbs (g)"
                      value={draft.custom_carbs_g ? String(draft.custom_carbs_g) : ""}
                      onChangeText={(v) => setField("custom_carbs_g", Number(v.replace(/[^0-9.]/g, "")) || 0)}
                      keyboardType="numeric"
                      placeholder="240"
                    />
                  </View>
                  <View style={{ flex: 1 }}>
                    <Field
                      label="Fat (g)"
                      value={draft.custom_fat_g ? String(draft.custom_fat_g) : ""}
                      onChangeText={(v) => setField("custom_fat_g", Number(v.replace(/[^0-9.]/g, "")) || 0)}
                      keyboardType="numeric"
                      placeholder="80"
                    />
                  </View>
                </View>
              </View>
            ) : null}

            <Field
              label="Current Weight (kg)"
              value={String(draft.weight_kg || "")}
              onChangeText={(v) => setField("weight_kg", Number(v.replace(/[^0-9.]/g, "")) || 0)}
              keyboardType="numeric"
              testID="profile-fitness-weight-input"
            />
            <Field
              label="Fitness Preferences / Notes"
              value={draft.fitness_preferences?.join(", ") || ""}
              onChangeText={(v) => setField("fitness_preferences", v.split(",").map((s) => s.trim()).filter(Boolean))}
              placeholder="High Protein, Strength Training"
            />
            <View style={{ flexDirection: "row", gap: 10, marginTop: 4 }}>
              <View style={{ flex: 1 }}><Button label="Save" onPress={saveSection} loading={saving} icon="checkmark" testID="profile-save-fitness-btn" /></View>
              <View style={{ flex: 1 }}><Button label="Cancel" onPress={() => setEditingSection(null)} secondary testID="profile-cancel-fitness-btn" /></View>
            </View>
          </View>
        ) : (
          <View style={{ marginTop: 6 }}>
            <View style={styles.resultLine}><Ionicons name="flame-outline" size={18} color={colors.warning} /><Text style={styles.resultLabel}>Primary Goal</Text><Text style={styles.resultValue}>{currentProfile.goal || "Not set"}</Text></View>
            <View style={styles.resultLine}><Ionicons name="fitness-outline" size={18} color={colors.brandTertiary} /><Text style={styles.resultLabel}>Activity Level</Text><Text style={styles.resultValue}>{currentProfile.activity_level || "Not set"}</Text></View>
            <View style={styles.resultLine}>
              <Ionicons name="settings-outline" size={18} color={colors.brandPrimary} />
              <Text style={styles.resultLabel}>Target Mode</Text>
              <Text style={[styles.resultValue, { color: currentProfile.nutrition_target_mode === "custom" ? colors.brandTertiary : colors.brandPrimary }]}>
                {currentProfile.nutrition_target_mode === "custom" ? "Custom Targets Active" : "AI Recommended"}
              </Text>
            </View>
            <View style={styles.resultLine}><Ionicons name="speedometer-outline" size={18} color={colors.brandPrimary} /><Text style={styles.resultLabel}>Active Daily Calories</Text><Text style={styles.resultValue}>{currentFitness?.calories ? `${currentFitness.calories.toLocaleString()} kcal` : "—"}</Text></View>
            {currentFitness ? (
              <View style={styles.resultLine}><Ionicons name="analytics-outline" size={18} color={colors.brandTertiary} /><Text style={styles.resultLabel}>BMI / Macros</Text><Text style={styles.resultValue}>BMI {currentFitness.bmi} · P: {currentFitness.protein_g}g · C: {currentFitness.carbs_g}g · F: {currentFitness.fat_g}g</Text></View>
            ) : null}
            {currentProfile.custom_calorie_target ? (
              <View style={styles.resultLine}>
                <Ionicons name="options-outline" size={18} color={colors.brandSecondary} />
                <Text style={styles.resultLabel}>Saved Custom Targets</Text>
                <Text style={styles.resultValue}>
                  {currentProfile.custom_calorie_target} kcal (P: {currentProfile.custom_protein_g || 0}g, C: {currentProfile.custom_carbs_g || 0}g, F: {currentProfile.custom_fat_g || 0}g)
                </Text>
              </View>
            ) : null}
          </View>
        )}
      </View>

      {/* 3. APPEARANCE & SKIN */}
      <View style={styles.card} testID="profile-section-appearance">
        <View style={styles.sectionRow}>
          <SectionTitle title="3. Appearance & Skin" />
          {editingSection !== "appearance" ? (
            <Pressable onPress={() => { setDraft({ ...currentProfile }); setEditingSection("appearance"); }} testID="profile-edit-appearance-btn">
              <Text style={{ color: colors.brandPrimary, fontSize: 13, fontWeight: "800" }}>Edit</Text>
            </Pressable>
          ) : null}
        </View>
        {editingSection === "appearance" ? (
          <View style={{ gap: 12, marginTop: 8 }}>
            <Text style={styles.label}>Skin Type</Text>
            <View style={styles.chipWrap}>
              {SKIN_TYPES.map((t) => (
                <Chip key={t} label={t} active={draft.skin_type === t} onPress={() => setField("skin_type", t)} />
              ))}
            </View>
            <Text style={styles.label}>Skin Tone</Text>
            <View style={styles.chipWrap}>
              {SKIN_TONES.map((t) => (
                <Chip key={t} label={t} active={draft.skin_tone === t} onPress={() => setField("skin_tone", t)} />
              ))}
            </View>
            <Text style={styles.label}>Undertone</Text>
            <View style={styles.chipWrap}>
              {UNDERTONES.map((u) => (
                <Chip key={u} label={u} active={draft.undertone === u} onPress={() => setField("undertone", u)} />
              ))}
            </View>
            <Text style={styles.label}>Routine Complexity</Text>
            <View style={styles.chipWrap}>
              {["minimal", "balanced", "advanced"].map((c) => (
                <Chip
                  key={c}
                  label={c.toUpperCase()}
                  active={draft.skincare_preferences?.routine_complexity === c}
                  onPress={() =>
                    setDraft((prev) => ({
                      ...prev,
                      skincare_preferences: { ...(prev.skincare_preferences || {}), routine_complexity: c },
                    }))
                  }
                />
              ))}
            </View>
            <View style={{ flexDirection: "row", gap: 10, marginTop: 4 }}>
              <View style={{ flex: 1 }}><Button label="Save" onPress={saveSection} loading={saving} icon="checkmark" testID="profile-save-appearance-btn" /></View>
              <View style={{ flex: 1 }}><Button label="Cancel" onPress={() => setEditingSection(null)} secondary testID="profile-cancel-appearance-btn" /></View>
            </View>
          </View>
        ) : (
          <View style={{ marginTop: 6 }}>
            <View style={styles.resultLine}><Ionicons name="sparkles-outline" size={18} color={colors.brandSecondary} /><Text style={styles.resultLabel}>Skin Type</Text><Text style={styles.resultValue}>{currentProfile.skin_type || "Combination"}</Text></View>
            <View style={styles.resultLine}><Ionicons name="color-palette-outline" size={18} color={colors.brandSecondary} /><Text style={styles.resultLabel}>Tone & Undertone</Text><Text style={styles.resultValue}>{currentProfile.skin_tone ? `${currentProfile.skin_tone}${currentProfile.undertone ? ` · ${currentProfile.undertone}` : ""}` : "Medium · Warm"}</Text></View>
            <View style={styles.resultLine}><Ionicons name="layers-outline" size={18} color={colors.brandPrimary} /><Text style={styles.resultLabel}>Routine Level</Text><Text style={styles.resultValue}>{(currentProfile.skincare_preferences?.routine_complexity || "balanced").toUpperCase()}</Text></View>
          </View>
        )}
      </View>

      {/* 4. HAIR */}
      <View style={styles.card} testID="profile-section-hair">
        <View style={styles.sectionRow}>
          <SectionTitle title="4. Hair" />
          {editingSection !== "hair" ? (
            <Pressable onPress={() => { setDraft({ ...currentProfile }); setEditingSection("hair"); }} testID="profile-edit-hair-btn">
              <Text style={{ color: colors.brandPrimary, fontSize: 13, fontWeight: "800" }}>Edit</Text>
            </Pressable>
          ) : null}
        </View>
        {editingSection === "hair" ? (
          <View style={{ gap: 12, marginTop: 8 }}>
            <Text style={styles.label}>Hair Texture</Text>
            <View style={styles.chipWrap}>
              {HAIR_TEXTURES.map((t) => (
                <Chip key={t} label={t} active={(draft.hair_texture || draft.hair_type) === t} onPress={() => { setField("hair_texture", t); setField("hair_type", t); }} />
              ))}
            </View>
            <Text style={styles.label}>Length</Text>
            <View style={styles.chipWrap}>
              {HAIR_LENGTHS.map((l) => (
                <Chip key={l} label={l} active={draft.hair_length === l} onPress={() => setField("hair_length", l)} />
              ))}
            </View>
            <Text style={styles.label}>Thickness</Text>
            <View style={styles.chipWrap}>
              {HAIR_THICKNESS.map((th) => (
                <Chip key={th} label={th} active={draft.hair_thickness === th} onPress={() => setField("hair_thickness", th)} />
              ))}
            </View>
            <Field label="Hairstyle Preference" value={draft.hairstyle_preference || ""} onChangeText={(v) => setField("hairstyle_preference", v)} placeholder="Long hair wolf cut with textured layers" testID="profile-hair-preference-input" />
            <View style={{ flexDirection: "row", gap: 10, marginTop: 4 }}>
              <View style={{ flex: 1 }}><Button label="Save" onPress={saveSection} loading={saving} icon="checkmark" testID="profile-save-hair-btn" /></View>
              <View style={{ flex: 1 }}><Button label="Cancel" onPress={() => setEditingSection(null)} secondary testID="profile-cancel-hair-btn" /></View>
            </View>
          </View>
        ) : (
          <View style={{ marginTop: 6 }}>
            <View style={styles.resultLine}><Ionicons name="cut-outline" size={18} color={colors.brandSecondary} /><Text style={styles.resultLabel}>Texture & Length</Text><Text style={styles.resultValue}>{[currentProfile.hair_texture || currentProfile.hair_type, currentProfile.hair_length, currentProfile.hair_thickness].filter(Boolean).join(" · ") || "Straight · Long · Thick"}</Text></View>
            {currentProfile.hairstyle_preference ? (
              <View style={styles.resultLine}><Ionicons name="sparkles-outline" size={18} color={colors.brandPrimary} /><Text style={styles.resultLabel}>Saved Preference</Text><Text style={styles.resultValue}>{currentProfile.hairstyle_preference}</Text></View>
            ) : null}
            {currentProfile.hairstyle_result ? (
              <View style={styles.resultLine}><Ionicons name="checkmark-circle-outline" size={18} color={colors.success} /><Text style={styles.resultLabel}>Personalized Cut</Text><Text style={styles.resultValue}>{currentProfile.hairstyle_result}</Text></View>
            ) : null}
          </View>
        )}
      </View>

      {/* 5. FASHION */}
      <View style={styles.card} testID="profile-section-fashion">
        <View style={styles.sectionRow}>
          <SectionTitle title="5. Fashion" />
          {editingSection !== "fashion" ? (
            <Pressable onPress={() => { setDraft({ ...currentProfile }); setEditingSection("fashion"); }} testID="profile-edit-fashion-btn">
              <Text style={{ color: colors.brandPrimary, fontSize: 13, fontWeight: "800" }}>Edit</Text>
            </Pressable>
          ) : null}
        </View>
        {editingSection === "fashion" ? (
          <View style={{ gap: 12, marginTop: 8 }}>
            <Text style={styles.label}>Preferred Aesthetics</Text>
            <View style={styles.chipWrap}>
              {STYLES.map((st) => {
                const active = (draft.preferred_styles || draft.styles || []).includes(st);
                return (
                  <Chip
                    key={st}
                    label={st}
                    active={active}
                    onPress={() => {
                      const cur = draft.preferred_styles || draft.styles || [];
                      const next = cur.includes(st) ? cur.filter((x) => x !== st) : [...cur, st];
                      setField("preferred_styles", next);
                      setField("styles", next);
                    }}
                  />
                );
              })}
            </View>
            <Text style={styles.label}>Preferred Fit</Text>
            <View style={styles.chipWrap}>
              {FITS.map((f) => (
                <Chip key={f} label={f} active={draft.preferred_fit === f} onPress={() => setField("preferred_fit", f)} />
              ))}
            </View>
            <Field label="Preferred Colors" value={draft.preferred_colors?.join(", ") || ""} onChangeText={(v) => setField("preferred_colors", v.split(",").map((s) => s.trim()).filter(Boolean))} placeholder="Black, Charcoal, Olive, White" />
            <Field label="Style Note" value={draft.style_note || ""} onChangeText={(v) => setField("style_note", v)} placeholder="I prefer oversized clothes, but not extremely baggy..." multiline testID="profile-style-note-input" />
            <View style={{ flexDirection: "row", gap: 10, marginTop: 4 }}>
              <View style={{ flex: 1 }}><Button label="Save" onPress={saveSection} loading={saving} icon="checkmark" testID="profile-save-fashion-btn" /></View>
              <View style={{ flex: 1 }}><Button label="Cancel" onPress={() => setEditingSection(null)} secondary testID="profile-cancel-fashion-btn" /></View>
            </View>
          </View>
        ) : (
          <View style={{ marginTop: 6 }}>
            <View style={styles.resultLine}><Ionicons name="shirt-outline" size={18} color={colors.brandPrimary} /><Text style={styles.resultLabel}>Preferred Styles</Text><Text style={styles.resultValue}>{stylesText}</Text></View>
            <View style={styles.resultLine}><Ionicons name="color-palette-outline" size={18} color={colors.brandSecondary} /><Text style={styles.resultLabel}>Preferred Colors</Text><Text style={styles.resultValue}>{currentProfile.preferred_colors?.join(", ") || "Black, Charcoal, Olive"}</Text></View>
            <View style={styles.resultLine}><Ionicons name="resize-outline" size={18} color={colors.brandTertiary} /><Text style={styles.resultLabel}>Preferred Fit</Text><Text style={styles.resultValue}>{currentProfile.preferred_fit || "Relaxed"}</Text></View>
            {currentProfile.style_note ? (
              <Text style={[styles.body, { marginTop: 8, fontStyle: "italic" }]}>&quot;{currentProfile.style_note}&quot;</Text>
            ) : null}
          </View>
        )}
      </View>

      {/* 6. GENERAL PREFERENCES */}
      <View style={styles.card} testID="profile-section-preferences">
        <View style={styles.sectionRow}>
          <SectionTitle title="6. General Preferences" />
          {editingSection !== "preferences" ? (
            <Pressable onPress={() => { setDraft({ ...currentProfile }); setEditingSection("preferences"); }} testID="profile-edit-preferences-btn">
              <Text style={{ color: colors.brandPrimary, fontSize: 13, fontWeight: "800" }}>Edit</Text>
            </Pressable>
          ) : null}
        </View>
        {editingSection === "preferences" ? (
          <View style={{ gap: 12, marginTop: 8 }}>
            <Field label="Likes (comma-separated)" value={draft.likes?.join(", ") || ""} onChangeText={(v) => setField("likes", v.split(",").map((s) => s.trim()).filter(Boolean))} placeholder="Layered cuts, Earth tones, Clean design" />
            <Field label="Dislikes / Avoided (comma-separated)" value={draft.dislikes?.join(", ") || ""} onChangeText={(v) => setField("dislikes", v.split(",").map((s) => s.trim()).filter(Boolean))} placeholder="Harsh fragrance, Skinny fit jeans" />
            <Field label="Preferred Brands (comma-separated)" value={draft.preferred_brands?.join(", ") || ""} onChangeText={(v) => setField("preferred_brands", v.split(",").map((s) => s.trim()).filter(Boolean))} placeholder="Minimalist, Cetaphil, Dot & Key, Uniqlo" />
            <View style={{ flexDirection: "row", gap: 10, marginTop: 4 }}>
              <View style={{ flex: 1 }}><Button label="Save" onPress={saveSection} loading={saving} icon="checkmark" testID="profile-save-preferences-btn" /></View>
              <View style={{ flex: 1 }}><Button label="Cancel" onPress={() => setEditingSection(null)} secondary testID="profile-cancel-preferences-btn" /></View>
            </View>
          </View>
        ) : (
          <View style={{ marginTop: 6 }}>
            <View style={styles.resultLine}><Ionicons name="thumbs-up-outline" size={18} color={colors.success} /><Text style={styles.resultLabel}>Likes</Text><Text style={styles.resultValue}>{currentProfile.likes?.join(", ") || "Layered cuts, Earth tones"}</Text></View>
            <View style={styles.resultLine}><Ionicons name="thumbs-down-outline" size={18} color={colors.error} /><Text style={styles.resultLabel}>Dislikes</Text><Text style={styles.resultValue}>{currentProfile.dislikes?.join(", ") || "Harsh fragrance, Skinny fit"}</Text></View>
            <View style={styles.resultLine}><Ionicons name="pricetag-outline" size={18} color={colors.brandPrimary} /><Text style={styles.resultLabel}>Preferred Brands</Text><Text style={styles.resultValue}>{currentProfile.preferred_brands?.join(", ") || "Minimalist, Cetaphil, Dot & Key, Uniqlo"}</Text></View>
          </View>
        )}
      </View>

      {/* 7. SAVED LOOKS & CONTENT */}
      <View style={styles.card} testID="profile-section-saved">
        <SectionTitle title="7. Saved Looks & Content" action={totalSaved ? `${totalSaved} saved` : undefined} />
        {totalSaved > 0 ? (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10, paddingVertical: 8 }}>
            {savedContent?.saved_hairstyles?.map((h: HairstyleLook) => (
              <Pressable key={h.id} onPress={() => go("appearance")} style={[styles.card, { width: 180, padding: 10, backgroundColor: colors.surfaceTertiary }]} testID={`profile-saved-hair-${h.id}`}>
                <Ionicons name="cut-outline" size={20} color={colors.brandSecondary} />
                <Text style={[styles.eyebrow, { color: colors.brandSecondary, marginTop: 6 }]}>HAIRSTYLE</Text>
                <Text style={[styles.body, { fontWeight: "800", color: colors.onSurface }]} numberOfLines={1}>{h.style_title}</Text>
                <Text style={styles.smallText} numberOfLines={1}>{h.preference}</Text>
              </Pressable>
            ))}
            {savedContent?.saved_tryons?.map((t: TryOnJob) => (
              <Pressable key={t.id} onPress={() => go("fashion")} style={[styles.card, { width: 180, padding: 10, backgroundColor: colors.surfaceTertiary }]} testID={`profile-saved-tryon-${t.id}`}>
                <Ionicons name="videocam-outline" size={20} color={colors.warning} />
                <Text style={[styles.eyebrow, { color: colors.warning, marginTop: 6 }]}>VIRTUAL TRY-ON</Text>
                <Text style={[styles.body, { fontWeight: "800", color: colors.onSurface }]} numberOfLines={1}>{t.preference || "Try-On Look"}</Text>
                <Text style={styles.smallText}>{t.garment_slot?.toUpperCase()}</Text>
              </Pressable>
            ))}
            {savedContent?.saved_outfits?.map((o: FashionRecommendation, idx: number) => (
              <Pressable key={idx} onPress={() => go("fashion")} style={[styles.card, { width: 180, padding: 10, backgroundColor: colors.surfaceTertiary }]} testID="profile-saved-outfit">
                <Ionicons name="shirt-outline" size={20} color={colors.brandPrimary} />
                <Text style={[styles.eyebrow, { color: colors.brandPrimary, marginTop: 6 }]}>OUTFIT</Text>
                <Text style={[styles.body, { fontWeight: "800", color: colors.onSurface }]} numberOfLines={1}>{o.top}</Text>
                <Text style={styles.smallText} numberOfLines={1}>{o.style_match}</Text>
              </Pressable>
            ))}
          </ScrollView>
        ) : (
          <Text style={[styles.body, { marginTop: 6 }]}>No saved items yet. Save looks from Hairstyle Studio, Try-On, or Fashion AI to see them here.</Text>
        )}
      </View>

      {/* Action Buttons */}
      <View style={{ gap: 10, marginTop: 8 }}>
        <Button label="Reset Personalization Data" onPress={handleResetPersonalization} secondary loading={saving} icon="refresh-outline" testID="profile-reset-personalization-button" />
        <Button label="Settings" onPress={onSettings} secondary icon="settings-outline" testID="profile-settings-button" />
        <Button label="Log out" onPress={onLogout} secondary icon="log-out-outline" testID="profile-logout-button" />
      </View>
    </ScrollView>
  );
}

function SettingsPanel({ profile, user, onClose, onLogout, onEdit }: { profile: Profile; user: User; onClose: () => void; onLogout: () => void; onEdit: () => void }) {
  const styles = useStyles();
  const { colors } = useTheme();
  const [notifyDaily, setNotifyDaily] = useState(true);
  const [notifyInsights, setNotifyInsights] = useState(true);
  const [aiPreferred, setAiPreferred] = useState(true);
  const [safeLanguage, setSafeLanguage] = useState(true);
  return <View style={styles.appArea}><ScrollView contentContainerStyle={styles.scroll}>
    <View style={styles.header}><Pressable onPress={onClose} testID="settings-back-button" style={styles.back}><Ionicons name="arrow-back" size={20} color={colors.onSurfaceSecondary} /><Text style={styles.backText}>Profile</Text></Pressable><Text style={styles.eyebrow}>SETTINGS</Text></View>
    <View style={{ gap: 6 }}><Text style={styles.title}>Keep VYBE yours.</Text><Text style={styles.subtitle}>Simple controls for your account and personalization.</Text></View>
    <View style={styles.card}><SectionTitle title="Account" />
      <View style={styles.resultLine}><Ionicons name="person-outline" size={19} color={colors.brandPrimary} /><Text style={styles.resultLabel}>Name</Text><Text style={styles.resultValue}>{profile.name || user.name || "—"}</Text></View>
      <View style={styles.resultLine}><Ionicons name="mail-outline" size={19} color={colors.brandPrimary} /><Text style={styles.resultLabel}>Email</Text><Text style={styles.resultValue}>{user.email}</Text></View>
      <View style={styles.resultLine}><Ionicons name="body-outline" size={19} color={colors.brandTertiary} /><Text style={styles.resultLabel}>Body basics</Text><Text style={styles.resultValue}>{`${profile.age || "—"}y · ${profile.height_cm || "—"}cm · ${profile.weight_kg || "—"}kg`}</Text></View>
      <Button label="Edit profile & goals" onPress={onEdit} secondary icon="create-outline" testID="settings-edit-profile-button" />
    </View>
    <View style={styles.card}><SectionTitle title="Privacy" />
      <View style={styles.resultLine}><Ionicons name="lock-closed-outline" size={19} color={colors.brandSecondary} /><Text style={styles.body}>Uploaded photos stay private and are used only to build your recommendations.</Text></View>
      <View style={styles.resultLine}><Ionicons name="shield-checkmark-outline" size={19} color={colors.brandSecondary} /><Text style={styles.body}>Your fitness numbers, appearance and style notes are visible only to you.</Text></View>
    </View>
    <View style={styles.card}><SectionTitle title="Appearance" />
      <View style={styles.resultLine}><Ionicons name="moon-outline" size={19} color={colors.brandPrimary} /><Text style={styles.resultLabel}>Theme</Text><Text style={styles.resultValue}>Dark · VYBE default</Text></View>
      <Text style={styles.smallText}>VYBE is designed dark-first to keep the AI aesthetic consistent.</Text>
    </View>
    <View style={styles.card}><SectionTitle title="Notifications" />
      <View style={styles.settingsRow}><Ionicons name="notifications-outline" size={19} color={colors.brandPrimary} /><Text style={[styles.body, { flex: 1 }]}>Daily target reminder</Text><Toggle value={notifyDaily} onChange={setNotifyDaily} testID="settings-toggle-daily" /></View>
      <View style={styles.settingsRow}><Ionicons name="sparkles-outline" size={19} color={colors.brandPrimary} /><Text style={[styles.body, { flex: 1 }]}>New personalization insights</Text><Toggle value={notifyInsights} onChange={setNotifyInsights} testID="settings-toggle-insights" /></View>
      <Text style={styles.smallText}>Notification delivery lands after you publish the app to a device build.</Text>
    </View>
    <View style={styles.card}><SectionTitle title="AI Preferences" />
      <View style={styles.settingsRow}><Ionicons name="flash-outline" size={19} color={colors.brandPrimary} /><Text style={[styles.body, { flex: 1 }]}>Prefer AI recommendations when available</Text><Toggle value={aiPreferred} onChange={setAiPreferred} testID="settings-toggle-ai" /></View>
      <View style={styles.settingsRow}><Ionicons name="heart-outline" size={19} color={colors.brandPrimary} /><Text style={[styles.body, { flex: 1 }]}>Use safe appearance language always</Text><Toggle value={safeLanguage} onChange={setSafeLanguage} testID="settings-toggle-safe" /></View>
      <Text style={styles.smallText}>{aiPreferred ? "AI leads with the option to override with your preference." : "Deterministic guidance stays close to your saved preferences."}</Text>
    </View>
    <Text style={styles.smallText}>VYBE keeps your profile private and never shares personal analysis outside your account.</Text>
    <Button label="Log out" onPress={onLogout} secondary icon="log-out-outline" testID="settings-logout-button" />
  </ScrollView></View>;
}

function BottomNav({ active, onChange }: { active: Tab; onChange: (tab: Tab) => void }) {
  const styles = useStyles();
  const { colors } = useTheme();
  const items: { tab: Tab; label: string; icon: keyof typeof Ionicons.glyphMap }[] = [{ tab: "home", label: "Home", icon: "home-outline" }, { tab: "fitness", label: "Fitness", icon: "barbell-outline" }, { tab: "appearance", label: "Face", icon: "sparkles-outline" }, { tab: "fashion", label: "Fashion", icon: "shirt-outline" }, { tab: "profile", label: "Profile", icon: "person-outline" }];
  return <View style={styles.nav}>{items.map((item) => <Pressable key={item.tab} onPress={() => onChange(item.tab)} testID={`nav-${item.tab}`} style={styles.navItem} accessibilityRole="button" accessibilityLabel={item.label}><Ionicons name={active === item.tab ? item.icon.replace("-outline", "") as keyof typeof Ionicons.glyphMap : item.icon} size={23} color={active === item.tab ? colors.brandPrimary : colors.muted} /><Text style={[styles.navLabel, active === item.tab && styles.navLabelActive]}>{item.label}</Text></Pressable>)}</View>;
}

function AppShell({ session, setSession, active, setActive, onLogout, onEdit }: { session: Session; setSession: (session: Session) => void; active: Tab; setActive: (tab: Tab) => void; onLogout: () => void; onEdit: () => void }) {
  const styles = useStyles();
  const insets = useSafeAreaInsets();
  const [fitness, setFitness] = useState<Fitness | null>(null);
  const [settings, setSettings] = useState(false);
  const profile = session.profile || DEFAULT_PROFILE;
  useEffect(() => { api.fitness().then((response) => setFitness(response.fitness)).catch(() => undefined); }, [session.user.id]);
  const updateProfile = (next: Profile, nextFitness?: Fitness) => { setSession({ ...session, profile: next }); if (nextFitness) setFitness(nextFitness); };
  const openEdit = () => { setSettings(false); onEdit(); };
  if (settings) return <View style={[styles.root, { paddingTop: insets.top, paddingBottom: insets.bottom }]}><SettingsPanel profile={profile} user={session.user} onClose={() => setSettings(false)} onLogout={onLogout} onEdit={openEdit} /></View>;
  return <View style={[styles.root, { paddingTop: insets.top }]}><View style={styles.appArea}>{active === "home" ? <Home profile={profile} fitness={fitness} go={setActive} /> : null}{active === "fitness" ? <FitnessScreen profile={profile} fitness={fitness} onSaved={updateProfile} /> : null}{active === "appearance" ? <AppearanceScreen profile={profile} /> : null}{active === "fashion" ? <FashionScreen profile={profile} onProfileUpdate={(next) => updateProfile(next)} /> : null}{active === "profile" ? <ProfileScreen profile={profile} user={session.user} onProfileUpdate={updateProfile} onEdit={onEdit} onLogout={onLogout} onSettings={() => setSettings(true)} go={setActive} /> : null}</View><View style={{ paddingBottom: insets.bottom }}><BottomNav active={active} onChange={setActive} /></View></View>;
}

export default function Index() {
  const styles = useStyles();
  const { colors } = useTheme();
  const [phase, setPhase] = useState<Phase>("loading");
  const [session, setSession] = useState<Session | null>(null);
  const [active, setActive] = useState<Tab>("home");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { (async () => { const token = await storage.secureGet(TOKEN_KEY, null); if (!token) return setPhase("welcome"); try { const current = await api.me(); setSession({ token, user: current.user, profile: current.profile }); setPhase(current.profile?.height_cm ? "app" : "onboarding"); } catch { await api.logout(); setPhase("welcome"); } })(); }, []);
  const enter = (next: Session) => { setSession(next); setError(""); setPhase(next.profile?.height_cm ? "app" : "onboarding"); };
  const demo = async () => { setBusy(true); setError(""); try { enter(await api.demo()); } catch (err) { setError(err instanceof Error ? err.message : "Could not load the demo profile."); } finally { setBusy(false); } };
  const login = async (values: { email: string; password: string; name?: string }) => { setBusy(true); setError(""); try { enter(await api.login(values)); } catch (err) { setError(err instanceof Error ? err.message : "Could not log in."); } finally { setBusy(false); } };
  const signup = async (values: { email: string; password: string; name?: string }) => { if (!values.name) return setError("Add your name to get started."); setBusy(true); setError(""); try { enter(await api.register({ email: values.email, password: values.password, name: values.name })); } catch (err) { setError(err instanceof Error ? err.message : "Could not create your account."); } finally { setBusy(false); } };
  const logout = async () => { await api.logout(); setSession(null); setPhase("welcome"); setActive("home"); };
  const finishOnboarding = (profile: Profile) => { if (session) setSession({ ...session, profile }); setPhase("app"); setActive("home"); };
  const editProfile = () => setPhase("onboarding");
  if (phase === "loading") return <Loading />;
  if (phase === "welcome") return <View style={styles.root}>{error ? <Text style={[styles.smallText, { color: colors.error, padding: 20 }]}>{error}</Text> : null}<Welcome onLogin={() => setPhase("login")} onSignup={() => setPhase("signup")} onDemo={demo} busy={busy} /></View>;
  if (phase === "login" || phase === "signup") return <View style={styles.root}><AuthForm mode={phase} onBack={() => { setPhase("welcome"); setError(""); }} onSubmit={phase === "login" ? login : signup} onDemo={demo} busy={busy} error={error} /></View>;
  if (phase === "onboarding") return <View style={styles.root}><Onboarding initial={session?.profile || null} onComplete={finishOnboarding} onBack={() => session ? setPhase("app") : setPhase("welcome")} /></View>;
  if (!session) return <Loading />;
  return <AppShell session={session} setSession={setSession} active={active} setActive={setActive} onLogout={logout} onEdit={editProfile} />;
}
