import { Ionicons } from "@expo/vector-icons";
import * as ImagePicker from "expo-image-picker";
import { LinearGradient } from "expo-linear-gradient";
import { useEffect, useState } from "react";
import {
  ActivityIndicator,
  Image,
  Keyboard,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { api, TOKEN_KEY } from "@/src/api";
import { VirtualTryOn } from "@/src/components/virtual-tryon";
import type { AppearanceAnalysis, FashionRecommendation, Fitness, Profile, Session, User, WeightLog } from "@/src/types";
import { storage } from "@/src/utils/storage";
import { makeStyles, useTheme } from "@/src/theme";

type Tab = "home" | "fitness" | "appearance" | "fashion" | "profile";
type Phase = "loading" | "welcome" | "login" | "signup" | "onboarding" | "app";

const GOALS = ["Fat Loss", "Maintain", "Weight Gain"];
const ACTIVITIES = ["Sedentary", "Lightly Active", "Moderately Active", "Very Active", "Extremely Active"];
const STYLES = ["Old Money", "Quiet Luxury", "Classic", "Smart Casual", "Minimalist", "Streetwear", "Oversized", "Korean", "Japanese Minimal", "Vintage", "Y2K", "Grunge", "Dark Academia", "Light Academia", "Ethnic", "Indo-Western", "Formal", "Athleisure"];
const OCCASIONS = ["College", "Casual", "Date", "Party", "Wedding", "Formal", "Travel", "Gym"];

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
  hair_thickness: "Thick",
  styles: ["Oversized", "Streetwear"],
  style_note: "I like oversized clothes but I don't want extremely baggy outfits.",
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
  const calories = fitness?.calories || 2100;
  return <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}>
    <Header profile={profile} />
    <View style={{ gap: 5 }}><Text style={styles.subtitle}>Good evening,</Text><Text style={styles.title}>{profile.name || "there"}</Text><Text style={styles.subtitle}>Let&apos;s keep your progress going.</Text></View>
    <LinearGradient colors={[colors.surfaceTertiary, colors.surfaceSecondary]} style={styles.glowCard}><View style={{ padding: 18, flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}><View style={{ gap: 10 }}><Text style={styles.eyebrow}>YOUR GOAL</Text><View style={{ flexDirection: "row", alignItems: "center", gap: 9 }}><Ionicons name="flame" size={22} color={colors.warning} /><Text style={styles.sectionTitle}>{profile.goal || "Fat Loss"}</Text></View><Text style={styles.smallText}>Estimated daily target</Text></View><View style={styles.goalOrb}><Text style={styles.metricValue}>{calories.toLocaleString()}</Text><Text style={styles.smallText}>kcal / day</Text></View></View></LinearGradient>
    <SectionTitle title="Quick access" action="See all" /><View style={styles.quickGrid}><Pressable onPress={() => go("fitness")} style={[styles.quickCard, { backgroundColor: colors.surfaceTertiary }]}><Ionicons name="barbell" size={25} color={colors.brandTertiary} /><Text style={styles.quickTitle}>Fitness AI</Text><Text style={styles.quickBody}>Calories, macros & targets</Text></Pressable><Pressable onPress={() => go("appearance")} style={[styles.quickCard, { backgroundColor: colors.surfaceTertiary }]}><Ionicons name="sparkles" size={25} color={colors.brandSecondary} /><Text style={styles.quickTitle}>Face AI</Text><Text style={styles.quickBody}>Hair & appearance insights</Text></Pressable><Pressable onPress={() => go("fashion")} style={[styles.quickCard, { backgroundColor: colors.surfaceTertiary }]}><Ionicons name="shirt" size={25} color={colors.brandPrimary} /><Text style={styles.quickTitle}>Fashion AI</Text><Text style={styles.quickBody}>Style that adapts to you</Text></Pressable></View>
    <Pressable onPress={() => go("fashion")}><LinearGradient colors={[colors.brandPrimary, colors.brandSecondary]} style={{ borderRadius: 17, padding: 17, flexDirection: "row", alignItems: "center", gap: 12 }}><Ionicons name="sparkles" size={24} color={colors.onBrandPrimary} /><View style={{ flex: 1 }}><Text style={styles.eyebrow}>PERSONALIZED FOR YOU</Text><Text style={{ color: colors.onBrandPrimary, fontSize: 16, fontWeight: "800", marginTop: 5 }}>Your style suggestion is ready.</Text></View><Ionicons name="arrow-forward" size={20} color={colors.onBrandPrimary} /></LinearGradient></Pressable>
    <SectionTitle title="Today&apos;s summary" action="View details" /><View style={styles.card}><View style={styles.metricRow}><View style={styles.metric}><Ionicons name="flame" size={17} color={colors.warning} /><Text style={styles.metricValue}>{calories.toLocaleString()}</Text><Text style={styles.metricLabel}>Calories</Text></View><View style={styles.metric}><Ionicons name="leaf" size={17} color={colors.brandTertiary} /><Text style={styles.metricValue}>{fitness?.protein_g || 150}g</Text><Text style={styles.metricLabel}>Protein</Text></View><View style={styles.metric}><Ionicons name="water" size={17} color={colors.brandSecondary} /><Text style={styles.metricValue}>{fitness?.water_l || 3.0}L</Text><Text style={styles.metricLabel}>Water</Text></View></View></View>
    <View style={styles.card}><View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}><View style={styles.iconCircle}><Ionicons name="person" size={18} color={colors.brandPrimary} /></View><View style={{ flex: 1 }}><Text style={styles.sectionTitle}>Your Personal AI Profile</Text><Text style={styles.body}>Fitness, appearance and fashion — connected.</Text></View></View><Button label="Explore your profile" onPress={() => go("profile")} secondary icon="arrow-forward" /></View>
  </ScrollView>;
}

