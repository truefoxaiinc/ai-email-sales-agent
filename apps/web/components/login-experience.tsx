"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import {
  BarChart3,
  Bot,
  Check,
  Eye,
  EyeOff,
  FileText,
  LockKeyhole,
  Mail,
  Send,
  UsersRound,
  Zap,
} from "lucide-react";

import { validateLogin, type ValidationErrors } from "@/lib/validation";
import { api, storeSession } from "@/services/api-client";
import type { AuthResponse } from "@/types/api";

export function ProductBrand({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-start gap-4">
      <span
        className={`grid shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-blue-50 to-indigo-100 text-blue-700 shadow-sm ${
          compact ? "h-14 w-14" : "h-[90px] w-[82px]"
        }`}
      >
        <Bot size={compact ? 34 : 54} strokeWidth={2.1} />
      </span>
      <div className={compact ? "pt-0.5" : "pt-1"}>
        <strong className={`block font-extrabold tracking-tight text-[#101939] ${compact ? "text-xl" : "text-[31px]"}`}>
          AI Sales Agent
        </strong>
        <span className={`mt-1 block font-medium leading-relaxed text-[#31406c] ${compact ? "text-xs" : "text-[19px]"}`}>
          Email Automation &amp;
          <br />
          Quote Generation
        </span>
      </div>
    </div>
  );
}

function AutomationIllustration() {
  return (
    <div className="relative h-[410px] w-[430px] max-w-full" aria-hidden="true">
      <div className="absolute left-1/2 top-1/2 h-[340px] w-[340px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-blue-200/25 blur-xl" />
      <svg className="absolute inset-0 h-full w-full text-indigo-300/65" viewBox="0 0 430 410" fill="none">
        <path d="M38 206h64v-80h76M302 89h70v115h-45M66 311h58v-63M283 247h84v89" stroke="currentColor" strokeWidth="2" strokeDasharray="7 7" />
        <circle cx="38" cy="206" r="7" fill="#7DA7F8" />
        <circle cx="372" cy="204" r="7" fill="#7DA7F8" />
        <circle cx="367" cy="336" r="7" fill="#7DA7F8" />
      </svg>

      <span className="absolute left-10 top-5 grid h-[68px] w-[68px] place-items-center rounded-xl border border-blue-100 bg-white text-blue-600 shadow-[0_12px_30px_rgba(37,99,235,.15)]">
        <Mail size={33} strokeWidth={2} />
      </span>
      <span className="absolute right-2 top-12 grid h-[72px] w-[72px] place-items-center rounded-xl bg-gradient-to-br from-blue-500 to-violet-600 text-white shadow-[0_14px_30px_rgba(79,70,229,.3)]">
        <Send size={34} fill="white" strokeWidth={1.6} />
      </span>
      <span className="absolute bottom-11 left-0 grid h-[66px] w-[66px] place-items-center rounded-xl border border-violet-100 bg-white text-violet-600 shadow-[0_12px_30px_rgba(79,70,229,.12)]">
        <UsersRound size={34} />
      </span>
      <span className="absolute bottom-3 right-4 grid h-[88px] w-[88px] place-items-center rounded-2xl border border-emerald-100 bg-white text-emerald-500 shadow-[0_12px_30px_rgba(16,185,129,.14)]">
        <BarChart3 size={51} strokeWidth={2.6} />
      </span>

      <div className="absolute left-1/2 top-[105px] h-[238px] w-[242px] -translate-x-1/2">
        <div className="absolute left-[25px] top-0 h-[136px] w-[192px] rounded-[18px] bg-white shadow-[0_16px_36px_rgba(56,79,140,.14)]">
          <i className="absolute left-7 top-8 h-3 w-24 rounded-full bg-blue-100" />
          <i className="absolute left-7 top-[62px] h-3 w-[132px] rounded-full bg-indigo-100" />
          <i className="absolute left-7 top-[92px] h-3 w-20 rounded-full bg-blue-100" />
        </div>
        <div className="absolute inset-x-0 bottom-0 h-[153px] overflow-hidden rounded-[18px] bg-gradient-to-br from-blue-500 via-blue-600 to-indigo-700 shadow-[0_24px_45px_rgba(37,99,235,.25)]">
          <div className="absolute inset-0 bg-[linear-gradient(32deg,transparent_49%,rgba(255,255,255,.13)_50%,transparent_51%)]" />
          <div className="absolute -left-6 top-[-45px] h-[190px] w-[150px] rotate-[-38deg] rounded-2xl bg-blue-400/25" />
          <div className="absolute -right-6 top-[-45px] h-[190px] w-[150px] rotate-[38deg] rounded-2xl bg-indigo-800/20" />
        </div>
        <div className="absolute left-[25px] top-[43px] h-[125px] w-[192px] bg-white [clip-path:polygon(0_0,100%_0,50%_100%)]">
          <i className="absolute left-7 top-0 h-3 w-24 rounded-full bg-blue-100" />
          <i className="absolute left-7 top-8 h-3 w-[132px] rounded-full bg-indigo-100" />
          <i className="absolute left-7 top-16 h-3 w-20 rounded-full bg-blue-100" />
        </div>
      </div>

      <span className="absolute right-[76px] top-[188px] grid h-[56px] w-[56px] place-items-center rounded-full bg-emerald-500 text-white shadow-lg shadow-emerald-500/25">
        <Check size={31} strokeWidth={2.4} />
      </span>
      <i className="absolute left-[133px] top-[31px] h-4 w-4 rotate-45 bg-blue-200" />
      <i className="absolute right-[157px] top-[48px] h-4 w-4 rotate-45 bg-blue-400" />
      <i className="absolute right-[57px] top-[153px] h-3 w-3 rounded-full bg-indigo-300" />
    </div>
  );
}

