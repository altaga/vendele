import "server-only";
import { json, list, obj, request, shopConfig, text, UpstreamError } from "./config";
import type { Order } from "./types";

/** Admin API de la tienda de desarrollo: crear el pedido de prueba y leer su estado. */

const API = "2026-10";
const TAG = "codi-demo";
export const AMOUNT = "0.01";
const PER_TEN_MINUTES = 5;
const PER_DAY = 40;

let cached: { value: string; until: number } | null = null;

export async function accessToken() {
  if (cached && cached.until > Date.now()) return cached;
  const { shop, clientId, clientSecret } = shopConfig();
  const response = await request(`https://${shop}/admin/oauth/access_token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded", Accept: "application/json" },
    body: new URLSearchParams({ grant_type: "client_credentials", client_id: clientId, client_secret: clientSecret }),
  });
  if (!response.ok) throw new UpstreamError(502);
  const raw = await json(response);
  const value = text(raw.access_token, 200);
  if (!value) throw new UpstreamError(502);
  const seconds = typeof raw.expires_in === "number" ? raw.expires_in : 0;
  cached = { value, until: Date.now() + Math.max(0, seconds - 300) * 1000 };
  return cached;
}

async function graphql(query: string, variables: Record<string, unknown> = {}) {
  const { shop } = shopConfig();
  const token = await accessToken();
  const response = await request(`https://${shop}/admin/api/${API}/graphql.json`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Shopify-Access-Token": token.value },
    body: JSON.stringify({ query, variables }),
  });
  if (!response.ok) throw new UpstreamError(response.status === 429 ? 429 : 502);
  const raw = await json(response);
  if (raw.errors) throw new UpstreamError(502);
  return obj(raw.data);
}

const money = (set: unknown) => Number(text(obj(obj(set).shopMoney).amount, 20)) || 0;
const epoch = (iso: unknown) => Math.floor(Date.parse(text(iso, 30)) / 1000) || 0;
const transactionIn = (note: unknown) => /Transacci[oó]n de Pey: ([0-9A-Z]{10,40})/.exec(text(note, 1000))?.[1] ?? "";

export async function readShop() {
  const data = await graphql(
    "{ shop { currencyCode plan { partnerDevelopment } } currentAppInstallation { accessScopes { handle } } }",
  );
  const shop = obj(data.shop);
  return {
    currency: text(shop.currencyCode, 3),
    development: obj(shop.plan).partnerDevelopment === true,
    scopes: list(obj(data.currentAppInstallation).accessScopes).map((s) => text(s.handle, 40)),
  };
}

export async function recentOrders(): Promise<Order[]> {
  const data = await graphql(
    `query($q: String!) { orders(first: 8, reverse: true, sortKey: CREATED_AT, query: $q) {
      nodes { name createdAt displayFinancialStatus note totalPriceSet { shopMoney { amount } } } } }`,
    { q: `tag:${TAG}` },
  );
  return list(obj(data.orders).nodes).map((o) => ({
    name: text(o.name, 20),
    amount: money(o.totalPriceSet),
    status: text(o.displayFinancialStatus, 20),
    transactionId: transactionIn(o.note),
    createdAt: epoch(o.createdAt),
  }));
}

/** El límite se apoya en los pedidos que Shopify ya tiene: no depende de memoria local. */
async function enforceLimit() {
  const since = (seconds: number) => new Date(Date.now() - seconds * 1000).toISOString();
  const data = await graphql(
    `query($recent: String!, $day: String!) {
      recent: orders(first: ${PER_TEN_MINUTES}, query: $recent) { nodes { id } }
      day: orders(first: ${PER_DAY}, query: $day) { nodes { id } } }`,
    { recent: `tag:${TAG} created_at:>'${since(600)}'`, day: `tag:${TAG} created_at:>'${since(86_400)}'` },
  );
  if (list(obj(data.recent).nodes).length >= PER_TEN_MINUTES || list(obj(data.day).nodes).length >= PER_DAY) {
    throw new UpstreamError(429);
  }
}

export async function createPendingOrder() {
  await enforceLimit();
  const data = await graphql(
    `mutation($order: OrderCreateOrderInput!) { orderCreate(order: $order) {
      order { legacyResourceId name totalOutstandingSet { shopMoney { amount currencyCode } } }
      userErrors { message } } }`,
    {
      order: {
        currency: "MXN",
        financialStatus: "PENDING",
        tags: [TAG],
        lineItems: [
          {
            title: "Compra de prueba CoDi",
            quantity: 1,
            requiresShipping: false,
            priceSet: { shopMoney: { amount: AMOUNT, currencyCode: "MXN" } },
          },
        ],
      },
    },
  );
  const result = obj(data.orderCreate);
  const order = obj(result.order);
  const id = text(order.legacyResourceId, 20);
  const due = obj(obj(order.totalOutstandingSet).shopMoney);
  // El importe que se cobra es el que Shopify dice que se debe, nunca uno del navegador.
  if (list(result.userErrors).length || !/^\d{1,20}$/.test(id) || due.currencyCode !== "MXN") {
    throw new UpstreamError(502);
  }
  return { id, name: text(order.name, 20), amount: money(order.totalOutstandingSet) };
}

export async function readOrderStatus(id: string) {
  const data = await graphql("query($id: ID!) { order(id: $id) { displayFinancialStatus } }", {
    id: `gid://shopify/Order/${id}`,
  });
  return text(obj(data.order).displayFinancialStatus, 20);
}

export const shopDomain = () => shopConfig().shop;
