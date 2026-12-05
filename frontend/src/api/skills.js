import { api } from "./client.js";

// decision: "confirmed" (evidence required: where they used it) | "declined"
export const answerSkill = (skill, decision, evidence) =>
  api("/skills/confirm", { method: "POST", body: { skill, decision, evidence } });
