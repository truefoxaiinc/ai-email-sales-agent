import type { UserRole } from "@/types/api";

export type DisplayRole = "Admin" | "Manager" | "Sales Rep" | "Support" | "Viewer" | "Custom";
export type DisplayStatus = "Active" | "Inactive" | "Invited" | "Suspended";

export interface UserPresentation {
  name: string;
  email: string;
  role: DisplayRole;
  status: DisplayStatus;
  lastActive: string;
  joinedOn: string;
  department: string;
  avatar: string;
  avatarClass: string;
}

export const sampleUsers: UserPresentation[] = [
  { name:"Rahul Sharma", email:"rahul@acme.com", role:"Admin", status:"Active", lastActive:"Today, 10:30 AM", joinedOn:"May 1, 2025", department:"Administration", avatar:"RS", avatarClass:"bg-slate-800" },
  { name:"Priya Mehta", email:"priya@acme.com", role:"Manager", status:"Active", lastActive:"Today, 9:15 AM", joinedOn:"May 3, 2025", department:"Sales", avatar:"PM", avatarClass:"bg-amber-700" },
  { name:"Arjun Singh", email:"arjun@acme.com", role:"Sales Rep", status:"Active", lastActive:"Yesterday, 4:45 PM", joinedOn:"May 5, 2025", department:"Sales", avatar:"AS", avatarClass:"bg-amber-400" },
  { name:"Neha Tiwari", email:"neha@acme.com", role:"Sales Rep", status:"Active", lastActive:"Yesterday, 11:20 AM", joinedOn:"May 7, 2025", department:"Sales", avatar:"NT", avatarClass:"bg-violet-600" },
  { name:"Rohit Kumar", email:"rohit@acme.com", role:"Viewer", status:"Active", lastActive:"May 21, 2025", joinedOn:"May 10, 2025", department:"Operations", avatar:"RK", avatarClass:"bg-blue-500" },
  { name:"Sneha Patel", email:"sneha@acme.com", role:"Support", status:"Inactive", lastActive:"May 18, 2025", joinedOn:"May 12, 2025", department:"Support", avatar:"SP", avatarClass:"bg-pink-500" },
  { name:"Deepak Verma", email:"deepak@acme.com", role:"Sales Rep", status:"Invited", lastActive:"–", joinedOn:"May 22, 2025", department:"Sales", avatar:"DK", avatarClass:"bg-cyan-500" },
  { name:"Manish Jain", email:"manish@acme.com", role:"Viewer", status:"Inactive", lastActive:"May 15, 2025", joinedOn:"May 8, 2025", department:"Operations", avatar:"MJ", avatarClass:"bg-purple-600" },
];

export const roles = [
  { name:"Admin" as DisplayRole, count:2, description:"Full access to all features and settings.", color:"violet", system:true },
  { name:"Manager" as DisplayRole, count:5, description:"Manage team, quotes, products and reports.", color:"blue" },
  { name:"Sales Rep" as DisplayRole, count:12, description:"Create quotes, manage customers and deals.", color:"green" },
  { name:"Support" as DisplayRole, count:3, description:"Manage tickets, customers and quotes.", color:"orange" },
  { name:"Viewer" as DisplayRole, count:4, description:"View-only access to allowed modules.", color:"slate" },
  { name:"Custom" as DisplayRole, count:2, description:"Custom role with specific permissions.", color:"pink" },
];

const displayRoleByApiRole: Record<UserRole, DisplayRole> = {
  admin: "Admin",
  sales_manager: "Manager",
  sales_agent: "Sales Rep",
  reviewer: "Viewer",
};

export const toDisplayRole = (role: UserRole): DisplayRole => displayRoleByApiRole[role];
