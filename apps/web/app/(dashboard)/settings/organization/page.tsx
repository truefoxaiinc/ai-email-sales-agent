"use client";

import { ChangeEvent, FormEvent, useEffect, useRef, useState } from "react";
import {
  Bell, Building2, CalendarDays, Check, CheckCircle2, ChevronDown, ChevronRight,
  CircleDollarSign, Clipboard, Clock3, Copy, CreditCard, ExternalLink, Globe2,
  Inbox, KeyRound, Link2, LockKeyhole, Mail, MapPin, MoreHorizontal, Palette,
  Pencil, PlugZap, Plus, Save, ShieldCheck, Upload, UserRoundCheck, UsersRound,
  Webhook, X,
} from "lucide-react";

import { api } from "@/services/api-client";
import type { Organization } from "@/types/api";

type Modal = "profile" | "branding" | "email" | "domain" | null;
const tabs = ["Profile","Branding","Domains","Email Settings","Billing & Subscription","API & Integrations","Security","Team Settings"];

function IconTile({children}:{children:React.ReactNode}) {
  return <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-indigo-50 text-indigo-600">{children}</span>;
}
function Status({children}:{children:React.ReactNode}) {
  return <span className="inline-flex rounded-full bg-emerald-50 px-3 py-1 text-[9px] font-semibold text-emerald-600">{children}</span>;
}
function ActionButton({children,onClick}:{children:React.ReactNode;onClick?:()=>void}) {
  return <button onClick={onClick} className="inline-flex h-8 items-center gap-2 rounded-xl border border-indigo-100 bg-indigo-50/60 px-4 text-[10px] font-semibold text-indigo-600 hover:bg-indigo-50">{children}</button>;
}
function Card({children,id}:{children:React.ReactNode;id?:string}) {
  return <section id={id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_8px_30px_rgba(15,23,42,.035)]">{children}</section>;
}
function CardHeader({icon,title,subtitle,action}:{icon:React.ReactNode;title:string;subtitle:string;action?:React.ReactNode}) {
  return <div className="flex flex-wrap items-start gap-3"><IconTile>{icon}</IconTile><div><h2 className="text-sm font-bold">{title}</h2><p className="mt-1 text-[10px] text-slate-500">{subtitle}</p></div>{action&&<div className="ml-auto">{action}</div>}</div>;
}

function RobotLogo({src,className="h-20 w-20"}:{src:string|null;className?:string}) {
  return src?<img src={src} alt="Organization logo" className={`${className} rounded-2xl object-cover`}/>:<span className={`${className} grid place-items-center rounded-2xl bg-gradient-to-br from-indigo-100 to-violet-100 text-indigo-700 shadow-inner`}><Building2 size={34}/></span>;
}

function CompanyProfile({organization,onEdit,onCopy}:{organization:Organization;onEdit:()=>void;onCopy:()=>void}) {
  const details = [
    [UsersRound,"Organization ID",organization.id],[CalendarDays,"Founded","2019"],[Building2,"Company Size","11–50 employees"],
    [Building2,"Industry","Information Technology"],[MapPin,"Location",organization.address||"Kozhikode, Kerala, India"],[Globe2,"Website","https://www.corusinfotech.com"],
  ] as const;
  return <Card id="profile"><CardHeader icon={<Building2 size={22}/>} title="Company Profile" subtitle="Your organization’s basic information." action={<ActionButton onClick={onEdit}><Pencil size={13}/>Edit Profile</ActionButton>}/>
    <div className="mt-5 grid gap-5 sm:grid-cols-[105px_1fr]"><div className="text-center"><RobotLogo src={organization.logo_url}/><button onClick={onEdit} className="mt-2 rounded-full border border-indigo-200 px-3 py-1 text-[9px] font-semibold text-indigo-600">Change Logo</button></div><div><div className="flex flex-wrap items-center gap-3"><h3 className="text-xl font-bold">{organization.name}</h3><Status>Active</Status></div><p className="mt-2 text-xs text-slate-600">Leading technology solutions provider for modern businesses.</p><div className="mt-5 grid gap-x-5 gap-y-4 sm:grid-cols-3">{details.map(([Icon,label,value],index)=><div key={label} className={`min-w-0 ${index%3?"sm:border-l sm:border-slate-200 sm:pl-4":""}`}><p className="flex items-center gap-2 text-[9px] text-slate-500"><Icon size={13}/>{label}</p><p className="mt-1 flex items-center gap-2 truncate text-[10px] font-medium">{value}{label==="Organization ID"&&<button onClick={onCopy} aria-label="Copy organization ID"><Copy size={12}/></button>}{label==="Website"&&<ExternalLink size={11}/>}</p></div>)}</div></div></div>
  </Card>;
}

