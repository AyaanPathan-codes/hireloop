import { api } from "./client.js";

export const listJobs = (params) => {
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v != null));
  return api(`/jobs?${qs}`);
};
export const getJob = (id) => api(`/jobs/${id}`);
export const pasteJob = (data) => api("/jobs/manual", { method: "POST", body: data });
export const jobFromUrl = (url) => api("/jobs/from-url", { method: "POST", body: { url } });
export const updateJob = (id, data) => api(`/jobs/${id}`, { method: "PATCH", body: data });
