import { api } from "./client.js";

export const getHealth = () => api("/health", { auth: false });
export const getMe = () => api("/me");
