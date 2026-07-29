"use client";

import { FormEvent, ReactNode, useEffect, useMemo, useState } from "react";
import {
  ChevronDown, ChevronLeft, ChevronRight, Filter, KeyRound, Mail, MoreVertical,
  Plus, Search, ShieldCheck, SlidersHorizontal, UserPlus, Users, X, Eye,
  Headphones, BriefcaseBusiness, BarChart3, Send, Copy, Ban, UserRoundCog,
} from "lucide-react";

import { api } from "@/services/api-client";
import type { User, UserRole } from "@/types/api";
import {
  roles, toDisplayRole,
  type DisplayRole, type DisplayStatus, type UserPresentation,
} from "@/lib/users-roles-data";

type Modal = "invite" | "add-role" | "permissions" | "user" | null;

const roleStyles: Record<DisplayRole,string> = {
  Admin:"bg-violet-100 text-violet-700", Manager:"bg-blue-100 text-blue-700",
  "Sales Rep":"bg-emerald-100 text-emerald-700", Support:"bg-orange-100 text-orange-700",
  Viewer:"bg-slate-100 text-slate-600", Custom:"bg-pink-100 text-pink-700",
};
const statusStyles: Record<DisplayStatus,string> = {
  Active:"bg-emerald-50 text-emerald-700", Inactive:"bg-slate-100 text-slate-600",
  Invited:"bg-blue-50 text-blue-700", Suspended:"bg-rose-50 text-rose-700",
};

