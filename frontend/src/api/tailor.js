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

// ATS resume in one step: pasted job description (optional), from profile / saved resume / new file.
export const quickTailor = ({ jobDescription, jobTitle, company, source, file, pages }) => {
  const body = new FormData();
  if (jobDescription) body.append("job_description", jobDescription);
  if (jobTitle) body.append("job_title", jobTitle);
  if (company) body.append("company", company);
  if (source) body.append("source", source);
  if (file) body.append("file", file);
  body.append("pages", String(pages));
  return api("/tailor/quick", { method: "POST", body });
};
export const deleteTailor = (id) => api(`/tailor/${id}`, { method: "DELETE" });
