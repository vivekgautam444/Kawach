/* ==========================================================================
   KAWACH – Runtime configuration
   Set your backend API URL here or via environment variable before deployment.
   ========================================================================== */

// For Vercel deployment, set this in Vercel Project Settings > Environment Variables
// as VITE_API_BASE or inject via a <script> tag before this file loads.
window.__KAWACH_API_BASE = window.__KAWACH_API_BASE || "http://127.0.0.1:5000";
