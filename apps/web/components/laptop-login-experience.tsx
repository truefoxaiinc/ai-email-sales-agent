"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";
import {
  Apple,
  ArrowRight,
  BarChart3,
  Check,
  Eye,
  EyeOff,
  FileText,
  LockKeyhole,
  Mail,
  Moon,
  Sun,
} from "lucide-react";

import { validateLogin, type ValidationErrors } from "@/lib/validation";
import { api, storeSession } from "@/services/api-client";
import type { AuthResponse } from "@/types/api";

function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-5">
      <Image
        src="/brand/ai-sales-agent-mascot.png"
        alt="AI Sales Agent robot"
        width={92}
        height={92}
        priority
        unoptimized
        className={compact ? "h-14 w-14 object-contain" : "h-[88px] w-[88px] object-contain drop-shadow-xl"}
      />
      <div>
        <strong className={`block font-extrabold tracking-tight ${compact ? "text-xl text-[#101939]" : "text-[31px] text-white"}`}>AI Sales Agent</strong>
        <span className={`mt-1 block ${compact ? "text-xs text-[#40517e]" : "text-[16px] text-blue-100"}`}>Email Automation &amp; Quote Generation</span>
      </div>
    </div>
  );
}

function ThemeToggle() {
  const [dark, setDark] = useState(false);

  useEffect(() => setDark(document.documentElement.classList.contains("dark")), []);

  function choose(nextDark: boolean) {
    setDark(nextDark);
    document.documentElement.classList.toggle("dark", nextDark);
  }

  return (
    <div className="flex rounded-xl border border-[#d7deeb] bg-white p-1 shadow-sm" role="group" aria-label="Color theme">
      <button type="button" onClick={() => choose(false)} aria-label="Use light theme" aria-pressed={!dark} className={`grid h-8 w-8 place-items-center rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/30 ${!dark ? "bg-blue-50 text-blue-700" : "text-slate-500 hover:bg-slate-50"}`}>
        <Sun size={18} />
      </button>
      <button type="button" onClick={() => choose(true)} aria-label="Use dark theme" aria-pressed={dark} className={`grid h-8 w-8 place-items-center rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/30 ${dark ? "bg-slate-900 text-white" : "text-slate-500 hover:bg-slate-50"}`}>
        <Moon size={18} />
      </button>
    </div>
  );
}

function LaptopIllustration() {
  return (
    <div className="relative mx-auto h-[238px] w-full max-w-[570px] max-[1400px]:scale-[.86]" aria-hidden="true">
      <div className="absolute bottom-2 left-1/2 h-20 w-[480px] -translate-x-1/2 rounded-[50%] bg-cyan-400/20 blur-2xl" />
      <div className="absolute bottom-7 left-[24%] h-[184px] w-[285px] -skew-x-6 rounded-[18px] border-2 border-blue-200/80 bg-gradient-to-br from-[#082f87] to-[#1767ed] p-3 shadow-[0_22px_42px_rgba(0,21,90,.65)]">
        <div className="relative h-full overflow-hidden rounded-xl border border-blue-300/40 bg-gradient-to-br from-[#096ef0] to-[#06309e]">
          <i className="absolute left-5 top-5 h-2 w-28 rounded bg-blue-300/50" />
          <div className="absolute left-1/2 top-[52px] h-[82px] w-[116px] -translate-x-1/2 overflow-hidden rounded-xl bg-white shadow-xl">
            <div className="absolute inset-x-0 bottom-0 h-14 bg-gradient-to-br from-blue-200 to-white [clip-path:polygon(0_0,50%_60%,100%_0,100%_100%,0_100%)]" />
          </div>
        </div>
      </div>
      <div className="absolute bottom-0 left-[20%] h-8 w-[330px] -skew-x-[22deg] rounded-b-2xl bg-gradient-to-b from-blue-300 to-blue-700 shadow-xl" />
      <div className="absolute left-3 top-[76px] w-[142px] -rotate-6 rounded-xl border border-cyan-300/45 bg-blue-700/85 p-4 shadow-xl">
        <span className="text-[11px] text-blue-100">Email Open Rate</span><strong className="mt-1 block text-xl text-white">68%</strong>
        <svg className="mt-3 h-12 w-full" viewBox="0 0 110 45"><polyline points="2,39 19,27 35,31 52,14 69,21 86,7 107,13" fill="none" stroke="#20e39b" strokeWidth="3" /></svg>
      </div>
      <div className="absolute right-[13%] top-1 w-[150px] rotate-[-7deg] rounded-xl bg-white p-4 text-[#10265f] shadow-[0_18px_34px_rgba(0,17,73,.45)]">
        <strong className="block text-base">Quote</strong><strong className="mt-1 block text-xl">$12,450.00</strong>
        <i className="mt-4 block h-2 w-20 rounded bg-blue-100" /><i className="mt-2 block h-2 w-14 rounded bg-blue-100" />
        <span className="absolute -bottom-3 -right-3 grid h-10 w-10 place-items-center rounded-full bg-emerald-500 text-white shadow-lg"><Check size={22} /></span>
      </div>
      <div className="absolute bottom-8 right-2 grid h-[84px] w-[84px] place-items-center rounded-full border-[10px] border-cyan-400 border-r-blue-800 bg-[#0a276f] text-center shadow-xl">
        <span><strong className="block text-lg text-white">75%</strong><small className="whitespace-nowrap text-[9px] text-blue-100">Deals Closed</small></span>
      </div>
    </div>
  );
}

