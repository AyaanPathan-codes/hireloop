import { api } from "./client.js";

export const startTailor = (jobId, pages, source = null) =>
  api("/tailor", { method: "POST", body: { job_id: jobId, pages, source } });
export const listSources = () => api("/tailor/sources");
export const getTailor = (id) => api(`/tailor/${id}`);
export const listTailors = (jobId) => api(`/tailor${jobId ? `?job_id=${jobId}` : ""}`);
export const getQuota = () => api("/tailor/quota");
export const rebuildTailor = (id, body) => api(`/tailor/${id}/rebuild`, { method: "POST", body });
// Links work for 10 minutes: fetch one right before opening it.
export const downloadLink = (id, format, inline = false) =>
  api(`/tailor/${id}/download?format=${format}${inline ? "&inline=true" : ""}`);
export const startTailorFromUpload = (jobId, pages, file) => {
  const body = new FormData();
  body.append("job_id", jobId);
  body.append("pages", String(pages));
  body.append("file", file);
  return api("/tailor/upload", { method: "POST", body });
};
