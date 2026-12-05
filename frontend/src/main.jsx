import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App.jsx";
import { AuthProvider } from "./auth/AuthProvider.jsx";
import { supabaseConfigured } from "./auth/supabase.js";
import "./index.css";

const queryClient = new QueryClient({ defaultOptions: { queries: { retry: 1 } } });

function SetupMissing() {
  return (
    <main className="mx-auto max-w-3xl p-8 font-sans text-slate-800">
      <h1 className="text-2xl font-medium">GetTailrd: setup needed</h1>
      <p className="mt-2">
        Fill in <code>VITE_SUPABASE_URL</code> and <code>VITE_SUPABASE_ANON_KEY</code> in{" "}
        <code>frontend/.env</code> (Supabase → Project Settings → API), then restart{" "}
        <code>npm run dev</code>.
      </p>
    </main>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    {supabaseConfigured ? (
      <QueryClientProvider client={queryClient}>
        <AuthProvider>
          <BrowserRouter>
            <App />
          </BrowserRouter>
        </AuthProvider>
      </QueryClientProvider>
    ) : (
      <SetupMissing />
    )}
  </React.StrictMode>
);
