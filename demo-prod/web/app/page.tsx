import { connection } from "next/server";
import { readReport } from "@/lib/charges";
import { UpstreamError } from "@/lib/config";
import { mxn, statusOf, when } from "@/lib/format";
import { readPackage, ZIP_NAME } from "@/lib/module";
import type { Report } from "@/lib/types";
import { Hero } from "./brand";
import { ChargePanel } from "./charge-panel";

export const maxDuration = 60;

export default async function Page() {
  await connection();
  let report: Report | null = null;
  try {
    report = await readReport();
  } catch (error) {
    console.error("readReport", error instanceof UpstreamError ? error.status : 500);
  }
  const pack = await readPackage();

  return (
    <>
    <Hero title="Un pedido de Shopify que se paga con CoDi" />
    <main className="sheet">
    <div className="wrap">

      <div className="split">
        <div className="story">
          <p className="lede">
            El botón crea un pedido real en una tienda de desarrollo de Shopify y pide su cobro al backend en AWS. Pey
            emite el QR CoDi y, cuando pagas, el backend marca el pedido como pagado en Shopify.
          </p>

          {report ? (
            <p className={`pulse ${report.ready ? "ok" : "off"}`}>
              {report.ready
                ? `Tienda y backend de producción respondieron hace un momento: ${when(report.checkedAt)}, ${report.latencyMs} ms.`
                : "Una de las comprobaciones falló. Las compras están pausadas."}
            </p>
          ) : (
            <p className="pulse off" role="alert">
              La tienda no está disponible en este momento. Vuelve a cargar la página en unos minutos.
            </p>
          )}

          <p className="quiet scope">
            Alcance: no es un método de pago dentro del checkout nativo de Shopify, que requiere aprobación como
            Payments Partner. El pedido se crea con la Admin API y queda pendiente hasta que se confirma el cobro.
          </p>
        </div>

        <ChargePanel enabled={report?.ready === true} />
      </div>

      {report && (
        <>
          <section className="ledger" aria-labelledby="orders-title">
            <h2 id="orders-title">Pedidos en la tienda de Shopify</h2>
            {report.orders.length === 0 ? (
              <p className="quiet">Todavía no hay pedidos de esta página. El tuyo aparecerá aquí.</p>
            ) : (
              <div className="scroll" tabIndex={0} role="region" aria-labelledby="orders-title">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Pedido</th>
                      <th scope="col">Monto</th>
                      <th scope="col">Estado en Shopify</th>
                      <th scope="col">Transacción de Pey</th>
                      <th scope="col">Creado</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.orders.map((o) => {
                      const [tone, label] = statusOf(o.status);
                      return (
                        <tr key={o.name}>
                          <td>{o.name}</td>
                          <td>{mxn(o.amount)}</td>
                          <td>
                            <span className={`mark ${tone}`}>{label}</span>
                          </td>
                          <td className="mono">{o.transactionId || "—"}</td>
                          <td>{when(o.createdAt)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="ledger" aria-labelledby="checks-title">
            <h2 id="checks-title">Lo que la tienda y el backend responden ahora mismo</h2>
            <ul className="checks">
              {report.checks.map((c) => (
                <li key={c.label}>
                  <span className={`mark ${c.ok ? "ok" : "off"}`}>{c.ok ? "Sí" : "No"}</span>
                  <div>
                    <p>{c.label}</p>
                    <p className="quiet">{c.detail}</p>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        </>
      )}

      <section className="ledger" aria-labelledby="package-title">
        <h2 id="package-title">El entregable</h2>
        <div className="package">
          <div>
            <a className="download" href={`/${ZIP_NAME}`} download>
              Descargar el código
            </a>
            <p className="quiet">
              {ZIP_NAME}, {pack.kilobytes} KB: app, backend en AWS CDK, funciones en Python, pruebas y documentación.
            </p>
            <p className="mono">SHA-256 {pack.sha256}</p>
          </div>
          <div>
            <p className="quiet">Contenido del zip</p>
            <ul className="files" tabIndex={0} aria-label="Archivos del zip">
              {pack.files.map((f) => (
                <li key={f.name}>
                  <span className="mono">{f.name.replace("codi-gateway-shopify/", "")}</span>
                  <span>{(f.bytes / 1024).toFixed(1)} KB</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      <section className="ledger" aria-labelledby="install-title">
        <h2 id="install-title">Para usarlo en tu tienda</h2>
        <ol className="steps">
          <li>Despliega el backend con AWS CDK en tu cuenta y carga tu llave de Pey y el secreto del webhook.</li>
          <li>Crea una app en el Dev Dashboard con permisos de pedidos, instálala y guarda sus credenciales en AWS.</li>
          <li>Emite tu llave de comercio y envía el número y el dominio de cada pedido al crear su cobro.</li>
        </ol>
      </section>

      <footer>
        Para verificarlo por fuera: tu banco muestra el cargo y el pedido guarda en su nota la transacción de Pey.
      </footer>
    </div>
    </main>
    </>
  );
}