function MarketingFeature({
  icon: Icon,
  title,
  description,
  tone,
}: {
  icon: typeof Zap;
  title: string;
  description: string;
  tone: string;
}) {
  return (
    <div className="flex items-center gap-5">
      <span className={`grid h-[62px] w-[62px] shrink-0 place-items-center rounded-xl ${tone}`}>
        <Icon size={30} strokeWidth={2.1} />
      </span>
      <div>
        <h3 className="text-[15px] font-bold text-[#101939]">{title}</h3>
        <p className="mt-1 text-[14px] leading-5 text-[#44547d]">{description}</p>
      </div>
    </div>
  );
}

function LoginMarketingPanel() {
  return (
    <aside className="relative hidden min-h-0 overflow-hidden px-12 py-12 lg:block">
      <div className="absolute -left-32 top-[51%] h-[470px] w-[650px] rounded-[50%] bg-blue-100/45 blur-3xl" />
      <div className="absolute left-[44%] top-[20%] h-[410px] w-[410px] rounded-full bg-indigo-100/50 blur-3xl" />
      <div className="relative z-10 flex h-full flex-col">
        <ProductBrand />

        <div className="absolute inset-x-0 top-[17%] h-[410px]">
          <div className="absolute left-0 top-[60px] z-10">
            <h2 className="text-[clamp(29px,2.15vw,38px)] font-extrabold leading-[1.22] tracking-[-0.025em] text-[#101939]">
              Automate emails.
              <br />
              Generate quotes.
              <br />
              <span className="bg-gradient-to-r from-blue-600 to-violet-600 bg-clip-text text-transparent">Close more deals.</span>
            </h2>
            <p className="mt-4 max-w-[330px] text-[17px] font-medium leading-[1.7] text-[#40517e]">
              AI-powered email automation and smart quote generation for modern sales teams.
            </p>
          </div>
          <div className="absolute right-[-10px] top-0 scale-[0.92] xl:right-[-50px] xl:scale-100">
            <AutomationIllustration />
          </div>
        </div>

        <div className="absolute bottom-[72px] left-6 space-y-[22px]">
          <MarketingFeature icon={Zap} title="Smart Automations" description="Save time with AI-powered email workflows." tone="bg-blue-100/80 text-blue-600" />
          <MarketingFeature icon={FileText} title="Quote Generation" description="Create accurate quotes in seconds." tone="bg-emerald-100/70 text-emerald-600" />
          <MarketingFeature icon={UsersRound} title="Team Collaboration" description="Work together and close more deals." tone="bg-violet-100/80 text-violet-600" />
        </div>

        <p className="absolute bottom-0 left-6 text-[14px] text-[#506087]">© 2026 AI Sales Agent. All rights reserved.</p>
      </div>
    </aside>
  );
}

