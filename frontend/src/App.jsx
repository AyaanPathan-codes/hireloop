import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout.jsx";
import LoginPage from "./auth/LoginPage.jsx";
import ProtectedRoute from "./auth/ProtectedRoute.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Profile from "./pages/Profile.jsx";
import ResumeUpload from "./pages/ResumeUpload.jsx";
import Jobs from "./pages/Jobs.jsx";
import JobNew from "./pages/JobNew.jsx";
import JobDetail from "./pages/JobDetail.jsx";
import Tailor from "./pages/Tailor.jsx";
import Resumes from "./pages/Resumes.jsx";
import AtsCheck from "./pages/AtsCheck.jsx";
import AtsResume from "./pages/AtsResume.jsx";
import Privacy from "./pages/Privacy.jsx";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/privacy" element={<Privacy />} />
      <Route
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >
        <Route path="/" element={<Dashboard />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/resume" element={<ResumeUpload />} />
        <Route path="/jobs" element={<Jobs />} />
        <Route path="/jobs/new" element={<JobNew />} />
        <Route path="/jobs/:id" element={<JobDetail />} />
        <Route path="/tailor/:id" element={<Tailor />} />
        <Route path="/resumes" element={<Resumes />} />
        <Route path="/tracker" element={<Navigate to="/" replace />} />
        <Route path="/ats" element={<AtsCheck />} />
        <Route path="/ats-resume" element={<AtsResume />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
