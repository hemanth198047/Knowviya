import { useEffect, useState } from "react";

export const THEMES = ["light", "sepia", "dark"] as const;

export const stored = (key: string, fallback: string) => {
  try {
    return localStorage.getItem(key) ?? fallback;
  } catch {
    return fallback;
  }
};
export const store = (key: string, value: string) => {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* preference only */
  }
};

/** The reading theme, shared by every screen. */
export function useTheme() {
  const [theme, setTheme] = useState(() => stored("theme", "light"));
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    store("theme", theme);
  }, [theme]);
  const next = () => setTheme((t) => THEMES[(THEMES.indexOf(t as (typeof THEMES)[number]) + 1) % THEMES.length]);
  return [theme, next] as const;
}
