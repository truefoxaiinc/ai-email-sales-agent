import { CustomerForm } from "@/components/customer-form";

export default function NewCustomerPage() {
  return <div className="mx-auto max-w-5xl"><div className="mb-6"><p className="muted text-sm">Customers <span className="px-2">›</span> New customer</p><h1 className="page-title mt-2">Add a new customer</h1><p className="muted mt-2 text-sm">Create a complete business profile for quotations and email workflows.</p></div><CustomerForm /></div>;
}
