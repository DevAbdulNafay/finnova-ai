// Build Firebase Hosting independently of the regular Next server. Only the
// static export is published. The backend .env and databases stay outside it.
import { spawnSync } from "node:child_process";
import { copyFileSync, cpSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { parseEnv } from "node:util";

const root = fileURLToPath(new URL("../", import.meta.url));
const web = join(root, "web");
const emulator = process.argv.includes("--emulator");
const preview = process.argv.includes("--account-preview");
const stage = join(root, "logs", emulator ? "firebase-test" : preview ? "firebase-web" : "firebase-release");
const local = join(web, ".env.local");
const config = { ...(existsSync(local) ? parseEnv(readFileSync(local, "utf8")) : {}), ...process.env };
if (emulator && preview) throw Error("Choose either the local emulator or the account preview.");
const env = { ...process.env, FIREBASE_STATIC: "1", NEXT_PUBLIC_ACCOUNT_PREVIEW: preview ? "1" : "0" };
for (const name of ["API_KEY", "AUTH_DOMAIN", "PROJECT_ID", "STORAGE_BUCKET", "MESSAGING_SENDER_ID", "APP_ID"]) {
  const key = "NEXT_PUBLIC_FIREBASE_" + name;
  if (!config[key]) throw Error("Missing " + key);
  env[key] = config[key];
}
if (env.NEXT_PUBLIC_FIREBASE_PROJECT_ID !== "finnova-pro") throw Error("Unexpected Firebase project");
env.NEXT_PUBLIC_FIREBASE_GOOGLE_SIGN_IN = config.NEXT_PUBLIC_FIREBASE_GOOGLE_SIGN_IN || "0";
env.NEXT_PUBLIC_API_URL = "/";
if (emulator) {
  env.NEXT_PUBLIC_API_URL = "http://127.0.0.1:8011";
} else if (!preview) {
  if (!process.env.FIREBASE_API_ORIGIN) {
    throw Error("Set FIREBASE_API_ORIGIN to the deployed HTTPS API before building a release.");
  }
  const api = new URL(process.env.FIREBASE_API_ORIGIN);
  if (api.protocol !== "https:" || api.origin !== api.href.replace(/\/$/, "")) {
    throw Error("FIREBASE_API_ORIGIN must be an HTTPS origin");
  }
  for (const origin of ["https://finnova-pro.web.app", "https://finnova-pro.firebaseapp.com"]) {
    const res = await fetch(api.origin + "/api/ready", {
      headers: { Origin: origin }, redirect: "error", signal: AbortSignal.timeout(60000),
    });
    if (!res.ok || (await res.json()).status !== "ready" ||
        res.headers.get("access-control-allow-origin") !== origin) {
      throw Error("Report service or production CORS is not ready for " + origin);
    }
  }
  env.NEXT_PUBLIC_API_URL = api.origin;
}

mkdirSync(stage, { recursive: true });
if (emulator || preview) {
  const { hosting } = JSON.parse(readFileSync(join(root, "firebase.json"), "utf8"));
  if (emulator) delete hosting.site;
  hosting.public = "out";
  const emulators = emulator ? { hosting: { host: "127.0.0.1", port: 3011 }, ui: { enabled: false } } : undefined;
  writeFileSync(join(stage, "firebase.json"), JSON.stringify({ hosting, emulators }, null, 2));
}
for (const file of ["package.json", "package-lock.json", "next.config.ts", "tsconfig.json"]) {
  copyFileSync(join(web, file), join(stage, file));
}
for (const dir of ["app", "components", "lib", "public"]) {
  if (!existsSync(join(web, dir))) continue;
  cpSync(join(web, dir), join(stage, dir), {
    recursive: true,
    filter: (file) => !["app/w", "app/c"].includes(relative(web, file).split(sep).join("/")),
  });
}
for (const route of ["c/shell", "w/shell/review", "w/shell/lab"]) {
  const folder = join(stage, "app", route);
  mkdirSync(folder, { recursive: true });
  writeFileSync(join(folder, "page.tsx"), 'export { default } from "@/components/firebase-route";\n');
}
function run(command, args) {
  const result = spawnSync(command, args, {
    cwd: stage, stdio: "inherit", env, windowsHide: true,
  });
  if (result.status !== 0) throw Error("Firebase build failed.");
}
if (!process.argv.includes("--reuse-install")) {
  if (process.platform === "win32") run("cmd.exe", ["/d", "/c", "npm ci --no-audit --no-fund"]);
  else run("npm", ["ci", "--no-audit", "--no-fund"]);
}
run(process.execPath, ["node_modules/next/dist/bin/next", "build"]);
for (const file of ["index.html", "reports.html", "w/shell/review.html", "w/shell/lab.html", "c/shell.html"]) {
  if (!existsSync(join(stage, "out", file))) throw Error("Missing export " + file);
}
console.log(emulator ? "Local test export ready." :
  preview ? "Account preview built. Use a preview channel." : "Hosting export ready.");
