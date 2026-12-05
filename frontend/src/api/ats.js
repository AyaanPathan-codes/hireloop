import { api } from "./client.js";

// Paste text or a PDF/DOCX file; the job description is optional. Nothing is saved.
export const checkAts = ({ text, file, jobDescription }) => {
  const body = new FormData();
  if (file) body.append("file", file);
  if (text) body.append("text", text);
  if (jobDescription) body.append("job_description", jobDescription);
  return api("/ats/check", { method: "POST", body });
};
