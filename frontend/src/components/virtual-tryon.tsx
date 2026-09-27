import { Ionicons } from "@expo/vector-icons";
import { useEvent } from "expo";
import * as ImagePicker from "expo-image-picker";
import { LinearGradient } from "expo-linear-gradient";
import { useVideoPlayer, VideoView } from "expo-video";
import { useCallback, useEffect, useRef, useState } from "react";
import { ActivityIndicator, Image, Linking, Platform, Pressable, StyleSheet, Text, TextInput, View } from "react-native";

import { api, mediaUrl } from "@/src/api";
import { makeStyles, useTheme } from "@/src/theme";
import type { Profile, TryOnConfig, TryOnJob } from "@/src/types";

type Media = { uri: string; name: string; mime: string; sizeBytes?: number; durationMs?: number };
type Step = "input" | "generating" | "result";

const VIDEO_EXT: Record<string, string> = { mp4: "video/mp4", m4v: "video/mp4", mov: "video/quicktime", webm: "video/webm" };
const IMAGE_EXT: Record<string, string> = { jpg: "image/jpeg", jpeg: "image/jpeg", png: "image/png", webp: "image/webp" };
const MAX_VIDEO_MB = 50;
const MAX_IMAGE_MB = 10;
const STAGES = ["Uploading video", "Preparing garment", "Applying virtual try-on", "Finalizing result"];
const GENERIC_ERROR = "Virtual try-on couldn't be generated right now. Please try again.";