function Branding({organization,onEdit,onUpload}:{organization:Organization;onEdit:()=>void;onUpload:(event:ChangeEvent<HTMLInputElement>)=>void}) {
  return <Card id="branding"><CardHeader icon={<Palette size={21}/>} title="Branding & Appearance" subtitle="Customize your organization’s brand and visual identity." action={<ActionButton onClick={onEdit}><Pencil size={13}/>Edit Branding</ActionButton>}/>
    <div className="mt-4 grid gap-3 sm:grid-cols-[1.1fr_.85fr_1.25fr]"><div className="rounded-xl bg-slate-50 p-3"><p className="text-[9px] font-bold">Company Logo</p><div className="mt-2 flex items-center gap-3"><RobotLogo src={organization.logo_url} className="h-16 w-16"/><div><p className="text-[8px] leading-4 text-slate-500">Recommended size: 512×512<br/>PNG, JPG (Max 2MB)</p><label className="mt-2 inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-[9px] font-semibold"><Upload size={12}/>Upload Logo<input type="file" className="hidden" accept="image/png,image/jpeg" onChange={onUpload}/></label></div></div></div>
    <div className="rounded-xl bg-slate-50 p-3"><p className="text-[9px] font-bold">Brand Colors</p><p className="mt-3 text-[8px] text-slate-500">Primary Color</p><p className="mt-1 flex items-center gap-2 text-[10px] font-bold"><i className="h-5 w-5 rounded bg-[#4F46E5]"/>#4F46E5</p><p className="mt-3 text-[8px] text-slate-500">Secondary Color</p><p className="mt-1 flex items-center gap-2 text-[10px] font-bold"><i className="h-5 w-5 rounded bg-[#3B82F6]"/>#3B82F6</p></div>
    <div className="rounded-xl bg-slate-50 p-3"><p className="text-[9px] font-bold">Brand Name</p><input readOnly value={organization.name} className="mt-2 h-8 w-full rounded-lg border border-slate-200 bg-white px-3 text-[10px]"/><p className="mt-2 text-[9px] font-bold">Tagline</p><input readOnly value="Leading technology solutions" className="mt-2 h-8 w-full rounded-lg border border-slate-200 bg-white px-3 text-[10px]"/></div></div>
  </Card>;
}

function EmailSettings({organization,onEdit}:{organization:Organization;onEdit:()=>void}) {
  const rows = [[Mail,"Default Reply Email",organization.email||"contact@corusinfotech.com","Verified"],[Inbox,"Email Signature","Best regards, Corus Infotech Team","Active"],[Bell,"Notification Preferences","Email, In-app notifications","Enabled"],[CalendarDays,"Working Hours","Mon – Fri, 9:00 AM – 6:00 PM","Set"]] as const;
  return <Card id="email-settings"><CardHeader icon={<Mail size={21}/>} title="Email & Communication Settings" subtitle="Configure how your organization handles emails and notifications." action={<ActionButton onClick={onEdit}><Pencil size={13}/>Edit Settings</ActionButton>}/><div className="mt-4 space-y-1.5">{rows.map(([Icon,title,note,state])=><div key={title} className="flex items-center rounded-xl border border-slate-200 px-3 py-2"><IconTile><Icon size={16}/></IconTile><div className="ml-3"><p className="text-[10px] font-semibold">{title}</p><p className="mt-0.5 text-[9px]">{note}</p></div><Status>{state}</Status></div>)}</div></Card>;
}

