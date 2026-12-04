import { api } from "./client.js";

export const getProfile = () => api("/profile");
export const saveProfile = (data) => api("/profile", { method: "PUT", body: data });
export const getMissingInfo = () => api("/profile/missing-info");
export const startLinkCheck = () => api("/profile/check-links", { method: "POST" });
export const getLinkCheck = (jobId) => api(`/profile/check-links/${jobId}`);
