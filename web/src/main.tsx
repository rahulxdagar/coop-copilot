import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/archivo/wdth.css";
import "@fontsource-variable/spline-sans-mono/index.css";
import "./styles/base.css";
import "./styles/hero.css";
import "./styles/feed.css";
import "./styles/reader.css";
import "./styles/tracker.css";
import { App } from "./App.tsx";
import { enter, Private } from "./Private.tsx";

const root = document.getElementById("root");
if (root) {
  createRoot(root).render(
    <StrictMode>
      {import.meta.env.MODE === "private" ? <Private entry={enter()} /> : <App />}
    </StrictMode>,
  );
}