function Domains({onAdd}:{onAdd:()=>void}) {
  const domains=["corusinfotech.com","mail.corusinfotech.com","app.corusinfotech.com"];
  return <Card id="domains"><CardHeader icon={<Globe2 size={21}/>} title="Domains" subtitle="Manage your custom domains for emails and communications." action={<ActionButton onClick={onAdd}><Plus size={13}/>Add Domain</ActionButton>}/><div className="mt-4 overflow-hidden rounded-xl border border-slate-200"><div className="grid grid-cols-[1.5fr_.65fr_.7fr_45px] bg-slate-50 px-4 py-2 text-[9px] text-slate-500"><span>Domain</span><span>Status</span><span>SSL</span><span>Actions</span></div>{domains.map((domain,index)=><div key={domain} className="grid grid-cols-[1.5fr_.65fr_.7fr_45px] items-center border-t border-slate-100 px-4 py-2 text-[9px]"><strong className="truncate">{domain} {index===0&&<span className="ml-2 rounded bg-emerald-50 px-2 py-1 text-emerald-600">Primary</span>}</strong><span className="flex items-center gap-2"><i className="h-2 w-2 rounded-full bg-emerald-500"/>Active</span><span className="text-emerald-600">✓ <i className="text-slate-600">Valid</i></span><button aria-label={`Manage ${domain}`} className="grid h-7 w-8 place-items-center rounded-lg border border-slate-200"><MoreHorizontal size={13}/></button></div>)}<div className="flex items-center gap-2 bg-indigo-50 px-4 py-2 text-[9px] text-indigo-600"><CheckCircle2 size={13}/>DNS settings are properly configured for all domains.</div></div></Card>;
}

function ApiIntegrations() {
  return <Card id="api-integrations"><CardHeader icon={<PlugZap size={21}/>} title="API & Integrations" subtitle="Connect with third-party tools and build custom integrations." action={<ActionButton>Manage API Keys</ActionButton>}/><div className="mt-4 grid grid-cols-3 gap-3">{[[KeyRound,"5","API Keys","View Keys"],[Building2,"3","Active Integrations","View Integrations"],[Webhook,"2","Webhooks","View Webhooks"]].map(([Icon,value,label,action])=><div key={String(label)} className="rounded-xl bg-indigo-50/60 p-4"><Icon size={20} className="text-indigo-600"/><strong className="mt-2 block text-lg">{String(value)}</strong><p className="text-[9px] font-semibold">{String(label)}</p><button className="mt-3 text-[9px] font-semibold text-indigo-600">{String(action)} →</button></div>)}</div></Card>;
}

function Security() {
  const [twoFactor,setTwoFactor]=useState(true);
  return <Card id="security"><CardHeader icon={<ShieldCheck size={21}/>} title="Security" subtitle="Keep your organization secure." action={<ActionButton>Security Settings</ActionButton>}/><div className="mt-4 divide-y divide-slate-100 rounded-xl border border-slate-200">{[[LockKeyhole,"Two-Factor Authentication","Add an extra layer of security to your account"],[ShieldCheck,"Login Activity","Monitor and review account access"],[ShieldCheck,"Data Encryption","All data is encrypted in transit and at rest"]].map(([Icon,title,note],index)=><div key={String(title)} className="flex items-center p-3"><IconTile><Icon size={16}/></IconTile><div className="ml-3"><p className="text-[10px] font-semibold">{String(title)}</p><p className="mt-0.5 text-[9px] text-slate-500">{String(note)}</p></div>{index===0?<button onClick={()=>setTwoFactor(value=>!value)} aria-label="Toggle two-factor authentication" className={`ml-auto flex h-6 w-10 rounded-full p-1 ${twoFactor?"justify-end bg-emerald-500":"justify-start bg-slate-300"}`}><i className="h-4 w-4 rounded-full bg-white"/></button>:index===1?<ChevronRight size={15} className="ml-auto"/>:<Status>Enabled</Status>}</div>)}</div></Card>;
}