function FitnessScreen({ profile, fitness, onSaved }: { profile: Profile; fitness: Fitness | null; onSaved: (profile: Profile, fitness: Fitness) => void }) {
  const styles = useStyles();
  const { colors } = useTheme();
  const [weight, setWeight] = useState(String(profile.weight_kg || 72));
  const [goal, setGoal] = useState(profile.goal || "Fat Loss");
  const [activity, setActivity] = useState(profile.activity_level || "Moderately Active");
  const [logs, setLogs] = useState<WeightLog[]>([]);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");
  useEffect(() => { api.weightLogs().then(setLogs).catch(() => undefined); }, []);
  const save = async () => { setSaving(true); setNotice(""); try { const response = await api.updateProfile({ weight_kg: Number(weight), goal, activity_level: activity }); onSaved({ ...profile, ...response.profile }, response.fitness); setNotice("Your targets updated around your choices."); } catch (err) { setNotice(err instanceof Error ? err.message : "Could not update targets."); } finally { setSaving(false); } };
  const log = async () => { try { const item = await api.addWeight({ weight_kg: Number(weight) }); setLogs((items) => [...items, item]); setNotice("Progress saved."); } catch (err) { setNotice(err instanceof Error ? err.message : "Could not save progress."); } };
  const data = fitness || { calories: 2100, protein_g: 150, carbs_g: 240, fat_g: 80, water_l: 3, bmi: 22.4, bmr: 1650, maintenance_calories: 2350 } as Fitness;
  return <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}><Header profile={profile} title="FITNESS AI" /><View style={{ gap: 6 }}><Text style={styles.title}>Calculated around you.</Text><Text style={styles.subtitle}>Estimated daily targets that adapt when your inputs change.</Text></View>
    <View style={styles.card}><Text style={styles.label}>Your goal</Text><View style={styles.chipWrap}>{GOALS.map((item) => <Chip key={item} label={item} active={goal === item} onPress={() => setGoal(item)} />)}</View><View style={{ marginTop: 16 }}><Text style={styles.label}>Activity level</Text><View style={styles.chipWrap}>{ACTIVITIES.slice(0, 4).map((item) => <Chip key={item} label={item} active={activity === item} onPress={() => setActivity(item)} />)}</View></View><View style={{ marginTop: 15 }}><Field label="Current weight (kg)" value={weight} onChangeText={setWeight} keyboardType="numeric" testID="fitness-weight-input" /></View><Button label="Update my targets" onPress={save} loading={saving} icon="sync" testID="fitness-update-button" />{notice ? <Text style={styles.smallText}>{notice}</Text> : null}</View>
    <LinearGradient colors={[colors.surfaceTertiary, colors.surfaceSecondary]} style={styles.glowCard}><View style={{ padding: 18, flexDirection: "row", alignItems: "center", gap: 18 }}><View style={{ width: 118, height: 118, borderRadius: 59, borderWidth: 10, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" }}><Text style={styles.metricValue}>{data.calories.toLocaleString()}</Text><Text style={styles.smallText}>kcal / day</Text></View><View style={{ flex: 1, gap: 9 }}><Text style={styles.sectionTitle}>Daily target</Text><Text style={styles.body}>A practical estimate built from your profile, goal and movement.</Text><Text style={styles.eyebrow}>{data.goal}</Text></View></View></LinearGradient>
    <SectionTitle title="Macros & hydration" action="Estimated" /><View style={styles.card}><Progress label="Protein" current={`${data.protein_g}g`} target={`${Math.round(data.protein_g * 1.4)}g`} value={0.71} color={colors.brandTertiary} /><View style={{ height: 16 }} /><Progress label="Carbs" current={`${data.carbs_g}g`} target={`${Math.round(data.carbs_g * 1.65)}g`} value={0.6} color={colors.warning} /><View style={{ height: 16 }} /><Progress label="Water" current={`${data.water_l}L`} target={`${Math.max(4, data.water_l + 1)}L`} value={0.75} color={colors.brandSecondary} /></View>
    <SectionTitle title="Key metrics" /><View style={styles.metricRow}><View style={styles.metric}><Ionicons name="analytics" size={17} color={colors.brandTertiary} /><Text style={styles.metricValue}>{data.bmi}</Text><Text style={styles.metricLabel}>BMI</Text></View><View style={styles.metric}><Ionicons name="flame" size={17} color={colors.warning} /><Text style={styles.metricValue}>{data.bmr}</Text><Text style={styles.metricLabel}>BMR</Text></View><View style={styles.metric}><Ionicons name="speedometer" size={17} color={colors.brandPrimary} /><Text style={styles.metricValue}>{data.maintenance_calories}</Text><Text style={styles.metricLabel}>Maintenance</Text></View></View>
    <View style={styles.card}><SectionTitle title="Weight progress" action={logs.length ? `${logs.length} logs` : undefined} /><Text style={styles.body}>{logs.length ? `Current ${logs[logs.length - 1].weight_kg} kg · Starting ${logs[0].weight_kg} kg` : "Start tracking your progress with your first weigh-in."}</Text><WeightChart logs={logs} goal={profile.goal} />{logs.length ? <View style={{ marginTop: 10 }}>{logs.slice(-4).reverse().map((item) => <View key={item.id} style={styles.settingsRow}><Ionicons name="trending-down" size={18} color={colors.brandTertiary} /><Text style={styles.body}>{item.logged_date}</Text><Text style={[styles.body, { marginLeft: "auto", fontWeight: "800" }]}>{item.weight_kg} kg</Text></View>)}</View> : null}<View style={{ marginTop: 10 }}><Button label="Log today's weight" onPress={log} secondary icon="add" testID="fitness-log-weight-button" /></View></View>
    <Text style={styles.smallText}>VYBE estimates are for general wellness guidance and are not medical advice.</Text>
  </ScrollView>;
}

function AppearanceScreen({ profile }: { profile: Profile }) {
  const styles = useStyles();
  const { colors } = useTheme();
  const [image, setImage] = useState<string | undefined>();
  const [base64, setBase64] = useState<string | undefined>();
  const [analysis, setAnalysis] = useState<AppearanceAnalysis | null>(null);
  const [hair, setHair] = useState<{ suggestion: string; preference: string; result: string; explanation: string; mode: string } | null>(null);
  const [preference, setPreference] = useState(profile.hairstyle_preference || "I prefer a wolf cut and want to keep my hair long.");
  const [busy, setBusy] = useState(false);
  const [stage, setStage] = useState(0);
  const [message, setMessage] = useState("");
  const stageLabels = ["Uploading photo", "Analyzing appearance", "Understanding your preferences", "Preparing recommendations", "Result ready"];
  useEffect(() => { api.latestAppearance().then((data) => data && setAnalysis(data)).catch(() => undefined); }, []);
  const pick = async () => {
    setMessage("");
    const permission = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!permission.granted) { setMessage("Allow photo access to upload a private photo."); return; }
    const result = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ImagePicker.MediaTypeOptions.Images, allowsEditing: true, quality: 0.75, base64: true });
    if (!result.canceled && result.assets[0]) { setImage(result.assets[0].uri); setBase64(result.assets[0].base64 || undefined); setAnalysis(null); }
  };
  const analyze = async (useDemo = false) => {
    setBusy(true); setMessage(""); setStage(1);
    const stageTimer = setInterval(() => setStage((current) => Math.min(current + 1, 3)), 900);
    try {
      const result = await api.analyzeAppearance(useDemo ? undefined : base64);
      setStage(4);
      setAnalysis(result);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Something went wrong while analyzing your photo.");
    } finally {
      clearInterval(stageTimer);
      setBusy(false);
      setTimeout(() => setStage(0), 900);
    }
  };
  const personalize = async () => { setBusy(true); setMessage(""); try { setHair(await api.hairstyle(preference)); } catch (err) { setMessage(err instanceof Error ? err.message : "Could not personalize this hairstyle."); } finally { setBusy(false); } };
  return <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}><Header profile={profile} title="APPEARANCE AI" /><View style={{ gap: 6 }}><Text style={styles.title}>See yourself differently.</Text><Text style={styles.subtitle}>Upload a photo. Get personalized recommendations — never a diagnosis.</Text></View>
    <View style={styles.card}><View style={styles.imageBox}>{image ? <View style={{ width: "100%", height: "100%" }}><Image source={{ uri: image }} style={styles.image} resizeMode="cover" accessibilityLabel="Selected private appearance photo" /><Pressable onPress={pick} testID="appearance-replace-button" style={{ position: "absolute", zIndex: 2, right: 12, top: 12 }}><Text style={[styles.smallText, { backgroundColor: colors.surfaceSecondary, padding: 7, borderRadius: 10 }]}>Replace</Text></Pressable></View> : <Pressable onPress={pick} testID="appearance-pick-button" style={{ alignItems: "center" }}><Ionicons name="cloud-upload-outline" size={34} color={colors.brandSecondary} /><Text style={styles.uploadText}>Choose a private photo</Text><Text style={styles.smallText}>Your photo is used for analysis and not made public.</Text></Pressable>}</View>
      {stage > 0 ? <View style={{ marginTop: 14, gap: 2 }}>{stageLabels.map((label, index) => {
        const active = index < stage;
        const current = index === stage - 1;
        return <View style={styles.stageRow} key={label}>
          <View style={[styles.stageDot, active && styles.stageDotActive]}>{active ? <Ionicons name={current && busy ? "sync" : "checkmark"} size={12} color={colors.onBrandPrimary} /> : null}</View>
          <Text style={[styles.stageText, active && styles.stageTextActive]}>{label}...</Text>
        </View>;
      })}</View> : null}
      {image ? <Button label="Analyze photo" onPress={() => analyze(false)} loading={busy} icon="scan" testID="appearance-analyze-button" /> : <View style={{ gap: 10 }}><Button label="Select photo" onPress={pick} secondary icon="image" testID="appearance-select-photo-button" /><Button label="Use demo scan" onPress={() => analyze(true)} loading={busy} icon="sparkles" testID="appearance-demo-scan-button" /></View>}{message ? <View style={styles.banner}><Text style={styles.bannerText}>{message}</Text><Button label="Try again" onPress={() => analyze(!base64)} secondary icon="refresh" testID="appearance-retry-button" /></View> : null}</View>
    {analysis ? <View style={styles.card} testID="appearance-result-card"><View style={styles.sectionRow}><Text style={styles.sectionTitle}>AI analysis results</Text><Text style={styles.eyebrow}>{analysis.mode}</Text></View>{[["Face shape", analysis.face_shape, "scan-circle"], ["Skin type", analysis.skin_type, "water"], ["Hair profile", `${analysis.hair_thickness} · ${analysis.hair_texture} · ${analysis.hair_length}`, "sparkles"], ["Visible concerns", analysis.visible_concerns.join(" · "), "eye"]].map(([label, value, icon]) => <View style={{ paddingVertical: 12, borderBottomWidth: 1, borderBottomColor: colors.divider, gap: 8 }} key={label}><View style={{ flexDirection: "row", alignItems: "center", gap: 11 }}><View style={styles.iconCircle}><Ionicons name={icon as keyof typeof Ionicons.glyphMap} size={18} color={colors.brandSecondary} /></View><Text style={[styles.resultLabel, { fontWeight: "800", color: colors.onSurface, fontSize: 13 }]}>{label}</Text></View><Text style={[styles.body, { marginLeft: 47 }]}>{value}</Text></View>)}<Text style={[styles.smallText, { marginTop: 14 }]}>VYBE provides appearance guidance and does not provide medical diagnoses.</Text><Text style={styles.body}>For significant or unclear concerns, consider consulting a qualified dermatologist.</Text></View> : null}
    {analysis ? <View><SectionTitle title="Basic care suggestions" action="Non-prescription" /><View style={styles.quickGrid}>{analysis.care.map((item) => <View key={item.title} style={[styles.quickCard, { backgroundColor: colors.surfaceTertiary }]}><Ionicons name={item.title === "Sunscreen" ? "sunny" : "water"} size={22} color={colors.brandSecondary} /><Text style={styles.quickTitle}>{item.title}</Text><Text style={styles.quickBody}>{item.detail}</Text></View>)}</View></View> : null}
    <View style={styles.card}><SectionTitle title="Hairstyle personalization" action="Your choice leads" /><View style={styles.hairFlow}><View style={styles.hairStep}><Text style={styles.hairStepTitle}>AI SUGGESTS</Text><Text style={styles.hairStepText}>Long layered flow</Text></View><Ionicons name="arrow-forward" size={17} color={colors.brandPrimary} /><View style={styles.hairStep}><Text style={styles.hairStepTitle}>YOU CHOOSE</Text><Text style={styles.hairStepText}>Your preference</Text></View><Ionicons name="arrow-forward" size={17} color={colors.brandPrimary} /><View style={styles.hairStep}><Text style={styles.hairStepTitle}>VYBE RESULT</Text><Text style={styles.hairStepText} testID="hairstyle-result-text">{hair?.result || "Waiting for you"}</Text></View></View><View style={{ marginTop: 15 }}><Field label="Your preference" value={preference} onChangeText={setPreference} multiline testID="hairstyle-preference-input" /></View><Button label={hair ? "Update personalized result" : "Personalize hairstyle"} onPress={personalize} loading={busy} icon="sparkles" testID="hairstyle-personalize-button" />{hair ? <Text style={styles.body}>{hair.explanation}</Text> : null}</View>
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

