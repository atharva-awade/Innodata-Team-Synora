// Copy the single-file build next to the Python package, where `synora report`
// fills in the data placeholder. The placeholder must survive minification.
import { copyFileSync, mkdirSync, readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const built = resolve(here, "../dist/index.html");
const target = resolve(here, "../../synora/ui/report.html");
if (!readFileSync(built, "utf8").includes("/*__SYNORA_DATA__*/null")) {
  throw new Error("data placeholder missing from the build");
}
mkdirSync(dirname(target), { recursive: true });
copyFileSync(built, target);
console.log(`published ${target}`);
