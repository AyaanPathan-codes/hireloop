import { useQuery } from "@tanstack/react-query";
import { getHealth } from "../api/auth.js";
import { signOut } from "../auth/AuthProvider.jsx";
import { useMe } from "../hooks/useMe.js";

export default function Dashboard() {
  const me = useMe();
  const health = useQuery({ queryKey: ["health"], queryFn: getHealth });

  return (
    <main style={{ fontFamily: "system-ui, sans-serif", padding: "2rem", maxWidth: 640 }}>
      <h1 style={{ fontSize: 28, fontWeight: 500 }}>Hireloop</h1>
      <p style={{ color: "#555" }}>Tailored resumes you can defend, for any job you find.</p>
      <p>Backend: {health.isLoading ? "checking..." : health.isError ? "not reachable" : "connected"}</p>
      <p>
        Logged in as:{" "}
        {me.isLoading ? "..." : me.isError ? `error (${me.error.message})` : me.data.email}
      </p>
      <button onClick={signOut}>Log out</button>
    </main>
  );
}
