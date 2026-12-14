"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";
import { mxn, statusOf } from "@/lib/format";
import type { ChargeState, Method, NewCharge } from "@/lib/types";
import { checkCharge, startCharge } from "./actions";

const POLL_MS = 5000;

export function ChargePanel({ enabled }: { enabled: boolean }) {
  const router = useRouter();
  const [charge, setCharge] = useState<NewCharge | null>(null);
  const [state, setState] = useState<ChargeState | null>(null);
  const [error, setError] = useState("");
  const [method, setMethod] = useState<Method>("qr");
  const [phone, setPhone] = useState("");
  const [left, setLeft] = useState(0);
  const [creating, startTransition] = useTransition();

  const paid = state?.paid === true;
  const received = state?.received === true;
  const expired = charge !== null && !received && left <= 0;

  useEffect(() => {
    if (!charge || paid) return;
    let alive = true;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      const result = await checkCharge(charge.ticket).catch(() => null);
      if (!alive) return;
      if (result?.ok) {
        setError("");
        setState(result.data);
        if (result.data.paid) return router.refresh();
      } else {
        setError(result?.message ?? "Sin conexión. Se reintenta solo.");
      }
      // Tras vencer el QR se sigue mirando dos minutos por si la confirmación llega tarde.
      if (Date.now() / 1000 < charge.expiresAt + 120) timer = setTimeout(poll, POLL_MS);
    };
    timer = setTimeout(poll, POLL_MS);
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [charge, paid, router]);

  useEffect(() => {
    if (!charge || paid) return;
    const tick = () => setLeft(Math.max(0, Math.round(charge.expiresAt - Date.now() / 1000)));
    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [charge, paid]);

  const create = () =>
    startTransition(async () => {
      setError("");
      const result = await startCharge(method, phone).catch(() => null);
      if (result?.ok) {
        setState(null);
        setLeft(Math.max(0, Math.round(result.data.expiresAt - Date.now() / 1000)));
        setCharge(result.data);
        router.refresh();
      } else {
        setError(result?.message ?? "Sin conexión. Inténtalo de nuevo.");
      }
    });

  return (
    <section className="till" aria-labelledby="till-title">
      <h2 id="till-title">{charge ? `Pedido ${charge.order}` : "Compra de prueba"}</h2>
      <p className="amount">{mxn(charge?.amount ?? 0.01)}</p>

      {charge && charge.method === "push" && !received && !expired && (
        <p className="clock">
          Te enviamos una solicitud de pago a tu app del banco. Ábrela y autorízala. Vence en{" "}
          <strong>
            {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}
          </strong>
        </p>
      )}

      {charge && charge.method === "qr" && !received && !expired && (
        <>
          {/* eslint-disable-next-line @next/next/no-img-element -- imagen generada en el servidor */}
          <img className="qr" src={charge.qrImage} alt={`Código QR CoDi del pedido ${charge.order}`} width={320} height={320} />
          <p className="clock">
            Escanéalo con tu banca. Vence en{" "}
            <strong>
              {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}
            </strong>
          </p>
        </>
      )}

      <div role="status" aria-live="polite">
        {charge && !paid && (
          <p className="line wait">
            {received
              ? "Pago recibido. Marcando el pedido en Shopify…"
              : expired
                ? "El QR venció. Si ya pagaste, la confirmación todavía puede llegar."
                : `Shopify: ${statusOf(state?.orderStatus || "PENDING")[1].toLowerCase()}`}
          </p>
        )}
        {paid && state && (
          <dl className="receipt">
            <div>
              <dt>Shopify marcó el pedido como</dt>
              <dd>{statusOf(state.orderStatus)[1]}</dd>
            </div>
            <div>
              <dt>Transacción de Pey</dt>
              <dd className="mono">{state.transactionId}</dd>
            </div>
          </dl>
        )}
      </div>

      {error && (
        <p className="line off" role="alert">
          {error}
        </p>
      )}

      {(!charge || paid || expired) && (
        <fieldset className="method">
          <legend>Forma de pago</legend>
          <label>
            <input type="radio" name="method" checked={method === "qr"} onChange={() => setMethod("qr")} /> Escanear QR
          </label>
          <label>
            <input type="radio" name="method" checked={method === "push"} onChange={() => setMethod("push")} /> Solicitud en mi app del banco
          </label>
          {method === "push" && (
            <label className="phone">
              Celular (10 dígitos)
              <input
                type="tel"
                inputMode="numeric"
                autoComplete="tel-national"
                maxLength={10}
                pattern="[0-9]{10}"
                value={phone}
                onChange={(e) => setPhone(e.target.value.replace(/\D/g, "").slice(0, 10))}
              />
            </label>
          )}
        </fieldset>
      )}

      {(!charge || paid || expired) && (
        <button type="button" className="action" onClick={create} disabled={!enabled || creating || (method === "push" && phone.length !== 10)}>
          {creating ? "Creando el pedido…" : charge ? "Hacer otra compra" : method === "push" ? "Pedir el cobro a mi app" : "Generar QR de cobro"}
        </button>
      )}

      <p className="fine">Es un cargo real de un centavo desde tu cuenta. Esta página no hace devoluciones.</p>
    </section>
  );
}