function Feature({ icon: Icon, title, description }: { icon: typeof Mail; title: string; description: string }) {
  return (
    <div className="text-center">
      <span className="mx-auto grid h-14 w-14 place-items-center rounded-xl border border-blue-300/25 bg-blue-500/25 text-white shadow-lg"><Icon size={27} /></span>
      <strong className="mt-3 block text-sm text-white">{title}</strong>
      <span className="mt-1 block text-xs leading-5 text-blue-100">{description}</span>
    </div>
  );
}

function MarketingPanel() {
  return (
    <aside className="laptop-login-marketing relative hidden overflow-hidden bg-[radial-gradient(circle_at_70%_42%,rgba(20,104,255,.65),transparent_42%),linear-gradient(145deg,#063cb9_0%,#031d66_55%,#041952_100%)] px-[42px] py-7 text-white lg:flex lg:flex-col">
      <div className="absolute right-10 top-16 grid grid-cols-5 gap-3 opacity-25">{Array.from({ length: 20 }).map((_, index) => <i key={index} className="h-1.5 w-1.5 rounded-full bg-blue-300" />)}</div>
      <Brand />
      <div className="relative mt-7">
        <h2 className="text-[clamp(30px,2.35vw,40px)] font-extrabold leading-[1.28] tracking-[-.02em]">Automate emails.<br />Generate quotes.<br />Close more deals.</h2>
        <p className="mt-3 max-w-[430px] text-[16px] leading-7 text-blue-100">AI Sales Agent helps you automate outreach, create professional quotes, and win more customers—faster.</p>
      </div>
      <div className="min-h-0 flex-1"><LaptopIllustration /></div>
      <div className="relative grid grid-cols-3 gap-5 pb-1">
        <Feature icon={Mail} title="Email Automation" description="Smart follow-ups and sequences" />
        <Feature icon={FileText} title="Quote Generation" description="Create accurate quotes in seconds" />
        <Feature icon={BarChart3} title="Advanced Analytics" description="Track performance and close more deals" />
      </div>
    </aside>
  );
}

function GoogleMark() {
  return <span className="text-[23px] font-extrabold leading-none text-blue-600">G</span>;
}

function MicrosoftMark() {
  return <span className="grid h-6 w-6 grid-cols-2 gap-[2px]" aria-hidden="true"><i className="bg-[#f35325]" /><i className="bg-[#81bc06]" /><i className="bg-[#05a6f0]" /><i className="bg-[#ffba08]" /></span>;
}

function SocialButton({ provider, onClick }: { provider: "Google" | "Microsoft" | "Apple"; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} className="flex h-[50px] w-full items-center justify-center gap-4 rounded-lg border border-[#d7deeb] bg-white text-[15px] font-semibold text-[#101939] transition hover:-translate-y-0.5 hover:border-blue-300 hover:shadow-md focus:outline-none focus:ring-4 focus:ring-blue-500/10">
      {provider === "Google" ? <GoogleMark /> : provider === "Microsoft" ? <MicrosoftMark /> : <Apple size={23} fill="currentColor" strokeWidth={1.5} />}
      Continue with {provider}
    </button>
  );
}

