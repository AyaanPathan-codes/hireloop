import { api } from "./client.js";

export const STATUSES = [
  { key: "saved", label: "Saved" },
  { key: "applied", label: "Applied" },
  { key: "interview", label: "Interview" },
  { key: "offer", label: "Offer" },
  { key: "rejected", label: "Rejected" },
];

export const listApplications = (jobId) => api(`/applications${jobId ? `?job_id=${jobId}` : ""}`);
export const addApplication = (body) => api("/applications", { method: "POST", body });
export const updateApplication = (id, body) => api(`/applications/${id}`, { method: "PATCH", body });
export const markApplied = (id, tailoredResumeId = null) =>
  api(`/applications/${id}/mark-applied`, { method: "POST", body: { tailored_resume_id: tailoredResumeId } });
export const deleteApplication = (id) => api(`/applications/${id}`, { method: "DELETE" });
export const referralMessage = (jobId, body) => api(`/jobs/${jobId}/referral-message`, { method: "POST", body });

// Dates: the API speaks ISO timestamps; date inputs speak yyyy-mm-dd in the user's own time zone.
export const toDateInput = (iso) => {
  if (!iso) return "";
  const d = new Date(iso);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
export const fromDateInput = (value) => (value ? new Date(`${value}T09:00:00`).toISOString() : null);
export const shortDate = (iso) => new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short" });

// "today", "in 3 days", "2 days ago"
export const relativeDay = (iso) => {
  const start = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const days = Math.round((start(new Date(iso)) - start(new Date())) / 86400000);
  if (days === 0) return "today";
  if (days === 1) return "tomorrow";
  if (days === -1) return "yesterday";
  return days > 0 ? `in ${days} days` : `${-days} days ago`;
};