// Shared by the registration experience to keep both authentication pages consistent.
export const AuthMarketingPanel = LoginMarketingPanel;

function GoogleMark() {
  return <span className="text-[24px] font-extrabold leading-none text-blue-600">G</span>;
}

function MicrosoftMark() {
  return (
    <span className="grid h-6 w-6 grid-cols-2 gap-[2px]" aria-hidden="true">
      <i className="bg-[#f35325]" /><i className="bg-[#81bc06]" />
      <i className="bg-[#05a6f0]" /><i className="bg-[#ffba08]" />
    </span>
  );
}

function SocialAuthButton({ kind, onClick }: { kind: "Google" | "Microsoft"; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex h-[58px] w-full items-center justify-center gap-4 rounded-lg border border-[#d7deeb] bg-white text-[16px] font-semibold text-[#101939] transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-md focus:outline-none focus:ring-4 focus:ring-indigo-500/10"
    >
      {kind === "Google" ? <GoogleMark /> : <MicrosoftMark />}
      Continue with {kind}
    </button>
  );
}

function LoginCard() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [remember, setRemember] = useState(false);
  const [errors, setErrors] = useState<ValidationErrors>({});
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const rememberedEmail = localStorage.getItem("remembered_login_email");
    if (rememberedEmail) {
      setEmail(rememberedEmail);
      setRemember(true);
    }
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const nextErrors = validateLogin({ email, password });
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length) return;

    setSubmitting(true);
    setError("");
    setMessage("");
    try {
      const session = await api<AuthResponse>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      storeSession(session);
      if (remember) localStorage.setItem("remembered_login_email", email);
      else localStorage.removeItem("remembered_login_email");
      setMessage("Login successful. Opening your dashboard…");
      router.replace("/dashboard");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to sign in.");
    } finally {
      setSubmitting(false);
    }
  }

  function social(provider: string) {
    setError(`${provider} sign-in is not configured. Use your account email and password.`);
  }

  const inputClass =
    "h-[62px] w-full rounded-lg border border-[#d6deeb] bg-white pl-16 pr-5 text-[16px] text-slate-900 outline-none transition placeholder:text-[#647092] focus:border-indigo-500 focus:ring-4 focus:ring-indigo-500/10";

  return (
    <section className="flex w-full max-w-[628px] flex-col justify-center rounded-[18px] border border-[#d8dfeb] bg-white px-[56px] py-[48px] shadow-[0_18px_55px_rgba(70,93,150,.10)] lg:min-h-[calc(100dvh-128px)] max-[1200px]:px-10 max-[1200px]:py-9">
      <h1 className="text-[36px] font-extrabold leading-tight tracking-[-0.025em] text-[#10142f]">
        Welcome back! <span aria-hidden="true">👋</span>
      </h1>
      <p className="mt-3 text-[18px] text-[#58678c]">Login to your account to continue</p>

      <form onSubmit={submit} className="mt-10 space-y-7" noValidate>
        <label className="block">
          <span className="mb-3 block text-[16px] font-semibold text-[#111735]">Email address</span>
          <span className="relative block">
            <Mail size={22} className="absolute left-5 top-5 text-[#687694]" />
            <input
              autoComplete="email"
              type="email"
              value={email}
              onChange={(event) => {
                setEmail(event.target.value);
                if (errors.email) setErrors((current) => {
                  const { email: _email, ...remaining } = current;
                  return remaining;
                });
              }}
              placeholder="Enter your email"
              aria-invalid={Boolean(errors.email)}
              aria-describedby={errors.email ? "login-email-error" : undefined}
              className={inputClass}
            />
          </span>
          {errors.email && <span id="login-email-error" className="mt-2 block text-sm text-rose-600">{errors.email}</span>}
        </label>

        <label className="block">
          <span className="mb-3 block text-[16px] font-semibold text-[#111735]">Password</span>
          <span className="relative block">
            <LockKeyhole size={22} className="absolute left-5 top-5 text-[#687694]" />
            <input
              autoComplete="current-password"
              type={showPassword ? "text" : "password"}
              value={password}
              onChange={(event) => {
                setPassword(event.target.value);
                if (errors.password) setErrors((current) => {
                  const { password: _password, ...remaining } = current;
                  return remaining;
                });
              }}
              placeholder="Enter your password"
              aria-invalid={Boolean(errors.password)}
              aria-describedby={errors.password ? "login-password-error" : undefined}
              className={`${inputClass} pr-16`}
            />
            <button
              type="button"
              onClick={() => setShowPassword((value) => !value)}
              className="absolute right-4 top-[15px] rounded-lg p-2 text-[#687694] transition hover:bg-slate-50 hover:text-indigo-600 focus:outline-none focus:ring-2 focus:ring-indigo-500/30"
              aria-label={showPassword ? "Hide password" : "Show password"}
            >
              {showPassword ? <EyeOff size={22} /> : <Eye size={22} />}
            </button>
          </span>
          {errors.password && <span id="login-password-error" className="mt-2 block text-sm text-rose-600">{errors.password}</span>}
        </label>

        <div className="flex items-center gap-4">
          <label className="flex cursor-pointer items-center gap-3 text-[15px] text-[#1f2949]">
            <input
              type="checkbox"
              checked={remember}
              onChange={(event) => setRemember(event.target.checked)}
              className="h-5 w-5 rounded border-[#cbd5e1] accent-indigo-600"
            />
            Remember me
          </label>
          <button
            type="button"
            onClick={() => setMessage("Please contact your organization administrator to reset your password.")}
            className="ml-auto text-[15px] font-semibold text-blue-600 transition hover:text-blue-800 focus:outline-none focus:underline"
          >
            Forgot password?
          </button>
        </div>

        {error && <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">{error}</p>}
        {message && <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700">{message}</p>}

        <button
          disabled={submitting}
          className="flex h-[58px] w-full items-center justify-center rounded-lg bg-gradient-to-r from-[#1465f3] via-[#3047ed] to-[#7428e9] text-[17px] font-semibold text-white shadow-lg shadow-indigo-500/20 transition hover:brightness-105 focus:outline-none focus:ring-4 focus:ring-indigo-500/20 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {submitting ? (
            <>
              <i className="mr-3 h-5 w-5 animate-spin rounded-full border-2 border-white/40 border-t-white" />
              Logging in…
            </>
          ) : "Login"}
        </button>
      </form>

      <div className="my-10 flex items-center gap-5 text-[14px] text-[#667392]">
        <i className="h-px flex-1 bg-[#d9e0ec]" />
        <span>or continue with</span>
        <i className="h-px flex-1 bg-[#d9e0ec]" />
      </div>

      <div className="space-y-[14px]">
        <SocialAuthButton kind="Google" onClick={() => social("Google")} />
        <SocialAuthButton kind="Microsoft" onClick={() => social("Microsoft")} />
      </div>

      <p className="mt-10 text-center text-[15px] text-[#526181]">
        Don&apos;t have an account?
        <Link href="/register" className="ml-2 font-semibold text-blue-600 transition hover:text-blue-800 focus:outline-none focus:underline">
          Create account
        </Link>
      </p>
    </section>
  );
}

