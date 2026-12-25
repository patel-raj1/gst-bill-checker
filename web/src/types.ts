/** Mirrors api/app/schemas.py. Amounts stay text, because JavaScript numbers can lose a paisa. */
export type BillLine = {
  description: string | null;
  hsn: string | null;
  quantity: string | null;
  rate: string | null;
  discount: string | null;
  taxable: string | null;
  tax_rate: string | null;
};

export type BillData = {
  supplier_name: string | null;
  supplier_gstin: string | null;
  buyer_gstin: string | null;
  place_of_supply: string | null;
  bill_number: string | null;
  bill_date: string | null;
  lines: BillLine[];
  taxable: string | null;
  cgst: string | null;
  sgst: string | null;
  igst: string | null;
  round_off: string | null;
  total: string | null;
};

export type Problem = { field: string; level: "error" | "warning"; message: string };
export type Status = "needs_review" | "approved" | "rejected" | "unreadable";

export type Bill = {
  id: number;
  version: string;
  status: Status;
  sample: string | null;
  image_type: string;
  approve_reason: string | null;
  data: BillData;
  problems: Problem[];
};

export type BillRow = {
  id: number;
  status: Status;
  sample: string | null;
  supplier_name: string | null;
  bill_number: string | null;
  bill_date: string | null;
  total: string | null;
  errors: number;
  warnings: number;
};

export type Limits = { left_for_you: number; left_today: number };
