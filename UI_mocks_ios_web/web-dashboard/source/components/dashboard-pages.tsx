"use client";

import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertCircle,
  Bot,
  Camera,
  CheckCircle2,
  Cpu,
  Gauge,
  Radio,
  Sparkles,
  Thermometer,
  Waves,
  Zap,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";

type Metric = {
  label: string;
  value: string;
  detail: string;
  color: string;
  points: number[];
  icon: React.ComponentType<{ className?: string }>;
};

function makeSeries(base: number, amplitude: number, count = 34) {
  return Array.from({ length: count }, (_, index) => {
    const wave = Math.sin(index * 0.68) * amplitude;
    const wobble = ((index * 17) % 9 - 4) * amplitude * 0.08;
    return base + wave + wobble;
  });
}

function pathFrom(points: number[], width = 180, height = 46) {
  const min = Math.min(...points);
  const max = Math.max(...points);
  const span = Math.max(max - min, 1);
  return points
    .map((point, index) => {
      const x = (index / Math.max(points.length - 1, 1)) * width;
      const y = height - ((point - min) / span) * (height - 8) - 4;
      return `${index === 0 ? "M" : "L"}${x.toFixed(2)},${y.toFixed(2)}`;
    })
    .join(" ");
}

function Sparkline({ points, color }: { points: number[]; color: string }) {
  return (
    <svg
      viewBox="0 0 180 46"
      className="h-12 w-full"
      role="img"
      aria-label="Recent metric trend"
      preserveAspectRatio="none"
    >
      <g className="chart-grid">
        <line x1="0" x2="180" y1="12" y2="12" />
        <line x1="0" x2="180" y1="34" y2="34" />
      </g>
      <path
        className="chart-path"
        d={pathFrom(points)}
        stroke={color}
        strokeWidth="2.8"
      />
    </svg>
  );
}

function MetricCard({ metric }: { metric: Metric }) {
  const Icon = metric.icon;
  return (
    <article className="paper-card min-w-0 p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.12em] text-muted-foreground">
            {metric.label}
          </p>
          <p className="metric-value mt-1 text-2xl font-black md:text-3xl">
            {metric.value}
          </p>
        </div>
        <span
          className="grid size-9 shrink-0 place-items-center rounded-xl border-2 border-[var(--ink)]"
          style={{ backgroundColor: `${metric.color}1f`, color: metric.color }}
        >
          <Icon className="size-5" />
        </span>
      </div>
      <Sparkline points={metric.points} color={metric.color} />
      <p className="text-[11px] text-muted-foreground">{metric.detail}</p>
    </article>
  );
}

function StatusRow({
  icon: Icon,
  label,
  value,
  note,
}: {
  icon: React.ComponentType<{ className?: string }>;
  label: string;
  value: string;
  note: string;
}) {
  return (
    <div className="flex items-center gap-3 border-b border-dashed border-[var(--border)] py-3 last:border-0">
      <div className="grid size-9 shrink-0 place-items-center rounded-xl border-2 border-[var(--ink)] bg-[var(--blue-soft)]">
        <Icon className="size-5 text-[var(--blue)]" />
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between gap-3">
          <p className="truncate text-sm font-bold">{label}</p>
          <Badge className="border border-[var(--ink)] bg-[var(--lime-soft)] text-[var(--ink)]">
            {value}
          </Badge>
        </div>
        <p className="mt-0.5 truncate text-xs text-muted-foreground">{note}</p>
      </div>
    </div>
  );
}