const useStyles = makeStyles((colors) => StyleSheet.create({
  wrap: { borderRadius: 22, overflow: "hidden", borderWidth: 1, borderColor: colors.borderStrong },
  inner: { padding: 16, gap: 14 },
  headerRow: { flexDirection: "row", alignItems: "center", gap: 12 },
  badgeRow: { flexDirection: "row", alignItems: "center", gap: 8, flexWrap: "wrap" },
  eyebrow: { color: colors.muted, fontSize: 12, letterSpacing: 1.2, textTransform: "uppercase", fontWeight: "700" },
  title: { color: colors.onSurface, fontSize: 22, fontWeight: "800", letterSpacing: -0.4 },
  subtitle: { color: colors.onSurfaceSecondary, fontSize: 14, lineHeight: 20 },
  badge: { paddingHorizontal: 10, minHeight: 26, borderRadius: 13, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceTertiary, justifyContent: "center" },
  badgeText: { color: colors.onSurfaceSecondary, fontSize: 11, fontWeight: "800", letterSpacing: 0.6 },
  badgeDemo: { borderColor: colors.warning },
  badgeDemoText: { color: colors.warning },
  badgeLive: { borderColor: colors.brandPrimary },
  badgeLiveText: { color: colors.brandPrimary },
  card: { backgroundColor: colors.surfaceSecondary, borderRadius: 18, borderWidth: 1, borderColor: colors.border, padding: 14, gap: 10 },
  stepTitle: { color: colors.onSurface, fontSize: 15, fontWeight: "800" },
  stepIndex: { width: 24, height: 24, borderRadius: 12, alignItems: "center", justifyContent: "center", backgroundColor: colors.brandPrimary },
  stepIndexText: { color: colors.onBrandPrimary, fontSize: 12, fontWeight: "900" },
  hint: { color: colors.muted, fontSize: 12, lineHeight: 17 },
  dropzone: { minHeight: 150, borderRadius: 16, borderWidth: 1, borderStyle: "dashed", borderColor: colors.borderStrong, backgroundColor: colors.surfaceTertiary, alignItems: "center", justifyContent: "center", padding: 16, gap: 8 },
  dropTitle: { color: colors.onSurface, fontSize: 15, fontWeight: "800" },
  previewBox: { borderRadius: 16, overflow: "hidden", borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  previewVideo: { width: "100%", height: 260 },
  previewImage: { width: "100%", height: 220 },
  previewMeta: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 10, flexWrap: "wrap" },
  metaText: { color: colors.onSurfaceSecondary, fontSize: 12, fontWeight: "700" },
  actionRow: { flexDirection: "row", gap: 8, flexWrap: "wrap" },
  smallButton: { minHeight: 40, paddingHorizontal: 14, borderRadius: 12, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceTertiary, flexDirection: "row", alignItems: "center", gap: 6 },
  smallButtonText: { color: colors.onSurface, fontSize: 13, fontWeight: "700" },
  input: { minHeight: 92, borderRadius: 14, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceTertiary, paddingHorizontal: 15, paddingTop: 14, color: colors.onSurface, fontSize: 15, textAlignVertical: "top" },
  cta: { minHeight: 54, borderRadius: 16, alignItems: "center", justifyContent: "center", flexDirection: "row", gap: 8, backgroundColor: colors.brandPrimary },
  ctaDisabled: { backgroundColor: colors.surfaceTertiary, borderWidth: 1, borderColor: colors.border },
  ctaText: { color: colors.onBrandPrimary, fontSize: 16, fontWeight: "900", letterSpacing: 0.4 },
  ctaTextDisabled: { color: colors.muted },
  secondary: { minHeight: 48, borderRadius: 14, alignItems: "center", justifyContent: "center", flexDirection: "row", gap: 8, backgroundColor: colors.surfaceTertiary, borderWidth: 1, borderColor: colors.border, paddingHorizontal: 14, flexGrow: 1, flexBasis: "45%" },
  secondaryText: { color: colors.onSurface, fontSize: 14, fontWeight: "700" },
  banner: { borderRadius: 14, padding: 12, backgroundColor: colors.surfaceTertiary, borderWidth: 1, borderColor: colors.error, gap: 10 },
  bannerText: { color: colors.onSurface, fontSize: 13, lineHeight: 19 },
  infoBanner: { borderRadius: 14, padding: 12, backgroundColor: colors.surfaceTertiary, borderWidth: 1, borderColor: colors.warning, gap: 4 },
  stageRow: { flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 8 },
  stageDot: { width: 22, height: 22, borderRadius: 11, alignItems: "center", justifyContent: "center", backgroundColor: colors.surfaceTertiary, borderWidth: 1, borderColor: colors.border },
  stageDotActive: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  stageText: { color: colors.onSurfaceSecondary, fontSize: 13, fontWeight: "700", flex: 1 },
  stageTextActive: { color: colors.onSurface },
  loadingOrb: { width: 88, height: 88, borderRadius: 44, alignItems: "center", justifyContent: "center", alignSelf: "center", borderWidth: 1, borderColor: colors.borderStrong },
  resultVideo: { width: "100%", height: 420, backgroundColor: colors.surface },
  controlRow: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 10 },
  controlButton: { minHeight: 44, minWidth: 44, paddingHorizontal: 14, borderRadius: 22, backgroundColor: colors.surfaceTertiary, borderWidth: 1, borderColor: colors.border, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 6 },
  lookRow: { flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: colors.divider },
  lookThumb: { width: 46, height: 46, borderRadius: 10, backgroundColor: colors.surfaceTertiary },
  lookTitle: { color: colors.onSurface, fontSize: 13, fontWeight: "800" },
  lookMeta: { color: colors.muted, fontSize: 11, marginTop: 2 },
}));

function extensionOf(value: string): string {
  const clean = value.split("?")[0].toLowerCase();
  const index = clean.lastIndexOf(".");
  return index >= 0 ? clean.slice(index + 1) : "";
}

function describeAsset(asset: ImagePicker.ImagePickerAsset, table: Record<string, string>, fallbackMime: string, fallbackName: string): Media | null {
  const rawName = asset.fileName || asset.uri.split("/").pop() || "";
  const ext = extensionOf(rawName) || extensionOf(asset.uri);
  let mime = (asset.mimeType || "").split(";")[0].toLowerCase();
  if (mime === "image/jpg") mime = "image/jpeg";
  if (!Object.values(table).includes(mime)) mime = table[ext] || "";
  if (!mime) {
    if (!ext && asset.uri.startsWith("blob:")) mime = fallbackMime;
    else return null;
  }
  const finalExt = Object.entries(table).find(([, value]) => value === mime)?.[0] || extensionOf(fallbackName);
  const name = rawName.includes(".") ? rawName : `${fallbackName.split(".")[0]}.${finalExt}`;
  return { uri: asset.uri, name, mime, sizeBytes: asset.fileSize ?? undefined, durationMs: asset.duration ?? undefined };
}

