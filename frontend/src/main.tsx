import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import App from "./App";
import { applyTheme, readThemePreference, resolveTheme } from "./lib/theme";

// Apply theme immediately before first render to avoid a flash of the wrong palette.
applyTheme(resolveTheme(readThemePreference()));

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
