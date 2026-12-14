import "server-only";

/** Destinos y secretos: solo existen en el servidor. Falta algo → 503. */

export class UpstreamError extends Error {
  constructor(readonly status: number) {
    super(`upstream ${status}`);
  }
}

const SHOP = /^[a-z0-9][a-z0-9-]{0,60}\.myshopify\.com$/;
const MERCHANT_KEY = /^cgshp_(live|test)_[A-Za-z0-9_-]{43}$/;

function need(name: string) {
  const value = (process.env[name] ?? "").trim();
  if (!value) throw new UpstreamError(503);
  return value;
}

export function shopConfig() {
  const shop = need("SHOPIFY_SHOP");
  if (!SHOP.test(shop)) throw new UpstreamError(503);
  return { shop, clientId: need("SHOPIFY_CLIENT_ID"), clientSecret: need("SHOPIFY_CLIENT_SECRET") };
}

export function gatewayConfig() {
  let url: URL;
  try {
    url = new URL(need("CODI_SHOPIFY_API_BASE"));
  } catch {
    throw new UpstreamError(503);
  }
  // Destino permitido: solo un API Gateway de AWS por https.
  if (url.protocol !== "https:" || url.username || url.password || !/\.execute-api\.[a-z0-9-]+\.amazonaws\.com$/.test(url.hostname)) {
    throw new UpstreamError(503);
  }
  const key = need("CODI_SHOPIFY_API_KEY");
  if (!MERCHANT_KEY.test(key)) throw new UpstreamError(503);
  return { origin: url.origin, key };
}

export function ticketSecret() {
  const value = need("TICKET_SECRET");
  if (value.length < 32) throw new UpstreamError(503);
  return value;
}

export async function request(url: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(url, { ...init, cache: "no-store", redirect: "error", signal: AbortSignal.timeout(25_000) });
  } catch {
    throw new UpstreamError(502);
  }
}

export const text = (v: unknown, max = 80) => (typeof v === "string" ? v.slice(0, max) : "");
export const obj = (v: unknown) => (v && typeof v === "object" ? (v as Record<string, unknown>) : {});
export const list = (v: unknown) => (Array.isArray(v) ? v.map(obj) : []);

export async function json(response: Response) {
  try {
    return obj(await response.json());
  } catch {
    throw new UpstreamError(502);
  }
}