function LoginForm() {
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
      const session = await api<AuthResponse>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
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

  const inputClass = "h-[56px] w-full rounded-lg border border-[#d6deeb] bg-white pl-14 pr-5 text-[15px] text-slate-900 outline-none transition placeholder:text-[#647092] focus:border-blue-500 focus:ring-4 focus:ring-blue-500/10";

  return (
    <section className="laptop-login-form w-full max-w-[610px]">
      <h1 className="text-[36px] font-extrabold leading-tight tracking-[-.025em] text-[#10142f]">Welcome back</h1>
      <p className="mt-2 text-[17px] text-[#58678c]">Sign in to your AI Sales Agent account</p>
      <form onSubmit={submit} className="mt-8 space-y-5" noValidate>
        <label className="block">
          <span className="mb-2 block text-[15px] font-semibold text-[#111735]">Email address</span>
          <span className="relative block">
            <Mail size={21} className="absolute left-4 top-[18px] text-[#687694]" />
            <input autoComplete="email" type="email" value={email} onChange={(event) => { setEmail(event.target.value); setErrors((current) => { const { email: _email, ...remaining } = current; return remaining; }); }} placeholder="Enter your email" aria-invalid={Boolean(errors.email)} aria-describedby={errors.email ? "email-error" : undefined} className={inputClass} />
          </span>
          {errors.email && <span id="email-error" className="mt-1 block text-sm text-rose-600">{errors.email}</span>}
        </label>
        <label className="block">
          <span className="mb-2 block text-[15px] font-semibold text-[#111735]">Password</span>
          <span className="relative block">
            <LockKeyhole size={21} className="absolute left-4 top-[18px] text-[#687694]" />
            <input autoComplete="current-password" type={showPassword ? "text" : "password"} value={password} onChange={(event) => { setPassword(event.target.value); setErrors((current) => { const { password: _password, ...remaining } = current; return remaining; }); }} placeholder="Enter your password" aria-invalid={Boolean(errors.password)} aria-describedby={errors.password ? "password-error" : undefined} className={`${inputClass} pr-14`} />
            <button type="button" onClick={() => setShowPassword((value) => !value)} className="absolute right-3 top-[11px] rounded-lg p-2 text-[#687694] hover:bg-slate-50 hover:text-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-500/30" aria-label={showPassword ? "Hide password" : "Show password"}>{showPassword ? <EyeOff size={21} /> : <Eye size={21} />}</button>
          </span>
          {errors.password && <span id="password-error" className="mt-1 block text-sm text-rose-600">{errors.password}</span>}
        </label>
        <div className="flex items-center gap-4">
          <label className="flex cursor-pointer items-center gap-3 text-[14px] text-[#1f2949]"><input type="checkbox" checked={remember} onChange={(event) => setRemember(event.target.checked)} className="h-5 w-5 rounded border-[#cbd5e1] accent-blue-600" />Remember me</label>
          <button type="button" onClick={() => setMessage("Please contact your organization administrator to reset your password.")} className="ml-auto text-[14px] font-semibold text-blue-600 hover:text-blue-800 focus:outline-none focus:underline">Forgot password?</button>
        </div>
        {error && <p role="alert" className="rounded-lg border border-rose-200 bg-rose-50 p-2.5 text-sm text-rose-700">{error}</p>}
        {message && <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-sm text-emerald-700">{message}</p>}
        <button disabled={submitting} className="flex h-[56px] w-full items-center justify-center gap-4 rounded-lg bg-gradient-to-r from-[#095bea] to-[#086af5] text-[17px] font-semibold text-white shadow-lg shadow-blue-500/20 transition hover:brightness-105 focus:outline-none focus:ring-4 focus:ring-blue-500/20 disabled:cursor-not-allowed disabled:opacity-60">
          {submitting ? <><i className="h-5 w-5 animate-spin rounded-full border-2 border-white/40 border-t-white" />Signing in…</> : <>Sign in <ArrowRight size={22} /></>}
        </button>
      </form>
      <div className="my-6 flex items-center gap-5 text-[14px] text-[#667392]"><i className="h-px flex-1 bg-[#d9e0ec]" /><span>or continue with</span><i className="h-px flex-1 bg-[#d9e0ec]" /></div>
      <div className="space-y-[10px]">
        <SocialButton provider="Google" onClick={() => social("Google")} />
        <SocialButton provider="Microsoft" onClick={() => social("Microsoft")} />
        <SocialButton provider="Apple" onClick={() => social("Apple")} />
      </div>
      <p className="mt-7 text-center text-[15px] text-[#526181]">Don&apos;t have an account?<Link href="/register" className="ml-2 font-semibold text-blue-600 hover:text-blue-800 focus:outline-none focus:underline">Sign up</Link></p>
    </section>
  );
}

export function LaptopLoginExperience() {
  return (
    <main className="relative min-h-screen w-full overflow-x-hidden bg-[#f5f7fb] px-4 pb-2 pt-4 lg:h-[100dvh] lg:overflow-hidden lg:px-[22px]">
      <div className="relative mx-auto grid min-h-[calc(100vh-62px)] max-w-[1500px] overflow-hidden rounded-[18px] border border-[#dfe5ee] bg-white shadow-[0_12px_44px_rgba(60,80,130,.10)] lg:h-[calc(100dvh-62px)] lg:min-h-0 lg:grid-cols-[49%_51%]">
        <MarketingPanel />
        <section className="laptop-login-panel relative flex min-h-screen flex-col items-center justify-center bg-white px-5 py-8 sm:px-10 lg:min-h-0 lg:px-[7%] lg:py-4">
          <div className="absolute right-5 top-5"><ThemeToggle /></div>
          <div className="mb-8 w-full max-w-[610px] lg:hidden"><Brand compact /></div>
          <LoginForm />
        </section>
      </div>
      <footer className="mx-auto flex h-[46px] max-w-[1500px] items-center justify-center gap-6 text-[13px] text-[#6b7899] max-sm:h-auto max-sm:flex-wrap max-sm:gap-3 max-sm:py-4">
        <span>© 2025 AI Sales Agent. All rights reserved.</span><i className="h-4 w-px bg-slate-300" /><Link href="/privacy" className="hover:text-blue-600">Privacy Policy</Link><i className="h-4 w-px bg-slate-300" /><Link href="/terms" className="hover:text-blue-600">Terms of Service</Link>
      </footer>
    </main>
  );
}
