import "server-only";
import { createHmac, timingSafeEqual } from "node:crypto";
import QRCode from "qrcode";
import { gatewayConfig, json, request, text, ticketSecret, UpstreamError } from "./config";
import { accessToken, createPendingOrder, readOrderStatus, readShop, recentOrders, shopDomain } from "./shopify";
import type { ChargeState, Method, NewCharge, Report } from "./types";

/** Única salida hacia el backend de cobros. La llave de comercio nunca sale del servidor. */

const QR_SECONDS = 600;

function gateway(path: string, init: RequestInit = {}, authenticated = true) {
  const { origin, key } = gatewayConfig();
  return request(`${origin}${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...(authenticated ? { Authorization: `Bearer ${key}` } : {}),
      ...init.headers,
    },
  });
}

/** Cada comprobación es una petición real hecha al cargar la página. */
export async function readReport(): Promise<Report> {
  const started = Date.now();
  await accessToken();
  const [shop, known, anonymous, unsigned, orders] = await Promise.all([
    readShop(),
    gateway("/charges/ch_comprobacion"),
    gateway("/charges/ch_comprobacion", {}, false),
    gateway("/webhooks/pey", { method: "POST", body: "{}" }, false),
    recentOrders(),
  ]);
  const needed = ["read_orders", "write_orders"];
  const granted = needed.every((s) => shop.scopes.includes(s));
  const checks = [
    { ok: granted, label: "La app está instalada en la tienda", detail: "con permiso para leer y escribir pedidos" },
    { ok: shop.currency === "MXN", label: "La tienda opera en pesos", detail: `moneda ${shop.currency}${shop.development ? ", tienda de desarrollo" : ""}` },
    { ok: known.status === 404, label: "El backend acepta la llave de este comercio", detail: "un cobro inexistente responde 404" },
    { ok: anonymous.status === 401, label: "El backend rechaza peticiones sin llave", detail: "responde 401" },
    { ok: unsigned.status === 401, label: "El aviso de pago sin firma se rechaza", detail: "el webhook responde 401" },
  ];
  return {
    checkedAt: Math.floor(Date.now() / 1000),
    latencyMs: Date.now() - started,
    ready: checks.every((c) => c.ok),
    checks,
    orders,
  };
}

function ticketFor(chargeId: string, orderId: string) {
  const mac = createHmac("sha256", ticketSecret()).update(`ticket:${chargeId}:${orderId}`).digest("base64url");
  return `${chargeId}.${orderId}.${mac}`;
}

export function fromTicket(ticket: unknown): { chargeId: string; orderId: string } | null {
  if (typeof ticket !== "string" || ticket.length > 120) return null;
  const match = /^(ch_[0-9a-f]{16})\.(\d{1,20})\.[A-Za-z0-9_-]{43}$/.exec(ticket);
  if (!match) return null;
  const expected = Buffer.from(ticketFor(match[1], match[2]));
  const given = Buffer.from(ticket);
  return expected.length === given.length && timingSafeEqual(expected, given)
    ? { chargeId: match[1], orderId: match[2] }
    : null;
}

/** El celular solo se reenvía al backend para pedir el push: no se guarda ni se registra. */
export async function createCharge(method: Method = "qr", phone = ""): Promise<NewCharge> {
  const order = await createPendingOrder();
  const response = await gateway("/charges", {
    method: "POST",
    headers: { "Idempotency-Key": `order:${order.id}` },
    body: JSON.stringify({
      amount: order.amount,
      orderId: order.id,
      shop: shopDomain(),
      concept: `Pedido Shopify ${order.name}`,
      ...(method === "push" ? { method, phoneNumber: phone } : {}),
    }),
  });
  if (!response.ok) throw new UpstreamError(502);
  const raw = await json(response);
  const chargeId = text(raw.chargeId, 40);
  const qr = method === "qr" ? text(raw.qrString, 2000) : "";
  if (!/^ch_[0-9a-f]{16}$/.test(chargeId) || (method === "qr" && !qr)) throw new UpstreamError(502);
  return {
    ticket: ticketFor(chargeId, order.id),
    order: order.name,
    amount: order.amount,
    expiresAt: Math.floor(Date.now() / 1000) + QR_SECONDS,
    method,
    qrImage: qr ? await QRCode.toDataURL(qr, { width: 640, margin: 2, errorCorrectionLevel: "M" }) : "",
  };
}

/** Consultar el cobro hace que el backend concilie con Pey y marque el pedido en Shopify. */
export async function readCharge(chargeId: string, orderId: string): Promise<ChargeState> {
  const response = await gateway(`/charges/${chargeId}`);
  if (!response.ok) throw new UpstreamError(502);
  const raw = await json(response);
  const received = raw.status === "paid";
  const orderStatus = await readOrderStatus(orderId);
  return {
    received,
    paid: received && orderStatus === "PAID",
    orderStatus,
    transactionId: received ? text(raw.transactionId, 40) : "",
  };
}
