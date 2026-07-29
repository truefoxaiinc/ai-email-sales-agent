"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useMemo, useState } from "react";
import {
  Building2,
  Check,
  ChevronDown,
  CircleMinus,
  Eye,
  EyeOff,
  LockKeyhole,
  Mail,
  UserRound,
} from "lucide-react";

import { AuthMarketingPanel, ProductBrand } from "@/components/login-experience";
import { api, storeSession } from "@/services/api-client";
import type { AuthResponse } from "@/types/api";

type Values = {
  fullName: string;
  email: string;
  password: string;
  confirmPassword: string;
  companyName: string;
  phone: string;
  terms: boolean;
};

type FieldErrors = Partial<Record<keyof Values, string>>;

type TextFieldProps = {
  label: string;
  placeholder: string;
  type?: string;
  value: string;
  onChange: (value: string) => void;
  icon: typeof UserRound;
  error?: string;
  autoComplete: string;
};

function TextField({
  label,
  placeholder,
  type = "text",
  value,
  onChange,
  icon: Icon,
  error,
  autoComplete,
}: TextFieldProps) {
  const errorId = `${label.toLowerCase().replaceAll(" ", "-")}-error`;
  return (
    <label className="block">
      <span className="mb-2 block text-[14px] font-semibold text-[#10142f]">{label}</span>
      <span className="relative block">
        <Icon size={20} className="absolute left-4 top-[17px] text-[#687694]" />
        <input
          autoComplete={autoComplete}
          type={type}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          placeholder={placeholder}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? errorId : undefined}
          className="h-[54px] w-full rounded-lg border border-[#d6deeb] bg-white pl-14 pr-4 text-[14px] text-slate-900 outline-none transition placeholder:text-[#687694] focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10"
        />
      </span>
      {error && <span id={errorId} className="mt-1 block text-xs text-rose-600">{error}</span>}
    </label>
  );
}

function PasswordField({
  label,
  placeholder,
  value,
  onChange,
  error,
}: {
  label: string;
  placeholder: string;
  value: string;
  onChange: (value: string) => void;
  error?: string;
}) {
  const [visible, setVisible] = useState(false);
  const errorId = `${label.toLowerCase().replaceAll(" ", "-")}-error`;
  return (
    <label className="block">
      <span className="mb-2 block text-[14px] font-semibold text-[#10142f]">{label}</span>
      <span className="relative block">
        <LockKeyhole size={20} className="absolute left-4 top-[17px] text-[#687694]" />
        <input
          autoComplete="new-password"
          type={visible ? "text" : "password"}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          placeholder={placeholder}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? errorId : undefined}
          className="h-[54px] w-full rounded-lg border border-[#d6deeb] bg-white pl-14 pr-12 text-[14px] text-slate-900 outline-none transition placeholder:text-[#687694] focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10"
        />
        <button
          type="button"
          onClick={() => setVisible((current) => !current)}
          aria-label={visible ? "Hide password" : "Show password"}
          className="absolute right-3 top-[12px] rounded-lg p-2 text-[#687694] transition hover:bg-slate-50 hover:text-indigo-600 focus:outline-none focus:ring-2 focus:ring-indigo-500/30"
        >
          {visible ? <EyeOff size={19} /> : <Eye size={19} />}
        </button>
      </span>
      {error && <span id={errorId} className="mt-1 block text-xs text-rose-600">{error}</span>}
    </label>
  );
}

