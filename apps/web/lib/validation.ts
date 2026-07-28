export type ValidationErrors = Record<string, string>;

const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function validateLogin(values: { email: string; password: string }): ValidationErrors {
  const errors: ValidationErrors = {};
  if (!emailPattern.test(values.email)) errors.email = "Enter a valid email address.";
  if (!values.password) errors.password = "Password is required.";
  return errors;
}

export function validateRegistration(values: {
  organization_name: string;
  full_name: string;
  email: string;
  password: string;
}): ValidationErrors {
  const errors = validateLogin(values);
  if (values.organization_name.trim().length < 2) errors.organization_name = "Organization name is required.";
  if (values.full_name.trim().length < 2) errors.full_name = "Full name is required.";
  if (values.password.length < 10) errors.password = "Password must contain at least 10 characters.";
  return errors;
}

export function validateCustomer(values: {
  company_name: string;
  customer_code: string;
  email?: string;
}): ValidationErrors {
  const errors: ValidationErrors = {};
  if (!values.company_name.trim()) errors.company_name = "Company name is required.";
  if (!values.customer_code.trim()) errors.customer_code = "Customer code is required.";
  if (values.email && !emailPattern.test(values.email)) errors.email = "Enter a valid email address.";
  return errors;
}

export function validateProduct(values: {
  sku: string;
  name: string;
  unit: string;
}): ValidationErrors {
  const errors: ValidationErrors = {};
  if (!values.sku.trim()) errors.sku = "SKU is required.";
  if (!values.name.trim()) errors.name = "Product name is required.";
  if (!values.unit.trim()) errors.unit = "Unit is required.";
  return errors;
}

export function validatePrice(values: {
  currency: string;
  unit_price: string;
  minimum_quantity: number;
  effective_from: string;
  effective_until?: string;
}): ValidationErrors {
  const errors: ValidationErrors = {};
  if (!/^[A-Za-z]{3}$/.test(values.currency)) errors.currency = "Use a three-letter currency code.";
  if (values.unit_price === "" || Number(values.unit_price) < 0) errors.unit_price = "Unit price must be zero or greater.";
  if (values.minimum_quantity < 1) errors.minimum_quantity = "Minimum quantity must be at least one.";
  if (!values.effective_from) errors.effective_from = "Effective date is required.";
  if (values.effective_until && values.effective_until < values.effective_from) {
    errors.effective_until = "End date cannot be earlier than start date.";
  }
  return errors;
}

export function validateReply(values: {
  recipients: string[];
  subject: string;
  text_body: string;
}): ValidationErrors {
  const errors: ValidationErrors = {};
  if (!values.recipients.length || values.recipients.some((email) => !emailPattern.test(email))) {
    errors.recipients = "At least one valid recipient is required.";
  }
  if (!values.subject.trim()) errors.subject = "Subject is required.";
  if (!values.text_body.trim()) errors.text_body = "Reply body is required.";
  return errors;
}
