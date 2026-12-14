export type Order = { name: string; amount: number; status: string; transactionId: string; createdAt: number };

export type Report = {
  checkedAt: number;
  latencyMs: number;
  ready: boolean;
  checks: { ok: boolean; label: string; detail: string }[];
  orders: Order[];
};

export type Method = "qr" | "push";

export type NewCharge = {
  ticket: string;
  order: string;
  amount: number;
  expiresAt: number;
  method: Method;
  /** Solo en cobros por QR; vacío en los de push. */
  qrImage: string;
};

export type ChargeState = { received: boolean; paid: boolean; orderStatus: string; transactionId: string };

export type Result<T> = { ok: true; data: T } | { ok: false; message: string };
