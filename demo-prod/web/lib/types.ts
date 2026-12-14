export type Order = { name: string; amount: number; status: string; transactionId: string; createdAt: number };

export type Report = {
  checkedAt: number;
  latencyMs: number;
  ready: boolean;
  checks: { ok: boolean; label: string; detail: string }[];
  orders: Order[];
};

export type NewCharge = { ticket: string; order: string; amount: number; expiresAt: number; qrImage: string };

export type ChargeState = { received: boolean; paid: boolean; orderStatus: string; transactionId: string };

export type Result<T> = { ok: true; data: T } | { ok: false; message: string };
