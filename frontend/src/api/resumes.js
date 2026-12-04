import { api } from "./client.js";

export const uploadResume = (file) => {
  const body = new FormData();
  body.append("file", file);
  return api("/resumes", { method: "POST", body });
};
export const getResume = (id) => api(`/resumes/${id}`);
export const applyResume = (id, edited) =>
  api(`/resumes/${id}/apply-to-profile`, { method: "POST", body: edited });