function Billing() {
  return <Card id="billing"><CardHeader icon={<CreditCard size={21}/>} title="Billing & Subscription" subtitle="Manage your subscription and payment details." action={<ActionButton>View Billing</ActionButton>}/><div className="mt-4 rounded-xl bg-gradient-to-r from-indigo-50 to-violet-50 p-4"><div className="flex items-center"><IconTile><CircleDollarSign size={20}/></IconTile><div className="ml-3"><strong className="text-xs">Professional Plan</strong><p className="mt-1 text-[9px] text-slate-500">Advanced features for growing businesses</p></div><strong className="ml-auto text-sm">₹4,999 <small className="font-normal">/ month</small></strong><span className="ml-3"><Status>Active</Status></span></div><div className="mt-3 flex border-t border-indigo-100 pt-3 text-[9px]"><span>▣ &nbsp; Renews on <b>Aug 28, 2026</b></span><button className="ml-auto font-semibold text-indigo-600">View plan details →</button></div></div></Card>;
}

function EditModal({kind,organization,onClose,onSave}:{kind:Exclude<Modal,null>;organization:Organization;onClose:()=>void;onSave:(values:Partial<Organization>)=>Promise<void>}) {
  const [values,setValues]=useState({name:organization.name,email:organization.email??"",phone:organization.phone??"",address:organization.address??"",default_currency:organization.default_currency});
  const [domain,setDomain]=useState("");
  const [saving,setSaving]=useState(false);
  async function submit(event:FormEvent){event.preventDefault();if(kind==="domain"){onClose();return;}setSaving(true);await onSave(values);setSaving(false);onClose();}
  const title=kind==="profile"?"Edit Company Profile":kind==="branding"?"Edit Branding":kind==="email"?"Email Settings":"Add Domain";
  return <div className="fixed inset-0 z-[80] grid place-items-center bg-slate-950/35 p-4" role="dialog" aria-modal="true" aria-labelledby="organization-modal-title"><form onSubmit={submit} className="max-h-[92vh] w-full max-w-xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl"><div className="flex items-center"><h2 id="organization-modal-title" className="text-xl font-bold">{title}</h2><button type="button" onClick={onClose} className="ml-auto rounded-lg p-2 hover:bg-slate-100" aria-label="Close"><X size={18}/></button></div>{kind==="domain"?<label className="mt-6 block text-xs font-semibold">Domain name<input required value={domain} onChange={event=>setDomain(event.target.value)} placeholder="example.com" className="mt-2 w-full rounded-xl border border-slate-200 px-3 py-2.5 outline-none focus:border-indigo-500"/><span className="mt-3 block rounded-xl bg-indigo-50 p-3 text-[10px] font-normal text-indigo-700">After adding the domain, configure the displayed DNS verification records with your provider.</span></label>:<div className="mt-6 grid gap-4 sm:grid-cols-2">{Object.entries(values).map(([name,value])=><label key={name} className={name==="address"?"sm:col-span-2":""}><span className="mb-1.5 block text-xs font-semibold capitalize">{name.replaceAll("_"," ")}</span><input value={value} onChange={event=>setValues(current=>({...current,[name]:event.target.value}))} className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm outline-none focus:border-indigo-500"/></label>)}</div>}<div className="mt-6 flex justify-end gap-2"><button type="button" onClick={onClose} className="rounded-xl border border-slate-200 px-4 py-2.5 text-xs font-semibold">Cancel</button><button disabled={saving} className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-5 py-2.5 text-xs font-semibold text-white"><Save size={14}/>{saving?"Saving…":"Save Changes"}</button></div></form></div>;
}

export default function OrganizationSettingsPage() {
  const [organization,setOrganization]=useState<Organization|null>(null);
  const [error,setError]=useState("");
  const [toast,setToast]=useState("");
  const [modal,setModal]=useState<Modal>(null);
  const [activeTab,setActiveTab]=useState("Profile");
  const logoUrl=useRef<string|null>(null);
  useEffect(()=>{api<Organization>("/organization").then(setOrganization).catch(reason=>setError(reason instanceof Error?reason.message:"Unable to load organization."));return()=>{if(logoUrl.current)URL.revokeObjectURL(logoUrl.current);};},[]);
  async function save(values:Partial<Organization>){if(!organization)return;try{const saved=await api<Organization>("/organization",{method:"PATCH",body:JSON.stringify(values)});setOrganization(saved);setToast("Organization changes saved successfully.");setError("");}catch(reason){setError(reason instanceof Error?reason.message:"Unable to update organization.");}}
  function selectTab(tab:string){setActiveTab(tab);const target={"Profile":"profile","Branding":"branding","Domains":"domains","Email Settings":"email-settings","Billing & Subscription":"billing","API & Integrations":"api-integrations","Security":"security"}[tab];if(target)document.getElementById(target)?.scrollIntoView({behavior:"smooth",block:"start"});}
  function upload(event:ChangeEvent<HTMLInputElement>){const file=event.target.files?.[0];if(!file||!organization)return;if(logoUrl.current)URL.revokeObjectURL(logoUrl.current);logoUrl.current=URL.createObjectURL(file);setOrganization({...organization,logo_url:logoUrl.current});setToast("Logo preview updated. Save Changes to persist supported organization fields.");}
  if(!organization)return <div className="grid min-h-[60vh] place-items-center text-sm text-slate-500">{error||"Loading organization…"}</div>;
  return <div className="space-y-4 text-slate-950">
    <header className="flex flex-wrap items-start gap-4"><IconTile><Building2 size={24}/></IconTile><div><h1 className="text-[28px] font-bold tracking-tight">Organization</h1><p className="mt-1 text-sm text-slate-600">Manage your company profile, branding, domains and billing information.</p></div><div className="ml-auto flex w-full flex-wrap gap-3 lg:w-auto"><label className="relative min-w-64 flex-1 lg:w-72"><SearchIcon/><input className="h-10 w-full rounded-xl border border-slate-200 bg-white pl-10 pr-12 text-xs outline-none focus:border-indigo-500" placeholder="Search settings…"/><kbd className="absolute right-3 top-2 rounded border border-slate-200 px-1.5 py-0.5 text-[10px] text-slate-500">⌘K</kbd></label><button className="relative grid h-10 w-10 place-items-center rounded-xl border border-slate-200 bg-white"><Bell size={17}/><span className="absolute -right-1 -top-1 grid h-4 w-4 place-items-center rounded-full bg-rose-500 text-[9px] text-white">3</span></button><button onClick={()=>save({name:organization.name,email:organization.email,phone:organization.phone,address:organization.address,default_currency:organization.default_currency})} className="inline-flex h-10 items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-5 text-xs font-semibold text-white"><Check size={15}/>Save Changes<ChevronDown size={13}/></button></div></header>
    {(error||toast)&&<div className={`flex items-center rounded-xl border p-3 text-xs ${error?"border-rose-200 bg-rose-50 text-rose-700":"border-emerald-200 bg-emerald-50 text-emerald-700"}`}>{error||toast}<button className="ml-auto" onClick={()=>{setError("");setToast("");}}><X size={14}/></button></div>}
    <nav role="tablist" aria-label="Organization settings" className="flex overflow-x-auto border-b border-slate-200">{tabs.map(tab=><button role="tab" aria-selected={activeTab===tab} key={tab} onClick={()=>selectTab(tab)} className={`shrink-0 border-b-2 px-4 py-3 text-xs font-semibold ${activeTab===tab?"border-indigo-600 text-indigo-600":"border-transparent text-slate-600 hover:text-slate-950"}`}>{tab}</button>)}</nav>
    <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1.25fr)_minmax(420px,1fr)]"><div className="space-y-4"><CompanyProfile organization={organization} onEdit={()=>setModal("profile")} onCopy={()=>{void navigator.clipboard.writeText(organization.id);setToast("Organization ID copied.");}}/><Branding organization={organization} onEdit={()=>setModal("branding")} onUpload={upload}/><EmailSettings organization={organization} onEdit={()=>setModal("email")}/></div><div className="space-y-4"><Domains onAdd={()=>setModal("domain")}/><ApiIntegrations/><Security/><Billing/></div></div>
    {modal&&<EditModal kind={modal} organization={organization} onClose={()=>setModal(null)} onSave={save}/>}
  </div>;
}

function SearchIcon(){return <Globe2 size={16} className="absolute left-3 top-3 text-slate-400"/>;}
