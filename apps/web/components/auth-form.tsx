"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { validateLogin, validateRegistration, type ValidationErrors } from "@/lib/validation";
import { api, storeSession } from "@/services/api-client";
import type { AuthResponse } from "@/types/api";

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const [values, setValues] = useState({
    organization_name: "",
    full_name: "",
    email: "",
    password: "",
  });
  const [errors, setErrors] = useState<ValidationErrors>({});
  const [apiError, setApiError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const nextErrors =
      mode === "login" ? validateLogin(values) : validateRegistration(values);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length) return;
    setSubmitting(true);
    setApiError("");
    try {
      const session = await api<AuthResponse>(`/auth/${mode}`, {
        method: "POST",
        body: JSON.stringify(
          mode === "login"
            ? { email: values.email, password: values.password }
            : values,
        ),
      });
      storeSession(session);
      router.replace("/dashboard");
    } catch (error) {
      setApiError(error instanceof Error ? error.message : "Unable to continue.");
    } finally {
      setSubmitting(false);
    }
  }

  function field(name: keyof typeof values, label: string, type = "text") {
    return (
      <label>
        <span className="label">{label}</span>
        <input
          className="field"
          type={type}
          value={values[name]}
          onChange={(event) => setValues({ ...values, [name]: event.target.value })}
        />
        {errors[name] && <span className="error">{errors[name]}</span>}
      </label>
    );
  }

  return (
    <form onSubmit={submit} className="panel w-full max-w-md space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-white">
          {mode === "login" ? "Sign in" : "Create your organization"}
        </h1>
        <p className="mt-2 text-sm text-slate-400">
          {mode === "login" ? "Access your business workspace." : "The first account becomes the organization admin."}
        </p>
      </div>
      {mode === "register" && field("organization_name", "Organization name")}
      {mode === "register" && field("full_name", "Full name")}
      {field("email", "Email", "email")}
      {field("password", "Password", "password")}
      {apiError && <p className="error rounded-lg bg-rose-950/40 p-3">{apiError}</p>}
      <button className="button w-full" disabled={submitting}>
        {submitting ? "Please wait…" : mode === "login" ? "Sign in" : "Register"}
      </button>
      <p className="text-center text-sm text-slate-400">
        {mode === "login" ? "Need an account? " : "Already registered? "}
        <Link className="text-blue-300 hover:text-blue-200" href={mode === "login" ? "/register" : "/login"}>
          {mode === "login" ? "Register" : "Sign in"}
        </Link>
      </p>
    </form>
  );
}
