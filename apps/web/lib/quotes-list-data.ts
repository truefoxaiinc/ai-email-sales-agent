export type QuoteListStatus = "Draft" | "Sent" | "Viewed" | "Accepted" | "Replied" | "Rejected" | "Expired";
export type QuoteSort = "Newest First" | "Oldest First" | "Amount High to Low" | "Amount Low to High" | "Expiring Soon" | "Customer A–Z";

export interface QuoteListRow {
  routeId?: string;
  quoteId: string;
  customer: string;
  description: string;
  amount: string;
  amountValue: number;
  currency: string;
  status: QuoteListStatus;
  validUntil: string;
  expiry: string;
  activityDate: string;
  activity: string;
  owner: string;
  ownerInitials: string;
  ownerTone: string;
  badgeTone: string;
}
