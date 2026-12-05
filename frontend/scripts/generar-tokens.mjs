// Genera src/estilos/tokens.css a partir de docs/04-experiencia/rumbo-tokens.json.
// Uso (desde frontend/): npm run tokens
// El archivo generado se sube al repositorio: el contenedor no ve la carpeta docs/.
import { readFileSync, writeFileSync } from "node:fs";

const [origen, destino] = process.argv.slice(2);
if (!origen || !destino) {
  console.error("Uso: node scripts/generar-tokens.mjs <rumbo-tokens.json> <tokens.css>");
  process.exit(1);
}
const tokens = JSON.parse(readFileSync(origen, "utf8"));

const claro = [];
const oscuro = [];
for (const color of tokens.color.tokens) {
  claro.push(`  --${color.name}: ${color.value.light};`);
  oscuro.push(`  --${color.name}: ${color.value.dark};`);
}

const generales = [];
for (const [nombre, valor] of Object.entries(tokens.type.families)) {
  generales.push(`  --font-${nombre}: ${valor};`);
}
for (const grupo of tokens.type.groups) {
  for (const estilo of grupo.styles) {
    generales.push(`  --text-${estilo.name}-size: ${estilo.fontSize};`);
    generales.push(`  --text-${estilo.name}-line: ${estilo.lineHeight};`);
    generales.push(`  --text-${estilo.name}-weight: ${estilo.fontWeight};`);
  }
}
for (const espacio of tokens.spacing.tokens) generales.push(`  --${espacio.name}: ${espacio.value};`);
for (const radio of tokens.radius.tokens) generales.push(`  --${radio.name}: ${radio.value};`);

const css = `/* Generado por scripts/generar-tokens.mjs desde rumbo-tokens.json (${tokens.name} v${tokens.version}). No editar a mano. */

:root {
${generales.join("\n")}
${claro.join("\n")}
}

/* Tema oscuro elegido por el usuario */
:root[data-tema="oscuro"] {
${oscuro.join("\n")}
}

/* Sin elección: sigue al sistema operativo */
@media (prefers-color-scheme: dark) {
  :root:not([data-tema="claro"]) {
${oscuro.map((l) => "  " + l).join("\n")}
  }
}
`;
writeFileSync(destino, css);
console.log(`Tokens escritos en ${destino}: ${claro.length} colores, ${generales.length} variables generales.`);
