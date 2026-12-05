import { api } from "./client.js";

// decision: "confirmed" (evidence required: where they used it) | "declined"
export const answerSkill = (skill, decision, evidence) =>
  api("/skills/confirm", { method: "POST", body: { skill, decision, evidence } });
export const listAnswers = () => api("/skills/answers");
export const forgetAnswer = (skillId) => api(`/skills/answers/${skillId}`, { method: "DELETE" });
