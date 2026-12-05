import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./app/App";
import { aplicarTemaInicial } from "./app/tema";
import "./estilos/tokens.css";
import "./estilos/base.css";

aplicarTemaInicial();

const raiz = document.getElementById("raiz");
if (!raiz) throw new Error("Falta el elemento #raiz en index.html");

createRoot(raiz).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