function Button({children,className="",...props}:React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button {...props} className={`inline-flex h-10 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 text-xs font-semibold text-slate-800 transition hover:border-indigo-200 hover:bg-indigo-50 disabled:cursor-not-allowed disabled:opacity-60 ${className}`}>{children}</button>;
}
function SearchBox({value,onChange,placeholder,compact=false}:{value:string;onChange:(value:string)=>void;placeholder:string;compact?:boolean}) {
  return <label className={`relative block ${compact?"w-60":"w-full sm:w-[320px]"}`}><Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16}/><input value={value} onChange={event=>onChange(event.target.value)} placeholder={placeholder} className="h-10 w-full rounded-xl border border-slate-200 bg-white pl-10 pr-12 text-xs outline-none transition focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100"/>{!compact&&<kbd className="absolute right-3 top-2.5 rounded border border-slate-200 bg-slate-50 px-1.5 text-[10px] text-slate-500">⌘K</kbd>}</label>;
}
function Badge({children,className}:{children:ReactNode;className:string}) {
  return <span className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-[10px] font-medium ${className}`}>{children}</span>;
}
function StatusBadge({status}:{status:DisplayStatus}) {
  return <Badge className={statusStyles[status]}><i className={`h-1.5 w-1.5 rounded-full ${status==="Active"?"bg-emerald-500":status==="Invited"?"bg-blue-500":status==="Suspended"?"bg-rose-500":"bg-slate-500"}`}/>{status}</Badge>;
}
function RoleBadge({role}:{role:DisplayRole}) { return <Badge className={roleStyles[role]}>{role}</Badge>; }

function StatCard({icon,value,label,note,color}:{icon:ReactNode;value:string;label:string;note:string;color:string}) {
  return <article className="flex min-h-[108px] items-center rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_8px_30px_rgba(15,23,42,.025)] transition hover:-translate-y-0.5 hover:shadow-md">
    <span className={`grid h-16 w-16 shrink-0 place-items-center rounded-xl ${color}`}>{icon}</span>
    <div className="ml-5"><strong className="text-2xl text-slate-950">{value}</strong><p className="mt-1 text-xs text-slate-600">{label}</p><p className={`mt-2 text-[11px] ${note.startsWith("↑")?"text-emerald-600":"text-slate-500"}`}>{note}</p></div>
  </article>;
}

function ModalShell({title,onClose,children}:{title:string;onClose:()=>void;children:ReactNode}) {
  return <div className="fixed inset-0 z-[90] grid place-items-center bg-slate-950/35 p-4" role="dialog" aria-modal="true" aria-labelledby="users-modal-title"><section className="max-h-[92vh] w-full max-w-xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl"><header className="flex items-center"><h2 id="users-modal-title" className="text-xl font-bold">{title}</h2><button onClick={onClose} className="ml-auto rounded-lg p-2 hover:bg-slate-100" aria-label="Close dialog"><X size={18}/></button></header>{children}</section></div>;
}

function InviteModal({onClose,onCreated}:{onClose:()=>void;onCreated:(user:User)=>void}) {
  const [values,setValues]=useState({full_name:"",email:"",password:"",role:"sales_agent" as UserRole,department:"Sales",message:""});
  const [saving,setSaving]=useState(false); const [error,setError]=useState("");
  async function submit(event:FormEvent){event.preventDefault();setError("");setSaving(true);try{const password=values.password||`Welcome-${crypto.randomUUID().slice(0,8)}!`;const user=await api<User>("/organization/users",{method:"POST",body:JSON.stringify({full_name:values.full_name,email:values.email,password,role:values.role})});onCreated(user);onClose();}catch(reason){setError(reason instanceof Error?reason.message:"Unable to send invitation.");}finally{setSaving(false);}}
  return <ModalShell title="Invite User" onClose={onClose}><form onSubmit={submit} className="mt-6 space-y-4"><div className="grid gap-4 sm:grid-cols-2"><Field label="Full name"><input required minLength={2} value={values.full_name} onChange={e=>setValues({...values,full_name:e.target.value})} placeholder="Enter full name"/></Field><Field label="Work email"><input required type="email" value={values.email} onChange={e=>setValues({...values,email:e.target.value})} placeholder="name@company.com"/></Field><Field label="Role"><select value={values.role} onChange={e=>setValues({...values,role:e.target.value as UserRole})}><option value="admin">Admin</option><option value="sales_manager">Manager</option><option value="sales_agent">Sales Rep</option><option value="reviewer">Viewer</option></select></Field><Field label="Department"><input value={values.department} onChange={e=>setValues({...values,department:e.target.value})}/></Field></div><Field label="Optional personal message"><textarea rows={3} value={values.message} onChange={e=>setValues({...values,message:e.target.value})} placeholder="Add a welcome message…"/></Field>{error&&<p className="rounded-xl bg-rose-50 p-3 text-xs text-rose-700">{error}</p>}<div className="flex justify-end gap-2"><Button type="button" onClick={onClose}>Cancel</Button><Button disabled={saving} className="border-0 bg-gradient-to-r from-blue-600 to-violet-600 text-white hover:bg-indigo-600"><Send size={14}/>{saving?"Sending…":"Send Invitation"}</Button></div></form></ModalShell>;
}
function Field({label,children}:{label:string;children:ReactNode}) {return <label className="block text-xs font-semibold text-slate-700">{label}<span className="[&>*]:mt-2 [&>*]:w-full [&>*]:rounded-xl [&>*]:border [&>*]:border-slate-200 [&>*]:bg-white [&>*]:px-3 [&>*]:py-2.5 [&>*]:text-sm [&>*]:font-normal [&>*]:outline-none focus-within:[&>*]:border-indigo-400">{children}</span></label>;}

function RoleModal({onClose}:{onClose:()=>void}) {
  const groups=["Dashboard","Inbox","Automations","Quotes","Products & Services","Customers","Organization","Users & Roles"]; const [selected,setSelected]=useState<string[]>(["Dashboard","Inbox","Quotes"]);
  return <ModalShell title="Add Role" onClose={onClose}><form className="mt-6 space-y-4" onSubmit={e=>{e.preventDefault();onClose();}}><Field label="Role name"><input required placeholder="e.g. Account Executive"/></Field><Field label="Description"><textarea rows={2} placeholder="Describe what this role can do"/></Field><Field label="Clone permissions from"><select><option>Start from scratch</option>{roles.map(role=><option key={role.name}>{role.name}</option>)}</select></Field><fieldset><legend className="text-xs font-semibold">Permission groups</legend><div className="mt-2 grid gap-2 sm:grid-cols-2">{groups.map(group=><label key={group} className="flex items-center gap-3 rounded-xl border border-slate-200 p-3 text-xs"><input type="checkbox" checked={selected.includes(group)} onChange={()=>setSelected(current=>current.includes(group)?current.filter(item=>item!==group):[...current,group])}/>{group}</label>)}</div></fieldset><div className="flex justify-end gap-2"><Button type="button" onClick={onClose}>Cancel</Button><Button className="border-0 bg-gradient-to-r from-blue-600 to-violet-600 text-white">Create Role</Button></div></form></ModalShell>;
}

function UserDrawer({user,onClose,onStatus}:{user:UserPresentation;onClose:()=>void;onStatus:(status:DisplayStatus)=>void}) {
  return <div className="fixed inset-0 z-[90] bg-slate-950/25" onMouseDown={onClose}><aside className="absolute inset-y-0 right-0 w-full max-w-md bg-white p-6 shadow-2xl" onMouseDown={e=>e.stopPropagation()} role="dialog" aria-modal="true"><button onClick={onClose} className="float-right rounded-lg p-2 hover:bg-slate-100" aria-label="Close user details"><X size={18}/></button><div className={`grid h-16 w-16 place-items-center rounded-full text-lg font-bold text-white ${user.avatarClass}`}>{user.avatar}</div><h2 className="mt-4 text-xl font-bold">{user.name}</h2><p className="text-sm text-slate-500">{user.email}</p><div className="mt-4 flex gap-2"><RoleBadge role={user.role}/><StatusBadge status={user.status}/></div><dl className="mt-8 grid grid-cols-2 gap-4 rounded-2xl bg-slate-50 p-5 text-xs"><div><dt className="text-slate-500">Department</dt><dd className="mt-1 font-semibold">{user.department}</dd></div><div><dt className="text-slate-500">Joined</dt><dd className="mt-1 font-semibold">{user.joinedOn}</dd></div><div className="col-span-2"><dt className="text-slate-500">Last active</dt><dd className="mt-1 font-semibold">{user.lastActive}</dd></div></dl><h3 className="mt-8 text-sm font-bold">Actions</h3><div className="mt-3 grid gap-2"><Button onClick={()=>onStatus(user.status==="Active"?"Inactive":"Active")}><UserRoundCog size={15}/>{user.status==="Active"?"Deactivate":"Activate"} user</Button>{user.status==="Invited"&&<><Button><Mail size={15}/>Resend invitation</Button><Button><Copy size={15}/>Copy invitation link</Button></>}<Button className="text-rose-600"><Ban size={15}/>Suspend user</Button></div></aside></div>;
}

function RoleIcon({name}:{name:DisplayRole}) {
  const Icon=name==="Admin"?ShieldCheck:name==="Manager"?BriefcaseBusiness:name==="Sales Rep"?BarChart3:name==="Support"?Headphones:name==="Viewer"?Eye:UserPlus;
  return <Icon size={25}/>;
}

export function UsersRolesWorkspace() {
  const [apiUsers,setApiUsers]=useState<User[]|null>(null); const [loadError,setLoadError]=useState("");
  const [query,setQuery]=useState(""); const [tableQuery,setTableQuery]=useState(""); const [status,setStatus]=useState<"All Statuses"|DisplayStatus>("All Statuses");
  const [activeTab,setActiveTab]=useState<"Users"|"Roles">("Users"); const [modal,setModal]=useState<Modal>(null); const [selected,setSelected]=useState<UserPresentation|null>(null);
  const [toast,setToast]=useState(""); const [localStatuses,setLocalStatuses]=useState<Record<string,DisplayStatus>>({});
  useEffect(()=>{api<User[]>("/organization/users").then(setApiUsers).catch(reason=>{setLoadError(reason instanceof Error?reason.message:"Unable to load organization users.");setApiUsers([]);});},[]);
  const presented=useMemo<UserPresentation[]>(()=>{
    return (apiUsers??[]).map((user,index)=>({name:user.full_name,email:user.email,role:toDisplayRole(user.role),status:localStatuses[user.email]??(user.is_active?"Active":"Inactive"),lastActive:"Recently",joinedOn:new Date(user.created_at).toLocaleDateString("en-US",{month:"short",day:"numeric",year:"numeric"}),department:"Organization",avatar:user.full_name.split(" ").map(part=>part[0]).join("").slice(0,2).toUpperCase(),avatarClass:["bg-slate-800","bg-amber-700","bg-violet-600","bg-blue-500"][index%4]}));
  },[apiUsers,localStatuses]);
  const effectiveQuery=(query||tableQuery).toLowerCase();
  const filtered=presented.filter(user=>(!effectiveQuery||`${user.name} ${user.email}`.toLowerCase().includes(effectiveQuery))&&(status==="All Statuses"||user.status===status));
  function updateStatus(user:UserPresentation,next:DisplayStatus){setLocalStatuses(current=>({...current,[user.email]:next}));setSelected({...user,status:next});setToast(`${user.name} is now ${next.toLowerCase()}.`);}
  return <div className="min-h-[calc(100vh-64px)] text-[#0F172A]">
    <header className="flex flex-wrap items-start gap-4 border-b border-slate-200 pb-5"><div><h1 className="text-[25px] font-bold tracking-tight">Users &amp; Roles</h1><p className="mt-1 text-xs text-slate-600">Manage your team members and set role-based access permissions.</p></div><div className="ml-auto flex w-full flex-wrap gap-3 lg:w-auto"><SearchBox value={query} onChange={setQuery} placeholder="Search users by name or email..."/><Button><Filter size={16}/>Filter</Button><Button onClick={()=>setModal("invite")} className="border-0 bg-gradient-to-r from-blue-600 to-violet-600 px-6 text-white hover:bg-indigo-600"><Plus size={17}/>Invite User</Button></div></header>
    {(toast||loadError)&&<div className={`mt-4 flex rounded-xl border p-3 text-xs ${loadError?"border-amber-200 bg-amber-50 text-amber-800":"border-emerald-200 bg-emerald-50 text-emerald-700"}`}>{toast||`${loadError} Showing presentation data.`}<button className="ml-auto" onClick={()=>{setToast("");setLoadError("");}}><X size={14}/></button></div>}
    <div className="mt-3 flex border-b border-slate-200" role="tablist">{(["Users","Roles"] as const).map(tab=><button key={tab} onClick={()=>setActiveTab(tab)} role="tab" aria-selected={activeTab===tab} className={`border-b-2 px-6 py-3 text-xs font-semibold ${activeTab===tab?"border-blue-600 text-blue-600":"border-transparent text-slate-600"}`}>{tab}</button>)}</div>
    <section className="mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-4"><StatCard icon={<Users size={31}/>} value={String(presented.length)} label="Total Users" note="Organization members" color="bg-blue-50 text-blue-600"/><StatCard icon={<ShieldCheck size={31}/>} value={String(presented.filter(user=>user.status==="Active").length)} label="Active Users" note="Enabled accounts" color="bg-emerald-50 text-emerald-600"/><StatCard icon={<UserPlus size={31}/>} value={String(presented.filter(user=>user.status==="Invited").length)} label="Invited" note="Pending invites" color="bg-violet-50 text-violet-600"/><StatCard icon={<KeyRound size={31}/>} value={String(new Set(presented.map(user=>user.role)).size)} label="Roles" note="Assigned roles" color="bg-orange-50 text-orange-500"/></section>
    <section className={`mt-5 grid items-start gap-5 ${activeTab==="Users"?"xl:grid-cols-[minmax(0,1fr)_355px]":"grid-cols-1"}`}>
      {activeTab==="Users"&&<div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-[0_8px_30px_rgba(15,23,42,.025)]"><header className="flex flex-wrap items-center gap-3 border-b border-slate-200 p-5"><h2 className="mr-auto text-sm font-bold">All Users (28)</h2><SearchBox compact value={tableQuery} onChange={setTableQuery} placeholder="Search users..."/><select aria-label="Filter user status" value={status} onChange={e=>setStatus(e.target.value as typeof status)} className="h-10 rounded-xl border border-slate-200 bg-white px-4 text-xs font-semibold outline-none"><option>All Statuses</option><option>Active</option><option>Inactive</option><option>Invited</option><option>Suspended</option></select><Button aria-label="Additional filters" className="w-11 px-0"><SlidersHorizontal size={16}/></Button></header>
        <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-left"><thead className="bg-slate-50/80 text-[10px] font-semibold text-slate-600"><tr>{["User","Role","Status","Last Active","Joined On","Actions"].map(label=><th key={label} className="px-5 py-3">{label}</th>)}</tr></thead><tbody>{filtered.map(user=><tr key={user.email} onClick={()=>{setSelected(user);setModal("user");}} className="cursor-pointer border-t border-slate-100 transition hover:bg-slate-50"><td className="px-5 py-3"><div className="flex items-center gap-3"><span className={`grid h-9 w-9 place-items-center rounded-full text-[10px] font-bold text-white ${user.avatarClass}`}>{user.avatar}</span><span><strong className="block text-xs">{user.name}</strong><small className="mt-1 block text-[10px] text-slate-500">{user.email}</small></span></div></td><td className="px-5 py-3"><RoleBadge role={user.role}/></td><td className="px-5 py-3"><StatusBadge status={user.status}/></td><td className="px-5 py-3 text-[10px] text-slate-600"><span className="mr-2 inline-block h-1.5 w-1.5 rounded-full bg-emerald-500"/>{user.lastActive}</td><td className="px-5 py-3 text-[10px] text-slate-600">{user.joinedOn}</td><td className="px-5 py-3"><button onClick={event=>{event.stopPropagation();setSelected(user);setModal("user");}} className="grid h-8 w-8 place-items-center rounded-lg border border-slate-200 hover:bg-slate-50" aria-label={`Manage ${user.name}`}>{user.status==="Invited"?<Mail size={14}/>:<MoreVertical size={14}/>}</button></td></tr>)}{!filtered.length&&<tr><td colSpan={6} className="py-16 text-center text-sm text-slate-500">No users match your filters.</td></tr>}</tbody></table></div>
        <footer className="flex flex-wrap items-center gap-3 border-t border-slate-200 px-5 py-4 text-[10px] text-slate-600"><span>Showing 1 to {Math.min(8,filtered.length)} of 28 users</span><div className="mx-auto flex"><Button className="h-9 rounded-r-none px-3" aria-label="Previous page"><ChevronLeft size={14}/></Button>{[1,2,3,4].map(page=><Button key={page} className={`h-9 rounded-none border-l-0 px-4 ${page===1?"bg-blue-50 text-blue-600":""}`}>{page}</Button>)}<Button className="h-9 rounded-l-none border-l-0 px-3" aria-label="Next page"><ChevronRight size={14}/></Button></div><select className="ml-auto h-9 rounded-xl border border-slate-200 px-3 text-xs"><option>10 / page</option><option>25 / page</option></select></footer></div>}
      <RolesPanel expanded={activeTab==="Roles"} onAdd={()=>setModal("add-role")} onPermissions={()=>setModal("permissions")}/>
    </section>
    {modal==="invite"&&<InviteModal onClose={()=>setModal(null)} onCreated={user=>{setApiUsers(current=>[...(current??[]),user]);setToast(`Invitation prepared for ${user.email}.`);}}/>}
    {modal==="add-role"&&<RoleModal onClose={()=>{setModal(null);setToast("Custom role created.");}}/>}
    {modal==="permissions"&&<RoleModal onClose={()=>setModal(null)}/>}
    {modal==="user"&&selected&&<UserDrawer user={selected} onClose={()=>setModal(null)} onStatus={next=>updateStatus(selected,next)}/>}
  </div>;
}

function RolesPanel({expanded,onAdd,onPermissions}:{expanded:boolean;onAdd:()=>void;onPermissions:()=>void}) {
  return <aside className={`rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_8px_30px_rgba(15,23,42,.025)] ${expanded?"mx-auto w-full max-w-4xl":""}`}><header className="flex items-center"><h2 className="text-sm font-bold">Roles (6)</h2><Button onClick={onAdd} className="ml-auto h-9 text-blue-600"><Plus size={15}/>Add Role</Button></header><div className={`mt-4 grid gap-3 ${expanded?"md:grid-cols-2":""}`}>{roles.map(role=><article key={role.name} className="flex min-h-[82px] items-start rounded-xl border border-slate-200 p-3 transition hover:border-indigo-200"><span className={`grid h-14 w-14 shrink-0 place-items-center rounded-xl ${roleStyles[role.name]}`}><RoleIcon name={role.name}/></span><div className="ml-4 min-w-0"><div className="flex items-center gap-2"><strong className="text-xs">{role.name}</strong>{role.system&&<Badge className="bg-violet-50 text-violet-600">System</Badge>}</div><p className="mt-1 text-[10px] text-slate-600">{role.count} users</p><p className="mt-2 text-[10px] leading-4 text-slate-600">{role.description}</p></div><button className="ml-auto p-1" aria-label={`Manage ${role.name} role`}><MoreVertical size={15}/></button></article>)}</div><Button onClick={onPermissions} className="mt-4 w-full text-blue-600"><ShieldCheck size={14}/>View Role Permissions</Button></aside>;
}
