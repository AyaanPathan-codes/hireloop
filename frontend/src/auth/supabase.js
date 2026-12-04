import { createClient } from "@supabase/supabase-js";

const url = import.meta.env.VITE_SUPABASE_URL;
const anonKey = import.meta.env.VITE_SUPABASE_ANON_KEY;

// False until frontend/.env has real values; main.jsx shows a setup message instead of a blank page.
export const supabaseConfigured = Boolean(url && anonKey && !url.includes("YOUR_PROJECT"));

// Used only for login/session. Data always goes through FastAPI (CLAUDE.md section 4).
export const supabase = supabaseConfigured ? createClient(url, anonKey) : null;
