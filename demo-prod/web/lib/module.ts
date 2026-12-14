import "server-only";
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import path from "node:path";

/** Datos leídos del zip que esta misma página ofrece para descargar. */

export const ZIP_NAME = "codi-gateway-shopify.zip";

export async function readPackage() {
  const bytes = await readFile(path.join(process.cwd(), "public", ZIP_NAME));
  return {
    sha256: createHash("sha256").update(bytes).digest("hex"),
    kilobytes: Math.round(bytes.length / 1024),
    files: listZip(bytes),
  };
}

/** Lista el directorio central del zip (sin descomprimir nada). */
function listZip(zip: Buffer) {
  const end = zip.lastIndexOf(Buffer.from([0x50, 0x4b, 0x05, 0x06]));
  if (end < 0) return [];
  const count = zip.readUInt16LE(end + 10);
  let at = zip.readUInt32LE(end + 16);
  const files: { name: string; bytes: number }[] = [];
  for (let i = 0; i < count; i++) {
    const size = zip.readUInt32LE(at + 24);
    const nameLength = zip.readUInt16LE(at + 28);
    const skip = nameLength + zip.readUInt16LE(at + 30) + zip.readUInt16LE(at + 32);
    const name = zip.toString("utf8", at + 46, at + 46 + nameLength);
    if (!name.endsWith("/")) files.push({ name, bytes: size });
    at += 46 + skip;
  }
  return files;
}
