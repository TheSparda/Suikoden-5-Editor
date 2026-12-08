/* Runs the gear text test (issue #56): the Gear view's name and description
 * edits write the localized text bank the US game actually displays, through
 * the verbatim web glue adapters, on a front slice of the real ISO. Skips
 * cleanly without python3 (or without an ISO, the script itself handles
 * that), so minimal CI never breaks. */
import { spawnSync } from "child_process";
import path from "path";
import { fileURLToPath } from "url";
const here = path.dirname(fileURLToPath(import.meta.url));
if (spawnSync("python3", ["--version"], { encoding: "utf8" }).status !== 0) {
  console.log("SKIP gear-text: python3 not found."); process.exit(0);
}
const r = spawnSync("python3", [path.join(here, "gear_text.py")], { stdio: "inherit" });
process.exit(r.status || 0);