async function toFormPart(media: Media): Promise<Blob | { uri: string; name: string; type: string }> {
  if (Platform.OS === "web") {
    const blob = await (await fetch(media.uri)).blob();
    return new File([blob], media.name, { type: media.mime });
  }
  return { uri: media.uri, name: media.name, type: media.mime };
}

function formatBytes(bytes?: number): string {
  if (!bytes) return "";
  return bytes > 1024 * 1024 ? `${(bytes / (1024 * 1024)).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

function ModeBadge({ mode }: { mode: "LUCY" | "DEMO" }) {
  const styles = useStyles();
  const demo = mode === "DEMO";
  return <View style={[styles.badge, demo ? styles.badgeDemo : styles.badgeLive]} accessibilityLabel={demo ? "Demo mode" : "Lucy 2.1 live mode"}><Text style={[styles.badgeText, demo ? styles.badgeDemoText : styles.badgeLiveText]}>{demo ? "DEMO MODE" : "LUCY 2.1 · DECART"}</Text></View>;
}

function SmallButton({ label, icon, onPress, testID }: { label: string; icon: keyof typeof Ionicons.glyphMap; onPress: () => void; testID?: string }) {
  const styles = useStyles();
  const { colors } = useTheme();
  return <Pressable testID={testID} accessibilityRole="button" accessibilityLabel={label} onPress={onPress} style={({ pressed }) => [styles.smallButton, pressed && { opacity: 0.75 }]}><Ionicons name={icon} size={15} color={colors.onSurfaceSecondary} /><Text style={styles.smallButtonText}>{label}</Text></Pressable>;
}

function VideoPreview({ uri }: { uri: string }) {
  const styles = useStyles();
  const player = useVideoPlayer(uri, (instance) => { instance.loop = true; instance.muted = true; instance.play(); });
  return <VideoView player={player} style={styles.previewVideo} contentFit="cover" nativeControls={false} accessibilityLabel="Preview of your uploaded video" />;
}

function ResultPlayer({ url }: { url: string }) {
  const styles = useStyles();
  const { colors } = useTheme();
  const viewRef = useRef<VideoView>(null);
  const player = useVideoPlayer(url, (instance) => { instance.loop = false; instance.play(); });
  const { isPlaying } = useEvent(player, "playingChange", { isPlaying: player.playing });
  return <View style={{ gap: 12 }}>
    <View style={styles.previewBox} testID="tryon-result-video"><VideoView ref={viewRef} player={player} style={styles.resultVideo} contentFit="contain" nativeControls fullscreenOptions={{ enable: true }} accessibilityLabel="Your virtual try-on video" /></View>
    <View style={styles.controlRow}>
      <Pressable testID="tryon-playpause-button" accessibilityRole="button" accessibilityLabel={isPlaying ? "Pause" : "Play"} onPress={() => (isPlaying ? player.pause() : player.play())} style={({ pressed }) => [styles.controlButton, pressed && { opacity: 0.75 }]}><Ionicons name={isPlaying ? "pause" : "play"} size={18} color={colors.onSurface} /><Text style={styles.secondaryText}>{isPlaying ? "Pause" : "Play"}</Text></Pressable>
      <Pressable testID="tryon-replay-button" accessibilityRole="button" accessibilityLabel="Replay" onPress={() => player.replay()} style={({ pressed }) => [styles.controlButton, pressed && { opacity: 0.75 }]}><Ionicons name="refresh" size={18} color={colors.onSurface} /><Text style={styles.secondaryText}>Replay</Text></Pressable>
      <Pressable testID="tryon-fullscreen-button" accessibilityRole="button" accessibilityLabel="Fullscreen" onPress={() => viewRef.current?.enterFullscreen().catch(() => undefined)} style={({ pressed }) => [styles.controlButton, pressed && { opacity: 0.75 }]}><Ionicons name="expand" size={18} color={colors.onSurface} /></Pressable>
    </View>
  </View>;
}

export function VirtualTryOn({ profile }: { profile: Profile }) {
  const styles = useStyles();
  const { colors } = useTheme();
  const [config, setConfig] = useState<TryOnConfig | null>(null);
  const [step, setStep] = useState<Step>("input");
  const [video, setVideo] = useState<Media | null>(null);
  const [garment, setGarment] = useState<Media | null>(null);
  const [preference, setPreference] = useState("");
  const [job, setJob] = useState<TryOnJob | null>(null);
  const [stage, setStage] = useState(0);
  const [error, setError] = useState("");
  const [permissionBlocked, setPermissionBlocked] = useState(false);
  const [saving, setSaving] = useState(false);
  const [looks, setLooks] = useState<TryOnJob[]>([]);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const preferenceRef = useRef<TextInput>(null);

  const stopPolling = useCallback(() => { if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null; } }, []);
  useEffect(() => () => stopPolling(), [stopPolling]);
  useEffect(() => {
    api.tryonConfig().then(setConfig).catch(() => undefined);
    api.tryonLooks().then(setLooks).catch(() => undefined);
  }, []);

  const ensurePermission = async (): Promise<boolean> => {
    if (Platform.OS === "web") return true;
    const current = await ImagePicker.getMediaLibraryPermissionsAsync();
    if (current.granted) return true;
    if (!current.canAskAgain) { setPermissionBlocked(true); setError("Library access is off. Enable it in Settings to pick a video and garment."); return false; }
    const requested = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (requested.granted) return true;
    if (!requested.canAskAgain) setPermissionBlocked(true);
    setError("Allow library access so VYBE can use your clip and garment for the try-on.");
    return false;
  };

  const pickVideo = async () => {
    setError("");
    if (!(await ensurePermission())) return;
    const result = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["videos"], allowsEditing: false, videoMaxDuration: 15, quality: 1 });
    if (result.canceled || !result.assets[0]) return;
    const media = describeAsset(result.assets[0], VIDEO_EXT, "video/mp4", "input.mp4");
    if (!media) { setError("Unsupported video format. Please choose an MP4, MOV or WebM video."); return; }
    if (media.sizeBytes && media.sizeBytes > MAX_VIDEO_MB * 1024 * 1024) { setError(`Video is too large. Please keep it under ${MAX_VIDEO_MB} MB (about 5–10 seconds).`); return; }
    setVideo(media);
  };

  const pickGarment = async () => {
    setError("");
    if (!(await ensurePermission())) return;
    const result = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], allowsEditing: false, quality: 0.9 });
    if (result.canceled || !result.assets[0]) return;
    const media = describeAsset(result.assets[0], IMAGE_EXT, "image/jpeg", "garment.jpg");
    if (!media) { setError("Unsupported image format. Please choose a JPG, PNG or WebP image."); return; }
    if (media.sizeBytes && media.sizeBytes > MAX_IMAGE_MB * 1024 * 1024) { setError(`Garment image is too large. Please keep it under ${MAX_IMAGE_MB} MB.`); return; }
    setGarment(media);
  };

  const finish = (next: TryOnJob) => {
    stopPolling();
    setJob(next);
    if (next.status === "completed" && next.video_url) { setStage(4); setTimeout(() => setStep("result"), 500); }
    else { setError(next.error || GENERIC_ERROR); setStep("input"); }
  };

  const generate = async () => {
    if (!video || !garment) return;
    setError(""); setStep("generating"); setStage(1); setJob(null);
    try {
      const form = new FormData();
      form.append("video", (await toFormPart(video)) as Blob);
      form.append("garment", (await toFormPart(garment)) as Blob);
      form.append("preference", preference.trim());
      form.append("garment_slot", "top");
      const created = await api.tryonCreate(form);
      setJob(created); setStage(2);
      let networkFailures = 0;
      pollRef.current = setInterval(async () => {
        try {
          const next = await api.tryonStatus(created.id);
          networkFailures = 0;
          setJob(next);
          if (next.status === "processing") setStage(3);
          if (next.status === "completed" || next.status === "failed") finish(next);
        } catch {
          networkFailures += 1;
          if (networkFailures >= 5) { stopPolling(); setError("Network error while checking your try-on. Please check your connection and try again."); setStep("input"); }
        }
      }, 2500);
    } catch (err) {
      setError(err instanceof Error ? err.message : GENERIC_ERROR);
      setStep("input");
    }
  };

  const resetAll = () => { stopPolling(); setJob(null); setVideo(null); setGarment(null); setPreference(""); setError(""); setStage(0); setStep("input"); };
  const changeGarment = () => { setGarment(null); setError(""); setStep("input"); };
  const changePreference = () => { setError(""); setStep("input"); setTimeout(() => preferenceRef.current?.focus(), 250); };
  const saveLook = async () => {
    if (!job) return;
    setSaving(true);
    try { const saved = await api.tryonSave(job.id); setJob(saved); setLooks((items) => [saved, ...items.filter((item) => item.id !== saved.id)]); } catch (err) { setError(err instanceof Error ? err.message : "Could not save this look."); } finally { setSaving(false); }
  };

  const ready = Boolean(video && garment);
  const mode = job?.mode || config?.mode || "DEMO";

  return <LinearGradient colors={[colors.surfaceTertiary, colors.surfaceSecondary]} style={styles.wrap} testID="virtual-tryon-section">
    <View style={styles.inner}>
      <View style={styles.headerRow}>
        <LinearGradient colors={[colors.brandSecondary, colors.brandPrimary]} style={{ width: 46, height: 46, borderRadius: 15, alignItems: "center", justifyContent: "center" }}><Ionicons name="sparkles" size={22} color={colors.onBrandPrimary} /></LinearGradient>
        <View style={{ flex: 1, gap: 2 }}><Text style={styles.eyebrow}>New · Fashion AI</Text><Text style={styles.title}>✨ Virtual Try-On</Text></View>
        <ModeBadge mode={mode} />
      </View>
      <Text style={styles.subtitle}>See a garment on you before you buy it. Upload a short clip and a garment photo — Lucy 2.1 by Decart renders the try-on. You choose, VYBE adapts.</Text>
      {config && !config.configured ? <View style={styles.infoBanner} testID="tryon-demo-notice"><Text style={[styles.metaText, { color: colors.warning }]}>DEMO MODE</Text><Text style={styles.hint}>Lucy 2.1 isn&apos;t connected yet (no Decart API key on the server). The full upload → generation → result flow runs, and the result shows your original clip — not an AI-generated try-on. Add DECART_API_KEY to enable real generation.</Text></View> : null}

      {step === "input" ? <>
        <View style={styles.card} testID="tryon-video-card">
          <View style={styles.headerRow}><View style={styles.stepIndex}><Text style={styles.stepIndexText}>1</Text></View><Text style={styles.stepTitle}>Your video</Text></View>
          {video ? <>
            <View style={styles.previewBox}><VideoPreview uri={video.uri} /></View>
            <View style={styles.previewMeta}><Text style={styles.metaText} numberOfLines={1}>{video.name}{video.sizeBytes ? ` · ${formatBytes(video.sizeBytes)}` : ""}{video.durationMs ? ` · ${(video.durationMs / 1000).toFixed(1)}s` : ""}</Text></View>
            <View style={styles.actionRow}><SmallButton label="Replace video" icon="swap-horizontal" onPress={pickVideo} testID="tryon-video-replace" /><SmallButton label="Remove" icon="trash-outline" onPress={() => setVideo(null)} testID="tryon-video-remove" /></View>
          </> : <Pressable testID="tryon-video-pick" accessibilityRole="button" accessibilityLabel="Upload a short video of yourself" onPress={pickVideo} style={({ pressed }) => [styles.dropzone, pressed && { opacity: 0.8 }]}><Ionicons name="videocam-outline" size={30} color={colors.brandSecondary} /><Text style={styles.dropTitle}>Upload video</Text><Text style={styles.hint}>MP4 · MOV · WebM · up to {MAX_VIDEO_MB} MB · 5–10 seconds recommended</Text></Pressable>}
          <Text style={styles.hint}>For best results, use a clear 5–10 second video with your full body visible and minimal camera movement.</Text>
        </View>

        <View style={styles.card} testID="tryon-garment-card">
          <View style={styles.headerRow}><View style={styles.stepIndex}><Text style={styles.stepIndexText}>2</Text></View><Text style={styles.stepTitle}>Garment</Text></View>
          {garment ? <>
            <View style={styles.previewBox}><Image source={{ uri: garment.uri }} style={styles.previewImage} resizeMode="contain" accessibilityLabel="Preview of the selected garment" /></View>
            <View style={styles.previewMeta}><Text style={styles.metaText} numberOfLines={1}>{garment.name}{garment.sizeBytes ? ` · ${formatBytes(garment.sizeBytes)}` : ""}</Text></View>
            <View style={styles.actionRow}><SmallButton label="Replace garment" icon="swap-horizontal" onPress={pickGarment} testID="tryon-garment-replace" /><SmallButton label="Remove" icon="trash-outline" onPress={() => setGarment(null)} testID="tryon-garment-remove" /></View>
          </> : <Pressable testID="tryon-garment-pick" accessibilityRole="button" accessibilityLabel="Upload an image of the garment" onPress={pickGarment} style={({ pressed }) => [styles.dropzone, pressed && { opacity: 0.8 }]}><Ionicons name="shirt-outline" size={30} color={colors.brandPrimary} /><Text style={styles.dropTitle}>Upload garment</Text><Text style={styles.hint}>JPG · PNG · WebP · up to {MAX_IMAGE_MB} MB</Text></Pressable>}
          <Text style={styles.hint}>Use a clear image of the garment with minimal obstruction.</Text>
        </View>

        <View style={styles.card} testID="tryon-preference-card">
          <View style={styles.headerRow}><View style={styles.stepIndex}><Text style={styles.stepIndexText}>3</Text></View><Text style={styles.stepTitle}>What fit do you want?</Text></View>
          <TextInput ref={preferenceRef} testID="tryon-preference-input" accessibilityLabel="What fit do you want?" value={preference} onChangeText={setPreference} multiline maxLength={400} placeholder="I want an oversized fit but not extremely baggy." placeholderTextColor={colors.muted} style={styles.input} />
          {profile.style_note ? <Text style={styles.hint}>Your VYBE style note stays as context: &quot;{profile.style_note}&quot; — what you type here takes priority.</Text> : null}
        </View>

        {error ? <View style={styles.banner} testID="tryon-error"><Text style={styles.bannerText}>{error}</Text><View style={styles.actionRow}>{ready ? <SmallButton label="Try Again" icon="refresh" onPress={generate} testID="tryon-retry" /> : null}{permissionBlocked ? <SmallButton label="Open Settings" icon="settings-outline" onPress={() => Linking.openSettings()} testID="tryon-open-settings" /> : null}</View></View> : null}

        <Pressable testID="tryon-generate-button" accessibilityRole="button" accessibilityLabel="Try it on" accessibilityState={{ disabled: !ready }} disabled={!ready} onPress={generate} style={({ pressed }) => [styles.cta, !ready && styles.ctaDisabled, pressed && ready && { opacity: 0.8 }]}><Ionicons name="sparkles" size={18} color={ready ? colors.onBrandPrimary : colors.muted} /><Text style={[styles.ctaText, !ready && styles.ctaTextDisabled]}>✨ TRY IT ON</Text></Pressable>
        {!ready ? <Text style={[styles.hint, { textAlign: "center" }]}>{!video && !garment ? "Add your video and a garment to continue." : !video ? "Add your video to continue." : "Add a garment to continue."}</Text> : null}
      </> : null}

      {step === "generating" ? <View style={[styles.card, { gap: 14 }]} testID="tryon-loading">
        <LinearGradient colors={[colors.brandSecondary, colors.brandPrimary, colors.surfaceTertiary]} style={styles.loadingOrb}><ActivityIndicator color={colors.onBrandPrimary} size="large" /></LinearGradient>
        <Text style={[styles.title, { textAlign: "center", fontSize: 19 }]}>Creating your virtual try-on...</Text>
        {typeof job?.progress === "number" ? <Text style={[styles.metaText, { textAlign: "center" }]}>{Math.round(job.progress * (job.progress <= 1 ? 100 : 1))}%</Text> : null}
        <View>{STAGES.map((label, index) => { const active = index < stage; const current = index === stage - 1; return <View style={styles.stageRow} key={label}><View style={[styles.stageDot, active && styles.stageDotActive]}>{active ? <Ionicons name={current ? "sync" : "checkmark"} size={12} color={colors.onBrandPrimary} /> : null}</View><Text style={[styles.stageText, active && styles.stageTextActive]}>{label}...</Text></View>; })}</View>
        <Text style={[styles.hint, { textAlign: "center" }]}>{mode === "DEMO" ? "Demo pipeline — no Decart credits are used." : "Lucy 2.1 usually takes a minute or two for short clips."}</Text>
      </View> : null}

      {step === "result" && job?.video_url ? <View style={{ gap: 14 }} testID="tryon-result">
        <View style={styles.badgeRow}><Text style={[styles.title, { flex: 1, fontSize: 20 }]}>Your Virtual Try-On</Text><ModeBadge mode={job.mode} /></View>
        {job.mode === "DEMO" ? <View style={styles.infoBanner}><Text style={[styles.metaText, { color: colors.warning }]}>DEMO MODE RESULT</Text><Text style={styles.hint}>This is your original clip played back through the VYBE pipeline — not a Lucy 2.1 generation.{job.fallback_reason ? ` Reason: ${job.fallback_reason}.` : ""}</Text></View> : null}
        <ResultPlayer key={job.id} url={mediaUrl(job.video_url) as string} />
        <View style={styles.card}><Text style={styles.metaText}>Garment · {job.garment_slot}</Text>{job.preference ? <Text style={styles.subtitle}>Fit: &quot;{job.preference}&quot;</Text> : <Text style={styles.hint}>No fit preference given — VYBE used your saved style context.</Text>}<Text style={styles.hint}>Provider · {job.provider} · {job.model}</Text></View>
        {error ? <View style={styles.banner}><Text style={styles.bannerText}>{error}</Text></View> : null}
        <View style={styles.actionRow}>
          <Pressable testID="tryon-try-another" accessibilityRole="button" onPress={resetAll} style={({ pressed }) => [styles.secondary, pressed && { opacity: 0.75 }]}><Ionicons name="refresh" size={16} color={colors.onSurface} /><Text style={styles.secondaryText}>Try Another</Text></Pressable>
          <Pressable testID="tryon-change-garment" accessibilityRole="button" onPress={changeGarment} style={({ pressed }) => [styles.secondary, pressed && { opacity: 0.75 }]}><Ionicons name="shirt-outline" size={16} color={colors.onSurface} /><Text style={styles.secondaryText}>Change Garment</Text></Pressable>
          <Pressable testID="tryon-change-preference" accessibilityRole="button" onPress={changePreference} style={({ pressed }) => [styles.secondary, pressed && { opacity: 0.75 }]}><Ionicons name="create-outline" size={16} color={colors.onSurface} /><Text style={styles.secondaryText}>Change Preference</Text></Pressable>
          <Pressable testID="tryon-save-look" accessibilityRole="button" disabled={saving || job.saved} onPress={saveLook} style={({ pressed }) => [styles.secondary, job.saved && { borderColor: colors.brandPrimary }, pressed && { opacity: 0.75 }]}>{saving ? <ActivityIndicator color={colors.onSurface} /> : <><Ionicons name={job.saved ? "bookmark" : "bookmark-outline"} size={16} color={job.saved ? colors.brandPrimary : colors.onSurface} /><Text style={styles.secondaryText}>{job.saved ? "Saved" : "Save Look"}</Text></>}</Pressable>
        </View>
      </View> : null}

      {looks.length ? <View style={styles.card} testID="tryon-saved-looks"><Text style={styles.stepTitle}>Saved looks · {looks.length}</Text>{looks.slice(0, 5).map((item) => <Pressable key={item.id} accessibilityRole="button" accessibilityLabel={`Open saved look from ${new Date(item.created_at).toLocaleDateString()}`} onPress={() => { stopPolling(); setJob(item); setError(""); setStep("result"); }} style={styles.lookRow}><Image source={{ uri: mediaUrl(item.garment_url) as string }} style={styles.lookThumb} resizeMode="cover" /><View style={{ flex: 1 }}><Text style={styles.lookTitle} numberOfLines={1}>{item.preference || "Saved try-on"}</Text><Text style={styles.lookMeta}>{new Date(item.created_at).toLocaleDateString()} · {item.mode === "DEMO" ? "Demo" : "Lucy 2.1"}</Text></View><Ionicons name="chevron-forward" size={16} color={colors.muted} /></Pressable>)}</View> : null}
    </View>
  </LinearGradient>;
}