function ProfileScreen({ profile, user, onEdit, onLogout, onSettings }: { profile: Profile; user: User; onEdit: () => void; onLogout: () => void; onSettings: () => void }) {
  const styles = useStyles();
  const { colors } = useTheme();
  const stylesText = profile.styles?.length ? profile.styles.join(" · ") : "Tell VYBE what you like";
  return <ScrollView contentContainerStyle={styles.scroll} showsVerticalScrollIndicator={false}><Header profile={profile} title="PERSONAL AI PROFILE" /><View style={{ alignItems: "center", gap: 9 }}><View style={[styles.avatar, { width: 74, height: 74, borderRadius: 37 }]}><Text style={[styles.avatarText, { fontSize: 28 }]}>{(profile.name || "V").slice(0, 1).toUpperCase()}</Text></View><Text style={styles.title}>{profile.name || "Your profile"}</Text><Text style={styles.subtitle}>{profile.age || "—"} years · {profile.height_cm || "—"} cm · {profile.weight_kg || "—"} kg</Text><Text style={styles.smallText}>{user.email}</Text></View><View style={styles.card}><SectionTitle title="Fitness" /><View style={styles.resultLine}><Ionicons name="flame" size={19} color={colors.warning} /><Text style={styles.resultLabel}>Goal</Text><Text style={styles.resultValue}>{profile.goal || "Not set"}</Text></View><View style={styles.resultLine}><Ionicons name="fitness" size={19} color={colors.brandTertiary} /><Text style={styles.resultLabel}>Activity</Text><Text style={styles.resultValue}>{profile.activity_level || "Not set"}</Text></View><SectionTitle title="Appearance" /><View style={styles.resultLine}><Ionicons name="sparkles" size={19} color={colors.brandSecondary} /><Text style={styles.resultLabel}>Hair</Text><Text style={styles.resultValue}>{[profile.hair_length, profile.hair_thickness, profile.hair_type].filter(Boolean).join(" · ") || "Not set"}</Text></View>{profile.hairstyle_result ? <View style={styles.resultLine}><Ionicons name="cut" size={19} color={colors.brandSecondary} /><Text style={styles.resultLabel}>Personalized cut</Text><Text style={styles.resultValue}>{profile.hairstyle_result}</Text></View> : null}<SectionTitle title="Fashion" /><View style={styles.resultLine}><Ionicons name="shirt" size={19} color={colors.brandPrimary} /><Text style={styles.resultLabel}>Preferred style</Text><Text style={styles.resultValue}>{stylesText}</Text></View>{profile.style_note ? <Text style={[styles.body, { marginTop: 5 }]}>&quot;{profile.style_note}&quot;</Text> : null}<Text style={[styles.body, { marginTop: 15 }]}>This is the profile VYBE uses to keep suggestions personal across every area.</Text></View><Button label="Edit profile" onPress={onEdit} secondary icon="create-outline" testID="profile-edit-button" /><Button label="Settings" onPress={onSettings} secondary icon="settings-outline" testID="profile-settings-button" /><Button label="Log out" onPress={onLogout} secondary icon="log-out-outline" testID="profile-logout-button" /></ScrollView>;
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
  return <View style={[styles.root, { paddingTop: insets.top }]}><View style={styles.appArea}>{active === "home" ? <Home profile={profile} fitness={fitness} go={setActive} /> : null}{active === "fitness" ? <FitnessScreen profile={profile} fitness={fitness} onSaved={updateProfile} /> : null}{active === "appearance" ? <AppearanceScreen profile={profile} /> : null}{active === "fashion" ? <FashionScreen profile={profile} onProfileUpdate={(next) => updateProfile(next)} /> : null}{active === "profile" ? <ProfileScreen profile={profile} user={session.user} onEdit={onEdit} onLogout={onLogout} onSettings={() => setSettings(true)} /> : null}</View><View style={{ paddingBottom: insets.bottom }}><BottomNav active={active} onChange={setActive} /></View></View>;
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