export function LoginExperience() {
  return (
    <main className="relative min-h-screen w-full overflow-x-hidden bg-[#f4f8ff] lg:h-[100dvh] lg:overflow-hidden">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_14%_54%,rgba(203,220,255,.68),transparent_38%),radial-gradient(circle_at_78%_32%,rgba(218,228,255,.72),transparent_44%),linear-gradient(135deg,#f7faff_0%,#eef5ff_50%,#f7f9ff_100%)]" />
      <div className="pointer-events-none absolute -right-28 -top-36 h-[480px] w-[560px] rotate-12 rounded-[45%] bg-blue-100/65" />
      <div className="pointer-events-none absolute bottom-0 right-0 h-[55%] w-[17%] opacity-30 [background-image:radial-gradient(#9db5ec_1px,transparent_1px)] [background-size:17px_17px]" />

      <div className="relative grid min-h-screen w-full lg:h-[100dvh] lg:min-h-0 lg:grid-cols-2">
        <LoginMarketingPanel />

        <section className="flex min-h-screen flex-col items-center justify-center px-5 py-8 sm:px-10 lg:min-h-0 lg:px-[4vw] lg:py-8">
          <div className="mb-8 block w-full max-w-[628px] lg:hidden">
            <ProductBrand compact />
          </div>
          <div className="w-full max-w-[628px] xl:-translate-x-[3vw]">
            <LoginCard />
          </div>
        </section>
      </div>
    </main>
  );
}
