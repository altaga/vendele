"use server";

import { createCharge, fromTicket, readCharge } from "@/lib/charges";
import { UpstreamError } from "@/lib/config";
import type { ChargeState, NewCharge, Result } from "@/lib/types";

/**
 * Cada Server Action es un POST público. Next rechaza orígenes cruzados; el límite de
 * pedidos nuevos se calcula con los pedidos que Shopify ya tiene. Los errores internos
 * nunca llegan al navegador.
 */

export async function startCharge(): Promise<Result<NewCharge>> {
  try {
    return { ok: true, data: await createCharge() };
  } catch (error) {
    const status = error instanceof UpstreamError ? error.status : 500;
    console.error("startCharge", status);
    return {
      ok: false,
      message:
        status === 429
          ? "Se generaron demasiados cobros en poco tiempo. Espera unos minutos."
          : "No se pudo crear el pedido y su cobro. Inténtalo de nuevo.",
    };
  }
}

export async function checkCharge(ticket: string): Promise<Result<ChargeState>> {
  try {
    const ids = fromTicket(ticket);
    if (!ids) return { ok: false, message: "Este cobro ya no es válido. Genera uno nuevo." };
    return { ok: true, data: await readCharge(ids.chargeId, ids.orderId) };
  } catch (error) {
    console.error("checkCharge", error instanceof UpstreamError ? error.status : 500);
    return { ok: false, message: "No se pudo consultar el cobro. Se reintenta solo." };
  }
}
