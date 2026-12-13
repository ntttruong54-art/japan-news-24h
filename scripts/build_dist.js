const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "..");
const dist = path.join(root, "dist");

fs.rmSync(dist, { recursive: true, force: true });
fs.mkdirSync(dist, { recursive: true });

for (const entry of ["index.html", "css", "js", "data", "images"]) {
  const src = path.join(root, entry);
  if (fs.existsSync(src)) {
    fs.cpSync(src, path.join(dist, entry), { recursive: true });
  }
}

console.log("Built static dist/:", fs.readdirSync(dist));
