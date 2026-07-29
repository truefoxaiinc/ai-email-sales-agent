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

export const referenceQuotes: QuoteListRow[] = [
  {quoteId:"QT-1026",customer:"Acme Corporation",description:"AI Email Automation + CRM Integration",amount:"$12,450.00",amountValue:12450,currency:"USD",status:"Accepted",validUntil:"May 31, 2025",expiry:"13 days left",activityDate:"May 20, 2025",activity:"Accepted",owner:"Rahul Sharma",ownerInitials:"RS",ownerTone:"bg-slate-700",badgeTone:"from-violet-600 to-purple-600"},
  {quoteId:"QT-1025",customer:"TechCorp Solutions",description:"Quote Generation + Analytics",amount:"$8,950.00",amountValue:8950,currency:"USD",status:"Viewed",validUntil:"May 29, 2025",expiry:"11 days left",activityDate:"May 19, 2025",activity:"Viewed",owner:"Priya Mehta",ownerInitials:"PM",ownerTone:"bg-amber-700",badgeTone:"from-violet-600 to-purple-700"},
  {quoteId:"QT-1024",customer:"BrightWave Industries",description:"All-in-One Growth Suite",amount:"$15,200.00",amountValue:15200,currency:"USD",status:"Sent",validUntil:"May 28, 2025",expiry:"10 days left",activityDate:"May 18, 2025",activity:"Sent",owner:"Rahul Sharma",ownerInitials:"RS",ownerTone:"bg-slate-700",badgeTone:"from-amber-400 to-orange-500"},
  {quoteId:"QT-1023",customer:"NextGen Ventures",description:"AI Email Automation",amount:"$6,750.00",amountValue:6750,currency:"USD",status:"Draft",validUntil:"May 27, 2025",expiry:"9 days left",activityDate:"May 17, 2025",activity:"Updated",owner:"Priya Mehta",ownerInitials:"PM",ownerTone:"bg-amber-700",badgeTone:"from-emerald-400 to-teal-500"},
  {quoteId:"QT-1022",customer:"Global Retail Ltd.",description:"Advanced Analytics + Support",amount:"$22,300.00",amountValue:22300,currency:"USD",status:"Sent",validUntil:"May 26, 2025",expiry:"8 days left",activityDate:"May 16, 2025",activity:"Sent",owner:"Rahul Sharma",ownerInitials:"RS",ownerTone:"bg-blue-700",badgeTone:"from-pink-500 to-rose-500"},
  {quoteId:"QT-1021",customer:"InnovateX",description:"CRM Integration + Training",amount:"$9,600.00",amountValue:9600,currency:"USD",status:"Expired",validUntil:"May 15, 2025",expiry:"Expired",activityDate:"May 15, 2025",activity:"Expired",owner:"Priya Mehta",ownerInitials:"PM",ownerTone:"bg-amber-700",badgeTone:"from-blue-500 to-blue-700"},
  {quoteId:"QT-1020",customer:"DataPulse Systems",description:"Quote Generation",amount:"$4,250.00",amountValue:4250,currency:"USD",status:"Accepted",validUntil:"May 24, 2025",expiry:"6 days left",activityDate:"May 14, 2025",activity:"Accepted",owner:"Rahul Sharma",ownerInitials:"RS",ownerTone:"bg-slate-700",badgeTone:"from-teal-400 to-teal-600"},
];

export const statusCounts = [["All Quotes",36],["Draft",8],["Sent",16],["Viewed",7],["Accepted",5],["Replied",3]] as const;
