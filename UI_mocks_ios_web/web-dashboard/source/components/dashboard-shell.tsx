"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Bot,
  ChartNoAxesCombined,
  CircleDot,
  Cpu,
  LayoutDashboard,
  Radio,
  Timer,
  Waves,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarInset,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarRail,
  SidebarTrigger,
} from "@/components/ui/sidebar";

const navItems = [
  { label: "Overview", href: "/", icon: LayoutDashboard },
  { label: "Reachy", href: "/reachy", icon: Bot },
  { label: "Jetson", href: "/jetson", icon: Cpu },
  { label: "Telemetry", href: "/telemetry", icon: Waves },
  { label: "Latency", href: "/latency", icon: Timer },
  { label: "Network", href: "/network", icon: Radio },
  { label: "Benchmarks", href: "/benchmarks", icon: ChartNoAxesCombined },
];

const titles: Record<string, string> = {
  "/": "System overview",
  "/reachy": "Reachy motor & I/O",
  "/jetson": "Jetson system health",
  "/telemetry": "Live telemetry",
  "/latency": "Pipeline latency",
  "/network": "Network & stream",
  "/benchmarks": "Benchmark lab",
};

export function DashboardShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();

  return (
    <SidebarProvider>
      <Sidebar variant="inset" collapsible="icon" className="border-none">
        <SidebarHeader className="border-b-2 border-dashed border-sidebar-border p-4">
          <div className="flex items-center gap-3 overflow-hidden">
            <div className="grid size-10 shrink-0 place-items-center rounded-[14px] border-2 border-[var(--ink)] bg-[var(--lime-soft)] text-[var(--ink)] shadow-[2px_3px_0_rgba(30,37,34,.14)]">
              <Bot className="size-6" aria-hidden="true" />
            </div>
            <div className="min-w-0 group-data-[collapsible=icon]:hidden">
              <p className="truncate text-lg font-bold tracking-tight">
                Embodied<span className="text-[var(--lime)]">Lens</span>
              </p>
              <p className="truncate text-xs text-muted-foreground">
                Reachy + Jetson control plane
              </p>
            </div>
          </div>
        </SidebarHeader>

        <SidebarContent className="graph-paper">
          <SidebarGroup>
            <SidebarGroupLabel>Dashboard</SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu>
                {navItems.map((item) => (
                  <SidebarMenuItem key={item.href}>
                    <SidebarMenuButton
                      asChild
                      isActive={pathname === item.href}
                      tooltip={item.label}
                      className="h-10 border border-transparent data-[active=true]:border-[var(--ink)] data-[active=true]:bg-[var(--lime-soft)] data-[active=true]:shadow-[2px_2px_0_rgba(30,37,34,.12)]"
                    >
                      <Link href={item.href}>
                        <item.icon />
                        <span>{item.label}</span>
                      </Link>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                ))}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
          <SidebarGroup className="mt-auto group-data-[collapsible=icon]:hidden">
            <div className="mx-2 rounded-2xl border-2 border-dashed border-[var(--ink)] bg-[var(--yellow)]/20 p-3 text-[11px] leading-relaxed text-muted-foreground">
              <p className="font-black text-[var(--ink)]">DATA CONTRACT</p>
              <p className="mt-1">WebSocket telemetry · 10 Hz UI · 50 Hz motor loop</p>
            </div>
          </SidebarGroup>
        </SidebarContent>

        <SidebarFooter className="border-t-2 border-dashed border-sidebar-border p-3">
          <div className="flex items-center gap-2 rounded-xl border border-[var(--ink)] bg-white/80 p-2 group-data-[collapsible=icon]:justify-center">
            <span className="status-dot shrink-0" />
            <div className="min-w-0 group-data-[collapsible=icon]:hidden">
              <p className="text-xs font-bold">Simulated stream</p>
              <p className="truncate text-[10px] text-muted-foreground">
                Jetson adapter not connected
              </p>
            </div>
          </div>
        </SidebarFooter>
        <SidebarRail />
      </Sidebar>

      <SidebarInset className="min-w-0 bg-transparent">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b-2 border-dashed border-[var(--border)] bg-[rgba(251,250,244,.88)] px-4 backdrop-blur-md md:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <SidebarTrigger className="size-9 rounded-xl border border-[var(--ink)] bg-white" />
            <div className="min-w-0">
              <p className="truncate text-sm font-bold md:text-base">
                {titles[pathname] ?? "EmbodiedLens"}
              </p>
              <p className="hidden text-[11px] text-muted-foreground sm:block">
                Reachy Mini · Jetson Orin Nano Super
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Badge
              variant="outline"
              className="gap-1.5 border-[var(--ink)] bg-white text-[10px] uppercase tracking-wider"
            >
              <CircleDot className="size-3 text-[var(--blue)]" />
              Mock data
            </Badge>
            <Badge className="hidden gap-1.5 border border-[var(--ink)] bg-[var(--lime-soft)] text-[var(--ink)] sm:inline-flex">
              <Activity className="size-3" /> Live
            </Badge>
          </div>
        </header>
        <div className="min-w-0 p-4 md:p-6 xl:p-8">{children}</div>
      </SidebarInset>
    </SidebarProvider>
  );
}
