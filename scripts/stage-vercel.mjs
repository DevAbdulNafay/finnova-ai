// Stage only runtime inputs. Never deploy the checkout, local environments or databases.
import { copyFileSync, existsSync, lstatSync, mkdirSync, readdirSync, writeFileSync } from "node:fs";
import { dirname, join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const stage = join(root, "logs", "vercel");
const staged = new Set();

function include(source, target, allowed) {
  const path = join(root, source);
  const stat = lstatSync(path);
  if (stat.isSymbolicLink()) throw Error("Unexpected symlink in " + source);
  if (stat.isDirectory()) {
    for (const name of readdirSync(path)) {
      if (name.startsWith(".") || name === "__pycache__") continue;
      include(join(source, name), join(target, name), allowed);
    }
  } else if (stat.isFile() && (!allowed || allowed.test(source))) {
    const out = join(stage, target);
    mkdirSync(dirname(out), { recursive: true });
    copyFileSync(path, out);
    staged.add(out);
  }
}

include("vercel.json", "vercel.json");
include("deploy/main.py", "deploy/main.py");
for (const file of [".python-version", "pyproject.toml", "uv.lock"]) {
  include(file, file);
}
include("api", "api", /\.py$/);
include("src/client_translator", "src/client_translator", /\.(py|md|json|html)$/);
include("config", "config", /\.yaml$/);
include("data/synthetic", "data/synthetic", /\.csv$/);
include("data/templates/financials_template.xlsx", "data/templates/financials_template.xlsx");
for (const file of ["package.json", "package-lock.json", "next.config.ts", "tsconfig.json"]) {
  include("web/" + file, "web/" + file);
}
for (const dir of ["app", "components", "lib", "public"]) {
  if (existsSync(join(root, "web", dir))) {
    include("web/" + dir, "web/" + dir, /\.(ts|tsx|css|ico|svg|png|webp|woff2)$/);
  }
}
writeFileSync(join(stage, ".vercelignore"), ".env*\n**/.env*\n.gitignore\n.vercel\n**/__pycache__/**\n**/*.pyc\n");
for (const file of readdirSync(stage, { recursive: true, withFileTypes: true })) {
  const path = join(file.parentPath, file.name);
  const name = relative(stage, path);
  if (file.isSymbolicLink()) throw Error("Unexpected symlink in " + name);
  if (file.isDirectory() || staged.has(path) || name.startsWith(".vercel" + sep)) continue;
  if (name.endsWith(".pyc") && name.split(sep).includes("__pycache__")) continue;
  if (![".gitignore", ".vercelignore", ".env.local"].includes(name)) {
    throw Error("Unexpected file in deployment stage: " + name);
  }
}
console.log("Staged", staged.size, "runtime files in logs/vercel.");