function PasswordRequirements({ password }: { password: string }) {
  const requirements = [
    ["At least 10 characters", password.length >= 10],
    ["One uppercase letter", /[A-Z]/.test(password)],
    ["One lowercase letter", /[a-z]/.test(password)],
    ["One number or special character", /[\d\W]/.test(password)],
  ] as const;

  return (
    <div id="password-requirements" className="rounded-lg border border-[#d6deeb] px-5 py-4">
      <h3 className="text-[13px] font-bold text-[#10142f]">Password must contain</h3>
      <ul className="mt-2 grid gap-x-10 gap-y-2 sm:grid-cols-2">
        {requirements.map(([label, done]) => (
          <li key={label} className={`flex items-center gap-2 text-[12px] ${done ? "font-medium text-emerald-600" : "text-[#65718e]"}`}>
            {done ? <Check size={15} className="rounded-full bg-emerald-100 p-0.5" /> : <CircleMinus size={15} />}
            <span>{label}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function GoogleMark() {
  return <span className="text-[21px] font-extrabold leading-none text-blue-600">G</span>;
}

function MicrosoftMark() {
  return (
    <span className="grid h-5 w-5 grid-cols-2 gap-[2px]" aria-hidden="true">
      <i className="bg-[#f35325]" /><i className="bg-[#81bc06]" />
      <i className="bg-[#05a6f0]" /><i className="bg-[#ffba08]" />
    </span>
  );
}

function SocialButton({ provider, onClick }: { provider: "Google" | "Microsoft"; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex h-[48px] items-center justify-center gap-3 rounded-lg border border-[#d7deeb] bg-white text-[14px] font-semibold text-[#10142f] transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-md focus:outline-none focus:ring-4 focus:ring-indigo-500/10"
    >
      {provider === "Google" ? <GoogleMark /> : <MicrosoftMark />}
      {provider}
    </button>
  );
}

function RegisterCard() {
  const router = useRouter();
  const [values, setValues] = useState<Values>({
    fullName: "",
    email: "",
    password: "",
    confirmPassword: "",
    companyName: "",
    phone: "",
    terms: false,
  });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const validPassword = useMemo(
    () => values.password.length >= 10 && /[A-Z]/.test(values.password) && /[a-z]/.test(values.password) && /[\d\W]/.test(values.password),
    [values.password],
  );

  function update<K extends keyof Values>(field: K, value: Values[K]) {
    setValues((current) => ({ ...current, [field]: value }));
    if (errors[field]) {
      setErrors((current) => {
        const next = { ...current };
        delete next[field];
        return next;
      });
    }
  }

  function validate() {
    const next: FieldErrors = {};
    if (values.fullName.trim().length < 2) next.fullName = "Enter your full name.";
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(values.email)) next.email = "Enter a valid work email.";
    if (!validPassword) next.password = "Password does not meet all requirements.";
    if (!values.confirmPassword) next.confirmPassword = "Confirm your password.";
    else if (values.confirmPassword !== values.password) next.confirmPassword = "Passwords do not match.";
    if (values.companyName.length > 200) next.companyName = "Company name must not exceed 200 characters.";
    if (values.phone && !/^[0-9\s()+-]{7,20}$/.test(values.phone)) next.phone = "Enter a valid phone number.";
    if (!values.terms) next.terms = "Accept the Terms of Service and Privacy Policy.";
    setErrors(next);
    return Object.keys(next).length === 0;
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!validate() || submitting) return;
    setSubmitting(true);
    setError("");
    setMessage("");
    try {
      const organizationName = values.companyName.trim() || `${values.fullName.trim()}'s Organization`;
      const session = await api<AuthResponse>("/auth/register", {
        method: "POST",
        body: JSON.stringify({
          organization_name: organizationName,
          full_name: values.fullName.trim(),
          email: values.email.trim(),
          password: values.password,
        }),
      });
      storeSession(session);
      setMessage("Account created successfully. Opening your dashboard…");
      router.replace("/dashboard");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to create account.");
    } finally {
      setSubmitting(false);
    }
  }

  const social = (provider: string) => setError(`${provider} signup is not configured. Create your account using the form.`);

  return (
    <section className="flex w-full max-w-[748px] flex-col justify-start rounded-[18px] border border-[#d8dfeb] bg-white px-10 py-10 shadow-[0_18px_55px_rgba(70,93,150,.08)] lg:min-h-[calc(100dvh-62px)] max-[1180px]:px-7 max-[1180px]:py-6">
      <h1 className="text-[32px] font-extrabold leading-tight tracking-[-0.025em] text-[#10142f]">Create your account</h1>
      <p className="mt-2 text-[17px] text-[#58678c]">Get started with AI Sales Agent</p>

      <form onSubmit={submit} className="mt-6 space-y-5" noValidate>
        <div className="grid gap-x-6 gap-y-5 md:grid-cols-2">
          <TextField label="Full name" placeholder="Enter your full name" value={values.fullName} onChange={(value) => update("fullName", value)} icon={UserRound} error={errors.fullName} autoComplete="name" />
          <TextField label="Work email" placeholder="Enter your work email" type="email" value={values.email} onChange={(value) => update("email", value)} icon={Mail} error={errors.email} autoComplete="email" />
          <PasswordField label="Password" placeholder="Create a password" value={values.password} onChange={(value) => update("password", value)} error={errors.password} />
          <PasswordField label="Confirm password" placeholder="Confirm your password" value={values.confirmPassword} onChange={(value) => update("confirmPassword", value)} error={errors.confirmPassword} />
        </div>

        <TextField label="Company name (Optional)" placeholder="Enter your company name" value={values.companyName} onChange={(value) => update("companyName", value)} icon={Building2} error={errors.companyName} autoComplete="organization" />

        <label className="block">
          <span className="mb-2 block text-[14px] font-semibold text-[#10142f]">Phone number <span className="font-normal text-[#65718e]">(Optional)</span></span>
          <span className="flex h-[54px] overflow-hidden rounded-lg border border-[#d6deeb] bg-white focus-within:border-indigo-500 focus-within:ring-4 focus-within:ring-indigo-500/10">
            <button type="button" aria-label="Country: India" className="flex items-center gap-3 border-r border-[#e1e6ef] px-4 text-sm">
              <span
                aria-hidden="true"
                className="relative h-[16px] w-[24px] overflow-hidden rounded-[2px] border border-slate-200 bg-[linear-gradient(to_bottom,#ff9933_0_33%,#fff_33%_66%,#138808_66%)]"
              >
                <i className="absolute left-1/2 top-1/2 h-[4px] w-[4px] -translate-x-1/2 -translate-y-1/2 rounded-full border border-blue-700" />
              </span>
              <ChevronDown size={15} />
            </button>
            <span className="grid w-20 place-items-center border-r border-[#e1e6ef] text-sm font-medium text-[#10142f]">+91</span>
            <input
              autoComplete="tel"
              value={values.phone}
              onChange={(event) => update("phone", event.target.value)}
              placeholder="Enter your phone number"
              aria-invalid={Boolean(errors.phone)}
              className="min-w-0 flex-1 px-5 text-[14px] text-slate-900 outline-none placeholder:text-[#687694]"
            />
          </span>
          {errors.phone && <span className="mt-1 block text-xs text-rose-600">{errors.phone}</span>}
        </label>

        <PasswordRequirements password={values.password} />

        <label className="flex items-start gap-3 text-[13px] text-[#283451]">
          <input
            type="checkbox"
            checked={values.terms}
            onChange={(event) => update("terms", event.target.checked)}
            className="mt-0.5 h-5 w-5 rounded border-[#cbd5e1] accent-indigo-600"
          />
          <span>
            I agree to the <a href="#terms" className="font-medium text-blue-600 hover:underline">Terms of Service</a> and{" "}
            <a href="#privacy" className="font-medium text-blue-600 hover:underline">Privacy Policy</a>
            {errors.terms && <span className="mt-1 block text-rose-600">{errors.terms}</span>}
          </span>
        </label>

        {error && <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-2.5 text-xs text-rose-700">{error}</p>}
        {message && <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-xs text-emerald-700">{message}</p>}

        <button
          disabled={!values.terms || submitting}
          className="flex h-[55px] w-full items-center justify-center rounded-lg bg-gradient-to-r from-[#1465f3] via-[#3047ed] to-[#7428e9] text-[16px] font-semibold text-white shadow-lg shadow-indigo-500/20 transition hover:brightness-105 focus:outline-none focus:ring-4 focus:ring-indigo-500/20 disabled:cursor-not-allowed disabled:opacity-75"
        >
          {submitting ? (
            <>
              <i className="mr-3 h-5 w-5 animate-spin rounded-full border-2 border-white/40 border-t-white" />
              Creating account…
            </>
          ) : "Create account"}
        </button>
      </form>

      <div className="my-5 flex items-center gap-5 text-[13px] text-[#667392]">
        <i className="h-px flex-1 bg-[#d9e0ec]" />
        <span>or sign up with</span>
        <i className="h-px flex-1 bg-[#d9e0ec]" />
      </div>

      <div className="grid gap-5 sm:grid-cols-2">
        <SocialButton provider="Google" onClick={() => social("Google")} />
        <SocialButton provider="Microsoft" onClick={() => social("Microsoft")} />
      </div>

      <p className="mt-5 text-center text-[14px] text-[#526181]">
        Already have an account?
        <Link href="/login" className="ml-2 font-semibold text-blue-600 transition hover:text-blue-800 focus:outline-none focus:underline">Login</Link>
      </p>
    </section>
  );
}

export function RegistrationExperience() {
  return (
    <main className="relative min-h-screen w-full overflow-x-hidden bg-[#f4f8ff] lg:h-[100dvh] lg:overflow-hidden">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_14%_54%,rgba(203,220,255,.68),transparent_38%),radial-gradient(circle_at_78%_32%,rgba(218,228,255,.72),transparent_44%),linear-gradient(135deg,#f7faff_0%,#eef5ff_50%,#f7f9ff_100%)]" />
      <div className="pointer-events-none absolute bottom-0 left-0 h-[34%] w-[48%] opacity-25 [background-image:radial-gradient(#9db5ec_1px,transparent_1px)] [background-size:17px_17px]" />
      <div className="relative grid min-h-screen w-full lg:h-[100dvh] lg:min-h-0 lg:grid-cols-[46.75%_53.25%]">
        <AuthMarketingPanel />
        <section className="flex min-h-screen flex-col items-center justify-center px-5 py-8 sm:px-8 lg:min-h-0 lg:px-[35px] lg:py-[31px]">
          <div className="mb-7 w-full max-w-[748px] lg:hidden">
            <ProductBrand compact />
          </div>
          <RegisterCard />
        </section>
      </div>
    </main>
  );
}