export function OverviewPage() {
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const timer = window.setInterval(() => setTick((value) => value + 1), 1400);
    return () => window.clearInterval(timer);
  }, []);

  const metrics = useMemo<Metric[]>(
    () => [
      {
        label: "Camera FPS",
        value: `${30 + (tick % 3 === 0 ? 1 : 0)}`,
        detail: "Target 30 · no dropped frames",
        color: "#287ee7",
        points: makeSeries(30, 1.2).map((value, index) =>
          index === 33 ? value + (tick % 2) : value,
        ),
        icon: Camera,
      },
      {
        label: "GPU load",
        value: `${58 + (tick % 4)}%`,
        detail: "GR3D · detector active",
        color: "#83c92e",
        points: makeSeries(58, 6.5),
        icon: Cpu,
      },
      {
        label: "Temperature",
        value: `${57 + (tick % 5 === 0 ? 1 : 0)}°C`,
        detail: "23°C below warning threshold",
        color: "#f26c57",
        points: makeSeries(57, 2.4),
        icon: Thermometer,
      },
      {
        label: "Power",
        value: `${(14.8 + (tick % 3) * 0.1).toFixed(1)} W`,
        detail: "25 W power mode",
        color: "#d8a911",
        points: makeSeries(14.8, 1.5),
        icon: Zap,
      },
    ],
    [tick],
  );

  return (
    <div className="mx-auto flex w-full max-w-[1580px] flex-col gap-6">
      <section className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-[var(--blue)]">
            Local-first observability
          </p>
          <h1 className="sketch-heading mt-1 text-3xl font-black md:text-4xl">
            Everything looks healthy
          </h1>
          <p className="mt-4 max-w-2xl text-sm text-muted-foreground md:text-base">
            One glance for robot state, edge compute, current behavior and the
            event path that produced it.
          </p>
        </div>
        <div className="flex items-center gap-2 self-start rounded-2xl border-2 border-[var(--ink)] bg-[var(--lime-soft)] px-4 py-3 shadow-[3px_4px_0_rgba(30,37,34,.12)] lg:self-auto">
          <CheckCircle2 className="size-6 text-[var(--lime)]" />
          <div>
            <p className="text-sm font-black uppercase tracking-wider">
              All systems healthy
            </p>
            <p className="metric-value text-[10px] text-muted-foreground">
              updated {tick % 2 === 0 ? "now" : "1s ago"}
            </p>
          </div>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {metrics.map((metric) => (
          <MetricCard key={metric.label} metric={metric} />
        ))}
      </section>

      <section className="grid gap-6 xl:grid-cols-[1.15fr_.85fr]">
        <article className="paper-card overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b-2 border-dashed border-[var(--border)] p-5">
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.14em] text-muted-foreground">
                Reachy Mini
              </p>
              <h2 className="mt-1 text-xl font-black">Current robot state</h2>
            </div>
            <Badge className="gap-1.5 border border-[var(--ink)] bg-[var(--lime-soft)] text-[var(--ink)]">
              <span className="status-dot !size-2" /> Online
            </Badge>
          </div>
          <div className="grid gap-5 p-5 md:grid-cols-[220px_1fr]">
            <div className="graph-paper grid min-h-52 place-items-center rounded-2xl border-2 border-dashed border-[var(--border)] p-4 text-center">
              <div>
                <div className="relative mx-auto grid size-28 place-items-center rounded-[38%] border-[3px] border-[var(--ink)] bg-white shadow-[4px_5px_0_rgba(30,37,34,.12)]">
                  <span className="absolute -top-9 left-5 h-9 w-1.5 -rotate-12 rounded-full border border-[var(--ink)] bg-[var(--lime)]" />
                  <span className="absolute -top-9 right-5 h-9 w-1.5 rotate-12 rounded-full border border-[var(--ink)] bg-[var(--lime)]" />
                  <Bot className="size-16" />
                </div>
                <p className="mt-5 text-lg font-black text-[var(--lime)]">FRIENDLY</p>
                <p className="text-xs text-muted-foreground">Looking at Pranav</p>
              </div>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-2xl border-2 border-[var(--ink)] bg-[var(--blue-soft)] p-4">
                <p className="text-xs uppercase tracking-wider text-muted-foreground">
                  Current behavior
                </p>
                <p className="mt-2 flex items-center gap-2 text-lg font-black text-[var(--blue)]">
                  <Gauge className="size-5" /> TRACK PERSON
                </p>
                <p className="mt-1 text-xs text-muted-foreground">Confidence 94%</p>
              </div>
              <div className="rounded-2xl border-2 border-[var(--ink)] bg-[var(--lime-soft)] p-4">
                <p className="text-xs uppercase tracking-wider text-muted-foreground">
                  Control owner
                </p>
                <p className="mt-2 flex items-center gap-2 text-lg font-black">
                  <Bot className="size-5" /> AUTONOMY
                </p>
                <p className="mt-1 text-xs text-muted-foreground">No remote lease</p>
              </div>
              <div className="rounded-2xl border-2 border-[var(--ink)] bg-white p-4">
                <p className="text-xs uppercase tracking-wider text-muted-foreground">
                  Motor mode
                </p>
                <p className="metric-value mt-2 text-lg font-black">ENABLED</p>
                <p className="mt-1 text-xs text-muted-foreground">Loop 50 Hz · age 12 ms</p>
              </div>
              <div className="rounded-2xl border-2 border-[var(--ink)] bg-white p-4">
                <p className="text-xs uppercase tracking-wider text-muted-foreground">
                  Pose
                </p>
                <p className="metric-value mt-2 text-lg font-black">YAW −2°</p>
                <p className="mt-1 text-xs text-muted-foreground">Pitch 1° · Roll 0°</p>
              </div>
            </div>
          </div>
        </article>

        <article className="paper-card p-5">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.14em] text-muted-foreground">
                Jetson Orin Nano Super
              </p>
              <h2 className="mt-1 text-xl font-black">Runtime health</h2>
            </div>
            <Radio className="size-6 text-[var(--lime)]" />
          </div>
          <div className="mt-4">
            <StatusRow
              icon={Activity}
              label="Perception plane"
              value="READY"
              note="Detector 11 ms · tracker 2 ms"
            />
            <StatusRow
              icon={Sparkles}
              label="Cognitive plane"
              value="IDLE"
              note="VLM unloaded from active queue"
            />
            <StatusRow
              icon={Waves}
              label="Audio plane"
              value="READY"
              note="VAD · ASR · TTS online"
            />
            <StatusRow
              icon={Radio}
              label="Network"
              value="STRONG"
              note="RTT 18 ms · packet loss 0.2%"
            />
          </div>
          <div className="mt-4 rounded-2xl border-2 border-dashed border-[var(--ink)] bg-[var(--paper-deep)] p-4">
            <div className="flex items-center justify-between text-xs font-bold">
              <span>Unified memory</span>
              <span className="metric-value">5.1 / 8 GB</span>
            </div>
            <Progress
              value={64}
              className="mt-3 h-3 border border-[var(--ink)] bg-white [&_[data-slot=progress-indicator]]:bg-[var(--blue)]"
            />
          </div>
        </article>
      </section>

      <section className="grid gap-6 lg:grid-cols-[1.35fr_.65fr]">
        <article className="paper-card p-5">
          <div className="flex items-center justify-between gap-3">
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.14em] text-muted-foreground">
                Latest event path
              </p>
              <h2 className="mt-1 text-xl font-black">Fast reflex, no VLM needed</h2>
            </div>
            <Badge variant="outline" className="border-[var(--ink)] bg-white">
              118 ms end-to-end
            </Badge>
          </div>
          <div className="mt-5 flex flex-wrap items-center gap-2 md:gap-3">
            {["PERSON ENTERED", "WAVE", "ANTENNA WAVE"].map((event, index) => (
              <div key={event} className="flex items-center gap-2 md:gap-3">
                <div
                  className="rounded-2xl border-2 border-[var(--ink)] px-4 py-3 text-sm font-black shadow-[2px_3px_0_rgba(30,37,34,.12)]"
                  style={{
                    backgroundColor:
                      index === 0
                        ? "var(--blue-soft)"
                        : index === 1
                          ? "var(--coral-soft)"
                          : "var(--lime-soft)",
                  }}
                >
                  {event}
                </div>
                {index < 2 && <span className="text-2xl">→</span>}
              </div>
            ))}
          </div>
          <p className="doodle-note mt-5 text-xs">
            ↳ the quick path stayed quick — exactly what we want.
          </p>
        </article>

        <article className="paper-card border-[var(--ink)] bg-[var(--lime-soft)] p-5">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="mt-0.5 size-6 shrink-0 text-[var(--lime)]" />
            <div>
              <p className="font-black">No critical alerts</p>
              <p className="mt-1 text-xs text-muted-foreground">
                Camera, motors, services and transport all report healthy.
              </p>
            </div>
          </div>
          <div className="mt-5 flex items-center gap-2 border-t border-dashed border-[var(--ink)] pt-4 text-xs">
            <AlertCircle className="size-4" />
            Warning threshold: Jetson 80°C
          </div>
        </article>
      </section>
    </div>
  );
}
