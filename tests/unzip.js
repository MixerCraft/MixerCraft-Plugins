// Unpacks a plugin package with Node alone, so the tests need no unzip program (Windows has none).
// Reads the zip's central directory; entries are stored or deflated, which is all a .mc uses.

const fs = require("node:fs");
const path = require("node:path");
const zlib = require("node:zlib");

module.exports = function unzip(file, into) {
  const zip = fs.readFileSync(file);
  // The end record is the last thing in the file, after at most 64 KB of comment.
  const end = zip.lastIndexOf(Buffer.from([0x50, 0x4b, 0x05, 0x06]));
  if (end < 0) throw new Error(`${file} is not a zip`);

  let entry = zip.readUInt32LE(end + 16);
  for (let left = zip.readUInt16LE(end + 10); left > 0; left--) {
    const method = zip.readUInt16LE(entry + 10);
    const size = zip.readUInt32LE(entry + 20);
    const nameLength = zip.readUInt16LE(entry + 28);
    const header = zip.readUInt32LE(entry + 42);
    const name = zip.toString("utf8", entry + 46, entry + 46 + nameLength);
    entry += 46 + nameLength + zip.readUInt16LE(entry + 30) + zip.readUInt16LE(entry + 32);

    const target = path.resolve(into, name);
    if (!target.startsWith(path.resolve(into) + path.sep)) throw new Error(`unsafe path in zip: ${name}`);
    if (name.endsWith("/")) continue;

    // The file's own header has its own name and extra lengths, before the data.
    const start = header + 30 + zip.readUInt16LE(header + 26) + zip.readUInt16LE(header + 28);
    const data = zip.subarray(start, start + size);
    if (method !== 0 && method !== 8) throw new Error(`unknown compression in zip: ${name}`);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, method === 8 ? zlib.inflateRawSync(data) : data);
  }
};
