import { useMemo } from "react";
import { Appearance, StyleSheet, useColorScheme } from "react-native";

export type ColorScheme = "dark";

const dark = {
  surface: "#090824",
  onSurface: "#F8FAFC",
  surfaceSecondary: "#11102F",
  onSurfaceSecondary: "#CBD5E1",
  surfaceTertiary: "#17153A",
  onSurfaceTertiary: "#94A3B8",
  surfaceInverse: "#FFFFFF",
  onSurfaceInverse: "#090824",
  brand: "#8B5CF6",
  onBrand: "#FFFFFF",
  brandPrimary: "#8B5CF6",
  onBrandPrimary: "#FFFFFF",
  brandSecondary: "#3B82F6",
  onBrandSecondary: "#FFFFFF",
  brandTertiary: "#22C55E",
  onBrandTertiary: "#090824",
  success: "#22C55E",
  onSuccess: "#090824",
  warning: "#F59E0B",
  onWarning: "#090824",
  error: "#EF4444",
  onError: "#FFFFFF",
  info: "#3B82F6",
  onInfo: "#FFFFFF",
  border: "#272554",
  borderStrong: "#8B5CF6",
  divider: "#1E1C45",
  muted: "#94A3B8",
} as const;

export type ThemeColors = typeof dark;
export const themes = { dark };
export const defaultScheme: ColorScheme = "dark";

export function setColorScheme(scheme: ColorScheme | null) {
  Appearance.setColorScheme?.(scheme ?? "dark");
}

setColorScheme("dark");

export function useTheme(): { scheme: ColorScheme; colors: ThemeColors } {
  useColorScheme();
  return { scheme: "dark", colors: themes.dark };
}

export function makeStyles<T extends StyleSheet.NamedStyles<T> | StyleSheet.NamedStyles<any>>(
  factory: (colors: ThemeColors) => T & StyleSheet.NamedStyles<any>,
): () => T {
  return function useStyles(): T {
    const { colors } = useTheme();
    return useMemo(() => StyleSheet.create(factory(colors)), [colors]);
  };
}