import { useEffect, useState } from "react";

// Theme: "light", "dark" or "system" (follows the device). Stored on this device only.
const KEY = "theme";
const media = () => window.matchMedia("(prefers-color-scheme: dark)");

export const storedTheme = () => localStorage.getItem(KEY) || "system";

export function applyTheme(theme) {
  const dark = theme === "dark" || (theme === "system" && media().matches);
  document.documentElement.classList.toggle("dark", dark);
}

export function useTheme() {
  const [theme, setTheme] = useState(storedTheme);
  useEffect(() => {
    applyTheme(theme);
    if (theme !== "system") return undefined;
    const m = media();
    const onChange = () => applyTheme("system");
    m.addEventListener("change", onChange);
    return () => m.removeEventListener("change", onChange);
  }, [theme]);
  const choose = (t) => {
    localStorage.setItem(KEY, t);
    setTheme(t);
  };
  return [theme, choose];
}
