// The hosting accepts at most 4.5 MB per request, and phone photos are often larger.

import { ApiRequestError } from "./api";

const SMALL_ENOUGH = 3 * 1024 * 1024;
const MAX_UPLOAD = 4 * 1024 * 1024;
const MAX_SIDE = 2400; // pixels; small print on an invoice stays readable

/** Shrinks a large photo in the browser before upload. Small photos are sent as they are. */
export async function preparePhoto(file: File): Promise<File> {
  if (file.size <= SMALL_ENOUGH) return file;
  const bitmap = await createImageBitmap(file).catch(() => null);
  if (!bitmap) throw new ApiRequestError(0, "bad_file", "This photo could not be opened. Please use a PNG, JPEG or WebP photo.");
  const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  canvas.getContext("2d")?.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close();
  const blob = await new Promise<Blob | null>((done) => canvas.toBlob(done, "image/jpeg", 0.85));
  if (!blob) throw new ApiRequestError(0, "bad_file", "This photo could not be prepared. Please try another one.");
  return checkSize(new File([blob], "invoice.jpg", { type: "image/jpeg" }));
}

export function checkSize(file: File): File {
  if (file.size > MAX_UPLOAD) throw new ApiRequestError(0, "bad_file", "The file is larger than 4 MB. Please choose a smaller one.");
  return file;
}
