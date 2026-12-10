"use client";

import * as React from "react";
import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  Antenna,
  Bot,
  Camera,
  CheckCircle2,
  Cpu,
  Download,
  Gauge,
  HardDrive,
  MemoryStick,
  Mic2,
  Network,
  Play,
  Radio,
  RefreshCw,
  Router,
  ShieldCheck,
  Sparkles,
  Thermometer,
  Timer,
  Volume2,
  Wifi,
  Zap,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";

type PlotSeries = {
  name: string;
  color: string;
  points: number[];
};

type PlotEvent = {
  index: number;
  label: string;
  color?: string;
};

const plotFont = '"Comic Sans MS", "Comic Neue", "Bradley Hand", cursive';

function wave(base: number, amplitude: number, length = 32, phase = 0) {
  return Array.from({ length }, (_, index) =>
    Number(
      (
        base +
        Math.sin(index * 0.61 + phase) * amplitude +
        Math.cos(index * 0.23 + phase) * amplitude * 0.32
      ).toFixed(2),
    ),
  );
}

function linePath(points: number[], min: number, max: number, width: number, height: number) {
  const span = Math.max(max - min, 0.001);
  return points
    .map((value, index) => {
      const x = (index / Math.max(points.length - 1, 1)) * width;
      const y = height - ((value - min) / span) * height;
      return `${index === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
}

function PageIntro({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: string;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <section className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
      <div>
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-[var(--blue)]">
          {eyebrow}
        </p>
        <h1 className="sketch-heading mt-1 text-3xl font-black md:text-4xl">{title}</h1>
        <p className="mt-4 max-w-3xl text-sm text-muted-foreground md:text-base">
          {description}
        </p>
      </div>
      {action && <div className="flex shrink-0 flex-wrap items-center gap-2">{action}</div>}
    </section>
  );
}

function MetricTile({
  label,
  value,
  detail,
  icon: Icon,
  accent = "var(--blue)",
}: {
  label: string;
  value: string;
  detail: string;
  icon: React.ComponentType<{ className?: string }>;
  accent?: string;
}) {
  return (
    <article className="paper-card min-w-0 p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-[11px] font-bold uppercase tracking-[0.12em] text-muted-foreground">
            {label}
          </p>
          <p className="metric-value mt-2 text-2xl font-black">{value}</p>
          <p className="mt-1 truncate text-[11px] text-muted-foreground">{detail}</p>
        </div>
        <span
          className="grid size-9 shrink-0 place-items-center rounded-xl border-2 border-[var(--ink)]"
          style={{ color: accent, backgroundColor: `color-mix(in srgb, ${accent} 13%, white)` }}
        >
          <Icon className="size-5" />
        </span>
      </div>
    </article>
  );
}

function LinePlot({
  title,
  subtitle,
  unit,
  series,
  min,
  max,
  threshold,
  events = [],
  height = 230,
}: {
  title: string;
  subtitle: string;
  unit: string;
  series: PlotSeries[];
  min?: number;
  max?: number;
  threshold?: number;
  events?: PlotEvent[];
  height?: number;
}) {
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);
  const all = series.flatMap((item) => item.points);
  const low = min ?? Math.min(...all);
  const high = max ?? Math.max(...all);
  const plotLow = Math.min(low, threshold ?? low);
  const plotHigh = Math.max(high, threshold ?? high);
  const count = Math.max(series[0]?.points.length ?? 1, 1);
  const width = 720;
  const plotHeight = 150;
  const top = 42;
  const left = 52;
  const right = 16;
  const innerWidth = width - left - right;
  const yFor = (value: number) =>
    top + plotHeight - ((value - plotLow) / Math.max(plotHigh - plotLow, 0.001)) * plotHeight;
  const xFor = (index: number) => left + (index / Math.max(count - 1, 1)) * innerWidth;

  function handlePointer(event: React.PointerEvent<SVGSVGElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    const svgX = ((event.clientX - rect.left) / rect.width) * width;
    const ratio = Math.min(1, Math.max(0, (svgX - left) / innerWidth));
    setHoverIndex(Math.round(ratio * (count - 1)));
  }

  return (
    <article className="paper-card overflow-hidden p-4 md:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-black">{title}</h2>
          <p className="text-xs text-muted-foreground">{subtitle}</p>
        </div>
        <div className="flex flex-wrap gap-3 text-[11px] font-bold">
          {series.map((item) => (
            <span key={item.name} className="flex items-center gap-1.5">
              <span
                className="h-1.5 w-5 rounded-full border border-[var(--ink)]"
                style={{ backgroundColor: item.color }}
              />
              {item.name}
            </span>
          ))}
        </div>
      </div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="mt-3 w-full select-none overflow-visible"
        role="img"
        aria-label={`${title}, ${subtitle}`}
        style={{ fontFamily: plotFont }}
        onPointerMove={handlePointer}
        onPointerLeave={() => setHoverIndex(null)}
      >
        {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
          const y = top + plotHeight * ratio;
          const value = plotHigh - (plotHigh - plotLow) * ratio;
          return (
            <g key={ratio}>
              <line
                x1={left}
                x2={width - right}
                y1={y}
                y2={y}
                stroke="rgba(30,37,34,.16)"
                strokeDasharray="3 6"
              />
              <text x={left - 8} y={y + 4} textAnchor="end" fontSize="11" fill="#65706a">
                {value.toFixed(value >= 10 ? 0 : 1)}
              </text>
            </g>
          );
        })}
        <text x="8" y="26" fontSize="11" fontWeight="700" fill="#65706a">
          {unit}
        </text>
        {threshold !== undefined && (
          <g>
            <line
              x1={left}
              x2={width - right}
              y1={yFor(threshold)}
              y2={yFor(threshold)}
              stroke="var(--coral)"
              strokeWidth="2"
              strokeDasharray="8 5"
            />
            <text
              x={width - right - 4}
              y={yFor(threshold) - 6}
              textAnchor="end"
              fontSize="10"
              fontWeight="700"
              fill="var(--coral)"
            >
              threshold {threshold}{unit}
            </text>
          </g>
        )}
        {events.map((event) => (
          <g key={`${event.index}-${event.label}`}>
            <line
              x1={xFor(event.index)}
              x2={xFor(event.index)}
              y1={top}
              y2={top + plotHeight}
              stroke={event.color ?? "var(--coral)"}
              strokeDasharray="4 5"
            />
            <text
              x={xFor(event.index) + 4}
              y={top + 10}
              fontSize="9"
              fontWeight="700"
              fill={event.color ?? "var(--coral)"}
            >
              {event.label}
            </text>
          </g>
        ))}
        {series.map((item) => (
          <path
            key={item.name}
            d={linePath(item.points, plotLow, plotHigh, innerWidth, plotHeight)}
            transform={`translate(${left} ${top})`}
            fill="none"
            stroke={item.color}
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
            vectorEffect="non-scaling-stroke"
          />
        ))}
        <text x={left} y={top + plotHeight + 24} fontSize="10" fill="#65706a">
          −30s
        </text>
        <text x={width - right} y={top + plotHeight + 24} textAnchor="end" fontSize="10" fill="#65706a">
          now
        </text>
        {hoverIndex !== null && (
          <g>
            <line
              x1={xFor(hoverIndex)}
              x2={xFor(hoverIndex)}
              y1={top}
              y2={top + plotHeight}
              stroke="var(--ink)"
              strokeWidth="1.5"
              strokeDasharray="2 3"
            />
            {series.map((item) => (
              <circle
                key={item.name}
                cx={xFor(hoverIndex)}
                cy={yFor(item.points[hoverIndex] ?? 0)}
                r="4"
                fill={item.color}
                stroke="var(--ink)"
                strokeWidth="1.5"
              />
            ))}
          </g>
        )}
      </svg>
      {hoverIndex !== null && (
        <div className="mt-1 flex flex-wrap gap-3 border-t border-dashed border-[var(--border)] pt-2 text-xs">
          {series.map((item) => (
            <span key={item.name}>
              {item.name}: <b className="metric-value">{item.points[hoverIndex]}{unit}</b>
            </span>
          ))}
        </div>
      )}
    </article>
  );
}

function DetailRow({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="flex items-center justify-between gap-4 border-b border-dashed border-[var(--border)] py-2.5 last:border-0">
      <span className="text-xs font-bold">{label}</span>
      <span className="text-right">
        <span className="metric-value text-xs font-black">{value}</span>
        {note && <span className="ml-2 text-[10px] text-muted-foreground">{note}</span>}
      </span>
    </div>
  );
}

export function ReachyPage() {
  const [motorsEnabled, setMotorsEnabled] = useState(true);
  const [lastAction, setLastAction] = useState("TRACK PERSON · 12 ms ago");
  const headTarget = wave(3, 7, 32, 0.8);
  const headActual = headTarget.map((value, index) =>
    Number((value - Math.sin(index * 0.75) * 0.8).toFixed(2)),
  );
  const antennaTarget = wave(22, 18, 32, 1.1);
  const antennaActual = antennaTarget.map((value, index) =>
    Number((value - Math.cos(index * 0.55) * 2.2).toFixed(2)),
  );

  return (
    <div className="mx-auto flex w-full max-w-[1580px] flex-col gap-6">
      <PageIntro
        eyebrow="Robot plane"
        title="Reachy is tracking smoothly"
        description="Position, target, control ownership, motor-loop timing, I/O and safety limits—without pretending the high-level API exposes raw servo internals."
        action={
          <>
            <div className="flex items-center gap-2 rounded-xl border-2 border-[var(--ink)] bg-white px-3 py-2 text-xs font-bold">
              Motors {motorsEnabled ? "enabled" : "relaxed"}
              <Switch
                checked={motorsEnabled}
                onCheckedChange={setMotorsEnabled}
                aria-label="Toggle simulated motor mode"
                className="data-[state=checked]:bg-[var(--lime)]"
              />
            </div>
            <Button
              className="rounded-xl border-2 border-[var(--ink)] bg-[var(--ink)] shadow-[2px_3px_0_rgba(30,37,34,.16)]"
              onClick={() => setLastAction("ANTENNA WAVE · just now")}
            >
              <Play /> Test gesture
            </Button>
          </>
        }
      />

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricTile label="Control owner" value="AUTONOMY" detail="No remote lease" icon={Bot} accent="var(--lime)" />
        <MetricTile label="Motor loop" value="50 Hz" detail="Command age 12 ms" icon={Activity} />
        <MetricTile label="Pose error" value="0.8°" detail="p95 over 30 seconds" icon={Gauge} accent="var(--coral)" />
        <MetricTile label="Body yaw" value="−2.1°" detail="Target −2.0°" icon={RefreshCw} accent="var(--yellow)" />
      </section>

      <section className="grid gap-6 xl:grid-cols-2">
        <LinePlot
          title="Head pose · actual vs target"
          subtitle="Yaw command tracking at the dashboard sample rate"
          unit="°"
          min={-8}
          max={12}
          series={[
            { name: "actual", color: "var(--blue)", points: headActual },
            { name: "target", color: "var(--coral)", points: headTarget },
          ]}
          events={[{ index: 19, label: "PERSON MOVED" }]}
        />
        <LinePlot
          title="Antenna motion · actual vs target"
          subtitle="Left antenna position; right follows mirrored profile"
          unit="°"
          min={0}
          max={45}
          series={[
            { name: "actual", color: "var(--lime)", points: antennaActual },
            { name: "target", color: "var(--ink)", points: antennaTarget },
          ]}
          events={[{ index: 23, label: "WAVE" }]}
        />
      </section>

      <section className="grid gap-6 xl:grid-cols-[1.15fr_.85fr]">
        <article className="paper-card overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b-2 border-dashed border-[var(--border)] p-5">
            <div>
              <p className="text-xs font-bold uppercase tracking-[.14em] text-muted-foreground">Joint snapshot</p>
              <h2 className="mt-1 text-xl font-black">Position envelope</h2>
            </div>
            <Badge className="border border-[var(--ink)] bg-[var(--lime-soft)] text-[var(--ink)]">within limits</Badge>
          </div>
          <div className="overflow-x-auto p-5">
            <table className="w-full min-w-[620px] text-left text-xs">
              <thead>
                <tr className="border-b-2 border-[var(--ink)] text-[10px] uppercase tracking-wider text-muted-foreground">
                  <th className="pb-2">Axis</th><th className="pb-2">Actual</th><th className="pb-2">Target</th><th className="pb-2">Error</th><th className="pb-2">Limit</th><th className="pb-2">State</th>
                </tr>
              </thead>
              <tbody className="metric-value">
                {[
                  ["Head yaw", "−2.8°", "−2.0°", "0.8°", "±60°"],
                  ["Head pitch", "+1.3°", "+1.0°", "0.3°", "−25…+35°"],
                  ["Head roll", "+0.1°", "0.0°", "0.1°", "±20°"],
                  ["Body yaw", "−2.1°", "−2.0°", "0.1°", "±160°"],
                  ["Left antenna", "+28.4°", "+30.0°", "1.6°", "0…45°"],
                  ["Right antenna", "+27.9°", "+30.0°", "2.1°", "0…45°"],
                ].map((row) => (
                  <tr key={row[0]} className="border-b border-dashed border-[var(--border)] last:border-0">
                    {row.map((cell, index) => <td key={cell} className={`py-3 pr-5 ${index === 0 ? "font-sans font-bold" : ""}`}>{cell}</td>)}
                    <td className="py-3"><Badge className="border border-[var(--ink)] bg-[var(--lime-soft)] text-[10px] text-[var(--ink)]">OK</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </article>

        <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-1">
          <article className="paper-card p-5">
            <p className="text-xs font-bold uppercase tracking-[.14em] text-muted-foreground">Robot I/O</p>
            <h2 className="mt-1 text-xl font-black">Senses & voice</h2>
            <div className="mt-4 grid grid-cols-2 gap-3">
              {[
                [Camera, "Camera", "30 FPS", "1920×1080"],
                [Mic2, "Microphone", "−34 dBFS", "VAD ready"],
                [Antenna, "Sound DoA", "+21°", "confidence 0.82"],
                [Volume2, "Speaker", "READY", "volume 62%"],
              ].map(([Icon, label, value, note]) => {
                const TypedIcon = Icon as React.ComponentType<{ className?: string }>;
                return <div key={String(label)} className="rounded-2xl border-2 border-[var(--ink)] bg-white p-3"><TypedIcon className="size-5 text-[var(--blue)]" /><p className="mt-2 text-[10px] uppercase text-muted-foreground">{String(label)}</p><p className="metric-value mt-1 text-sm font-black">{String(value)}</p><p className="text-[10px] text-muted-foreground">{String(note)}</p></div>;
              })}
            </div>
          </article>
          <article className="paper-card bg-[var(--lime-soft)] p-5">
            <div className="flex items-start gap-3"><ShieldCheck className="size-6 text-[var(--lime)]" /><div><p className="font-black">Safety envelope clear</p><p className="mt-1 text-xs text-muted-foreground">No limit, timeout or control-conflict events.</p></div></div>
            <div className="mt-4 border-t border-dashed border-[var(--ink)] pt-3"><DetailRow label="Last command" value={lastAction} /><DetailRow label="Daemon state" value="READY" /><DetailRow label="Full-state stream" value="10 Hz" /></div>
          </article>
        </div>
      </section>
    </div>
  );
}

export function JetsonPage() {
  const [checkCount, setCheckCount] = useState(0);
  const temperature = wave(57, 2.8, 40, 0.4);
  const power = wave(14.8, 1.7, 40, 1.2);
  const memory = wave(64, 4.2, 40, 0.2);
  const gpu = wave(59, 10, 40, 1.6);
  const services = [
    ["Camera ingest", "RUNNING", "30 FPS · 4 ms", "var(--blue)"],
    ["Detector", "RUNNING", "TensorRT · 11 ms", "var(--lime)"],
    ["Tracker", "RUNNING", "ByteTrack · 2 ms", "var(--lime)"],
    ["Gesture", "RUNNING", "18 ms · 94%", "var(--lime)"],
    ["Vision-language model", "IDLE", "warm pool · queue 0", "var(--yellow)"],
    ["ASR / TTS", "READY", "local services", "var(--blue)"],
    ["Reachy adapter", "CONNECTED", "10 Hz state", "var(--lime)"],
    ["Dashboard API", "RUNNING", "WebSocket 10 Hz", "var(--blue)"],
  ];

  return (
    <div className="mx-auto flex w-full max-w-[1580px] flex-col gap-6">
      <PageIntro
        eyebrow="Edge compute"
        title="Jetson has thermal headroom"
        description="The useful tegrastats signals, storage and service health are grouped by actionability. Raw counters remain available below without crowding the overview."
        action={<Button variant="outline" className="rounded-xl border-2 border-[var(--ink)] bg-white" onClick={() => setCheckCount((value) => value + 1)}><RefreshCw /> Run health check</Button>}
      />
      {checkCount > 0 && <div className="rounded-xl border-2 border-[var(--ink)] bg-[var(--lime-soft)] px-4 py-3 text-sm font-bold"><CheckCircle2 className="mr-2 inline size-4 text-[var(--lime)]" />Health check passed · services responded · run {checkCount}</div>}

      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-6">
        <MetricTile label="CPU" value="42%" detail="6 cores active · 1.5 GHz" icon={Cpu} />
        <MetricTile label="GPU / GR3D" value="61%" detail="918 MHz · detector active" icon={Sparkles} accent="var(--lime)" />
        <MetricTile label="Unified RAM" value="5.1 GB" detail="64% of 8 GB" icon={MemoryStick} accent="var(--coral)" />
        <MetricTile label="Thermal peak" value="57°C" detail="23°C to warning" icon={Thermometer} accent="var(--coral)" />
        <MetricTile label="Board power" value="14.9 W" detail="25 W mode · 10.1 W spare" icon={Zap} accent="var(--yellow)" />
        <MetricTile label="Storage" value="42%" detail="55 / 128 GB used" icon={HardDrive} accent="var(--blue)" />
      </section>

      <section className="grid gap-6 xl:grid-cols-2">
        <LinePlot title="Thermal trend" subtitle="Highest reported thermal zone" unit="°C" min={40} max={85} threshold={80} series={[{ name: "peak temp", color: "var(--coral)", points: temperature }]} events={[{ index: 24, label: "VLM START", color: "var(--blue)" }]} />
        <LinePlot title="Power draw" subtitle="VDD_IN board input rail" unit="W" min={5} max={25} threshold={23} series={[{ name: "VDD_IN", color: "var(--yellow)", points: power }]} events={[{ index: 24, label: "VLM START", color: "var(--blue)" }]} />
        <LinePlot title="Compute utilization" subtitle="GPU and unified-memory pressure" unit="%" min={0} max={100} threshold={90} series={[{ name: "GPU", color: "var(--lime)", points: gpu }, { name: "RAM", color: "var(--blue)", points: memory }]} />
        <article className="paper-card p-5">
          <div className="flex items-start justify-between gap-3"><div><p className="text-xs font-bold uppercase tracking-[.14em] text-muted-foreground">System profile</p><h2 className="mt-1 text-xl font-black">JetPack runtime</h2></div><Badge className="border border-[var(--ink)] bg-[var(--lime-soft)] text-[var(--ink)]">no throttle</Badge></div>
          <div className="mt-4 grid gap-x-6 sm:grid-cols-2">
            <div><DetailRow label="JetPack" value="6.2.1" /><DetailRow label="Power mode" value="25 W" /><DetailRow label="Uptime" value="2d 07h" /><DetailRow label="Fan" value="38%" /></div>
            <div><DetailRow label="EMC" value="33%" /><DetailRow label="Swap" value="0 MB" /><DetailRow label="NVENC" value="12%" /><DetailRow label="Disk I/O" value="8.4 MB/s" /></div>
          </div>
          <div className="mt-4 rounded-2xl border-2 border-dashed border-[var(--ink)] bg-[var(--paper-deep)] p-4"><div className="flex justify-between text-xs font-bold"><span>Memory pressure</span><span className="metric-value">64%</span></div><Progress value={64} className="mt-3 h-3 border border-[var(--ink)] bg-white [&_[data-slot=progress-indicator]]:bg-[var(--blue)]" /></div>
        </article>
      </section>

      <article className="paper-card overflow-hidden">
        <div className="border-b-2 border-dashed border-[var(--border)] p-5"><p className="text-xs font-bold uppercase tracking-[.14em] text-muted-foreground">Application plane</p><h2 className="mt-1 text-xl font-black">Service matrix</h2></div>
        <div className="grid md:grid-cols-2 xl:grid-cols-4">
          {services.map(([name, state, note, color]) => <div key={name} className="border-b border-dashed border-[var(--border)] p-4 md:border-r xl:[&:nth-child(4n)]:border-r-0 xl:[&:nth-last-child(-n+4)]:border-b-0"><div className="flex items-center justify-between gap-2"><p className="text-sm font-black">{name}</p><span className="size-2.5 shrink-0 rounded-full border border-[var(--ink)]" style={{ backgroundColor: color }} /></div><p className="metric-value mt-2 text-xs font-bold">{state}</p><p className="mt-1 text-[11px] text-muted-foreground">{note}</p></div>)}
        </div>
      </article>
    </div>
  );
}

type TelemetryLane = {
  label: string;
  unit: string;
  min: number;
  max: number;
  color: string;
  points: number[];
};

function TelemetryStack({ lanes, range }: { lanes: TelemetryLane[]; range: string }) {
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);
  const width = 800;
  const left = 92;
  const right = 20;
  const top = 46;
  const laneHeight = 62;
  const laneGap = 24;
  const innerWidth = width - left - right;
  const count = lanes[0]?.points.length ?? 1;
  const height = top + lanes.length * (laneHeight + laneGap) + 28;
  const xFor = (index: number) => left + (index / Math.max(count - 1, 1)) * innerWidth;
  const events: PlotEvent[] = [
    { index: 12, label: "WAVE", color: "var(--coral)" },
    { index: 29, label: "VLM START", color: "var(--blue)" },
    { index: 40, label: "TRACK LOST", color: "#7f6ee7" },
  ];

  function handlePointer(event: React.PointerEvent<SVGSVGElement>) {
    const rect = event.currentTarget.getBoundingClientRect();
    const x = ((event.clientX - rect.left) / rect.width) * width;
    const ratio = Math.min(1, Math.max(0, (x - left) / innerWidth));
    setHoverIndex(Math.round(ratio * (count - 1)));
  }

  return (
    <article className="paper-card overflow-hidden p-4 md:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div><h2 className="text-xl font-black">Synchronized signal stack</h2><p className="text-xs text-muted-foreground">One time cursor across compute, thermal and queue signals</p></div>
        <Badge variant="outline" className="border-[var(--ink)] bg-white">window {range}</Badge>
      </div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="mt-4 w-full min-w-[640px] select-none"
        role="img"
        aria-label="Synchronized live telemetry plots"
        style={{ fontFamily: plotFont }}
        onPointerMove={handlePointer}
        onPointerLeave={() => setHoverIndex(null)}
      >
        {events.map((event) => (
          <g key={event.label}>
            <line x1={xFor(event.index)} x2={xFor(event.index)} y1={top - 10} y2={height - 30} stroke={event.color} strokeWidth="1.5" strokeDasharray="4 5" />
            <text x={xFor(event.index) + 4} y="18" fontSize="9" fontWeight="700" fill={event.color}>{event.label}</text>
          </g>
        ))}
        {lanes.map((lane, laneIndex) => {
          const yTop = top + laneIndex * (laneHeight + laneGap);
          const yFor = (value: number) => yTop + laneHeight - ((value - lane.min) / Math.max(lane.max - lane.min, 0.001)) * laneHeight;
          return (
            <g key={lane.label}>
              <rect x={left} y={yTop} width={innerWidth} height={laneHeight} rx="7" fill="rgba(255,254,249,.56)" stroke="rgba(30,37,34,.2)" strokeDasharray="3 5" />
              <line x1={left} x2={width - right} y1={yTop + laneHeight / 2} y2={yTop + laneHeight / 2} stroke="rgba(30,37,34,.12)" strokeDasharray="3 5" />
              <text x={left - 10} y={yTop + 23} textAnchor="end" fontSize="12" fontWeight="700" fill="var(--ink)">{lane.label}</text>
              <text x={left - 10} y={yTop + 40} textAnchor="end" fontSize="9" fill="#65706a">{lane.min}–{lane.max}{lane.unit}</text>
              <path d={linePath(lane.points, lane.min, lane.max, innerWidth, laneHeight)} transform={`translate(${left} ${yTop})`} fill="none" stroke={lane.color} strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
              {lane.label === "TEMP" && <line x1={left} x2={width - right} y1={yFor(80)} y2={yFor(80)} stroke="var(--coral)" strokeWidth="1.5" strokeDasharray="7 5" />}
              {hoverIndex !== null && <circle cx={xFor(hoverIndex)} cy={yFor(lane.points[hoverIndex] ?? lane.min)} r="4" fill={lane.color} stroke="var(--ink)" strokeWidth="1.4" />}
            </g>
          );
        })}
        {hoverIndex !== null && <line x1={xFor(hoverIndex)} x2={xFor(hoverIndex)} y1={top} y2={height - 30} stroke="var(--ink)" strokeWidth="1.5" strokeDasharray="2 3" />}
        <text x={left} y={height - 4} fontSize="10" fill="#65706a">{range === "LIVE" ? "−48s" : `−${range}`}</text>
        <text x={width - right} y={height - 4} textAnchor="end" fontSize="10" fill="#65706a">now</text>
      </svg>
      <div className="flex flex-wrap gap-x-5 gap-y-2 border-t border-dashed border-[var(--border)] pt-3 text-xs">
        {lanes.map((lane) => {
          const index = hoverIndex ?? lane.points.length - 1;
          return <span key={lane.label}><span className="font-bold" style={{ color: lane.color }}>{lane.label}</span> <b className="metric-value">{lane.points[index]}{lane.unit}</b></span>;
        })}
      </div>
    </article>
  );
}

export function TelemetryPage() {
  const [range, setRange] = useState("LIVE");
  const [streaming, setStreaming] = useState(true);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    if (!streaming) return;
    const timer = window.setInterval(() => setTick((value) => value + 1), 1200);
    return () => window.clearInterval(timer);
  }, [streaming]);

  const lanes = useMemo<TelemetryLane[]>(() => {
    const phase = tick * 0.14 + ["LIVE", "1m", "5m", "30m", "2h"].indexOf(range) * 0.33;
    return [
      { label: "CAM FPS", unit: "", min: 24, max: 34, color: "var(--blue)", points: wave(30, 1.7, 48, phase) },
      { label: "GPU", unit: "%", min: 0, max: 100, color: "var(--lime)", points: wave(59, 13, 48, phase + 0.7) },
      { label: "TEMP", unit: "°C", min: 40, max: 85, color: "var(--coral)", points: wave(57, 3.4, 48, phase + 0.2) },
      { label: "POWER", unit: "W", min: 5, max: 25, color: "var(--yellow)", points: wave(14.8, 2.2, 48, phase + 1.2) },
      { label: "QUEUE", unit: "", min: 0, max: 8, color: "#7f6ee7", points: wave(1.8, 1.5, 48, phase + 1.8).map((value) => Math.max(0, Math.round(value))) },
    ];
  }, [range, tick]);

  return (
    <div className="mx-auto flex w-full max-w-[1580px] flex-col gap-6">
      <PageIntro
        eyebrow="Time-series explorer"
        title="Telemetry, on graph paper"
        description="All plots share event markers and a time cursor. Exact data geometry stays clean; the handwritten character lives in labels, borders and annotations."
        action={<div className="flex items-center gap-3 rounded-xl border-2 border-[var(--ink)] bg-white px-3 py-2 text-xs font-bold"><span className={`status-dot ${streaming ? "" : "!bg-[var(--border)] !shadow-none"}`} />{streaming ? "Streaming" : "Paused"}<Switch checked={streaming} onCheckedChange={setStreaming} aria-label="Toggle simulated telemetry stream" className="data-[state=checked]:bg-[var(--lime)]" /></div>}
      />

      <div className="flex flex-col gap-3 rounded-2xl border-2 border-[var(--ink)] bg-white/80 p-3 sm:flex-row sm:items-center sm:justify-between">
        <Tabs value={range} onValueChange={setRange}>
          <TabsList className="h-auto flex-wrap border border-[var(--ink)] bg-[var(--paper-deep)]">
            {["LIVE", "1m", "5m", "30m", "2h"].map((item) => <TabsTrigger key={item} value={item} className="data-[state=active]:bg-[var(--lime-soft)]">{item}</TabsTrigger>)}
          </TabsList>
        </Tabs>
        <div className="flex flex-wrap items-center gap-2 text-[10px] text-muted-foreground"><Badge variant="outline" className="border-[var(--ink)] bg-white">10 Hz UI</Badge><span>latest sample {streaming ? tick % 2 === 0 ? "now" : "1s ago" : "paused"}</span></div>
      </div>

      <div className="overflow-x-auto pb-1"><TelemetryStack lanes={lanes} range={range} /></div>

      <section className="grid gap-6 xl:grid-cols-[1.2fr_.8fr]">
        <article className="paper-card p-5">
          <p className="text-xs font-bold uppercase tracking-[.14em] text-muted-foreground">Event overlay</p><h2 className="mt-1 text-xl font-black">What changed the signal?</h2>
          <div className="mt-5 grid gap-3 sm:grid-cols-3">
            {[['03:14:08.210','WAVE','gesture 0.94','var(--coral-soft)'],['03:14:24.481','VLM START','queue wait 18 ms','var(--blue-soft)'],['03:14:35.902','TRACK LOST','reacquired 122 ms','#eee9ff']].map(([time,event,note,bg]) => <div key={event} className="rounded-2xl border-2 border-[var(--ink)] p-4" style={{ backgroundColor: bg }}><p className="metric-value text-[10px] text-muted-foreground">{time}</p><p className="mt-2 font-black">{event}</p><p className="mt-1 text-xs text-muted-foreground">{note}</p></div>)}
          </div>
        </article>
        <article className="paper-card p-5">
          <p className="text-xs font-bold uppercase tracking-[.14em] text-muted-foreground">Sampling contract</p><h2 className="mt-1 text-xl font-black">Source cadence</h2>
          <div className="mt-3"><DetailRow label="Reachy full-state" value="10 Hz" note="WebSocket" /><DetailRow label="App pipeline" value="10 Hz" note="aggregated" /><DetailRow label="tegrastats" value="2 Hz" note="system" /><DetailRow label="Network quality" value="1 Hz" note="WebRTC" /></div>
          <p className="doodle-note mt-4 text-xs">↳ store raw samples; downsample only for longer windows.</p>
        </article>
      </section>
    </div>
  );
}

function LatencyBullet({
  stage,
  p50,
  p95,
  p99,
  max = 80,
}: {
  stage: string;
  p50: number;
  p95: number;
  p99: number;
  max?: number;
}) {
  const pct = (value: number) => `${Math.min(100, (value / max) * 100)}%`;
  return (
    <div className="grid gap-2 border-b border-dashed border-[var(--border)] py-4 last:border-0 md:grid-cols-[130px_1fr_190px] md:items-center">
      <p className="text-sm font-black">{stage}</p>
      <div className="relative h-6 rounded-lg border-2 border-[var(--ink)] bg-[var(--paper-deep)]">
        <div className="absolute inset-y-0 left-0 rounded-[5px] bg-[var(--blue-soft)]" style={{ width: pct(p99) }} />
        <div className="absolute inset-y-0 left-0 rounded-[5px] bg-[var(--lime-soft)]" style={{ width: pct(p95) }} />
        <div className="absolute inset-y-[5px] left-0 rounded-r-full bg-[var(--blue)]" style={{ width: pct(p50) }} />
        <span className="absolute right-1 top-0.5 text-[9px] text-muted-foreground">{max} ms</span>
      </div>
      <div className="metric-value flex justify-between gap-3 text-[11px]"><span>p50 <b>{p50}</b></span><span>p95 <b>{p95}</b></span><span>p99 <b>{p99}</b></span></div>
    </div>
  );
}

export function LatencyPage() {
  const reflex = wave(118, 18, 44, 0.4);
  return (
    <div className="mx-auto flex w-full max-w-[1580px] flex-col gap-6">
      <PageIntro eyebrow="Performance plane" title="Fast path stays under budget" description="Percentiles lead; averages are supporting context. The VLM path is shown separately so one slow optional stage cannot hide reflex performance." action={<Button variant="outline" className="rounded-xl border-2 border-[var(--ink)] bg-white"><Download /> Export trace</Button>} />
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricTile label="Reflex end-to-end p50" value="118 ms" detail="SLO 200 ms" icon={Timer} accent="var(--lime)" />
        <MetricTile label="Reflex p95" value="164 ms" detail="36 ms headroom" icon={Activity} />
        <MetricTile label="VLM path p95" value="882 ms" detail="SLO 1.5 s" icon={Sparkles} accent="var(--yellow)" />
        <MetricTile label="VLM bypass" value="93%" detail="events stayed local" icon={RefreshCw} accent="var(--coral)" />
      </section>
      <LinePlot title="Reflex latency over time" subtitle="Capture → perceive → decide → act" unit="ms" min={40} max={220} threshold={200} series={[{ name: "end-to-end", color: "var(--blue)", points: reflex }]} events={[{ index: 25, label: "TRACK LOST", color: "#7f6ee7" }]} />
      <section className="grid gap-6 xl:grid-cols-[1.2fr_.8fr]">
        <article className="paper-card p-5">
          <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-xs font-bold uppercase tracking-[.14em] text-muted-foreground">Stage distribution</p><h2 className="mt-1 text-xl font-black">p50 / p95 / p99</h2></div><div className="flex gap-3 text-[10px]"><span className="rounded bg-[var(--blue)] px-2 py-1 text-white">p50</span><span className="rounded bg-[var(--lime-soft)] px-2 py-1">p95</span><span className="rounded bg-[var(--blue-soft)] px-2 py-1">p99</span></div></div>
          <div className="mt-3"><LatencyBullet stage="Capture" p50={6} p95={9} p99={14} /><LatencyBullet stage="Detector" p50={11} p95={17} p99={25} /><LatencyBullet stage="Tracker" p50={2} p95={4} p99={7} /><LatencyBullet stage="Gesture" p50={18} p95={34} p99={51} /><LatencyBullet stage="Action" p50={22} p95={39} p99={61} /></div>
        </article>
        <div className="grid gap-6">
          <article className="paper-card p-5"><p className="text-xs font-bold uppercase tracking-[.14em] text-muted-foreground">Optional cognition</p><h2 className="mt-1 text-xl font-black">VLM invocation</h2><div className="mt-5 grid grid-cols-3 gap-2 text-center"><div className="rounded-xl border-2 border-[var(--ink)] bg-[var(--blue-soft)] p-3"><p className="metric-value text-xl font-black">410</p><p className="text-[10px]">p50 ms</p></div><div className="rounded-xl border-2 border-[var(--ink)] bg-[var(--lime-soft)] p-3"><p className="metric-value text-xl font-black">820</p><p className="text-[10px]">p95 ms</p></div><div className="rounded-xl border-2 border-[var(--ink)] bg-[var(--coral-soft)] p-3"><p className="metric-value text-xl font-black">1180</p><p className="text-[10px]">p99 ms</p></div></div><p className="doodle-note mt-4 text-xs">↳ only 7% of events asked the VLM.</p></article>
          <article className="paper-card bg-[var(--lime-soft)] p-5"><div className="flex gap-3"><CheckCircle2 className="size-6 shrink-0 text-[var(--lime)]" /><div><p className="font-black">SLOs passing</p><p className="mt-1 text-xs text-muted-foreground">Reflex p95 &lt; 200 ms · VLM p95 &lt; 1.5 s</p></div></div><div className="mt-4 border-t border-dashed border-[var(--ink)] pt-3"><DetailRow label="Trace sample" value="1 / 20" /><DetailRow label="Clock skew" value="0.7 ms" /><DetailRow label="Window" value="5 min" /></div></article>
        </div>
      </section>
    </div>
  );
}

export function NetworkPage() {
  const [reconnects, setReconnects] = useState(0);
  const [connectionNote, setConnectionNote] = useState("connected 2h 07m");
  const rtt = wave(18, 5, 40, 0.5);
  const loss = wave(0.24, 0.15, 40, 1.2).map((value) => Math.max(0.02, value));
  const bitrate = wave(7.8, 1.1, 40, 0.1);

  function reconnect() {
    setReconnects((value) => value + 1);
    setConnectionNote("reconnected just now");
  }

  return (
    <div className="mx-auto flex w-full max-w-[1580px] flex-col gap-6">
      <PageIntro
        eyebrow="Transport plane"
        title="The stream is clean"
        description="WebRTC quality, dashboard freshness and camera-to-screen delay are separated so a healthy robot cannot mask a poor operator connection."
        action={<Button variant="outline" className="rounded-xl border-2 border-[var(--ink)] bg-white" onClick={reconnect}><RefreshCw /> Reconnect stream</Button>}
      />
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricTile label="WebRTC" value="CONNECTED" detail={connectionNote} icon={Wifi} accent="var(--lime)" />
        <MetricTile label="Round-trip time" value="18 ms" detail="p95 27 ms" icon={Radio} />
        <MetricTile label="Packet loss" value="0.2%" detail="warning at 2%" icon={Network} accent="var(--coral)" />
        <MetricTile label="Video bitrate" value="7.8 Mbps" detail="H.264 · 1080p30" icon={Camera} accent="var(--yellow)" />
      </section>
      <section className="grid gap-6 xl:grid-cols-2">
        <LinePlot title="Round-trip time" subtitle="Dashboard ↔ Jetson WebSocket and control ping" unit="ms" min={0} max={80} threshold={60} series={[{ name: "RTT", color: "var(--blue)", points: rtt }]} events={[{ index: 26, label: "ICE CHECK", color: "var(--yellow)" }]} />
        <LinePlot title="Packet loss" subtitle="Inbound media packets" unit="%" min={0} max={3} threshold={2} series={[{ name: "loss", color: "var(--coral)", points: loss }]} />
        <LinePlot title="Video bitrate" subtitle="Encoder output after network adaptation" unit="Mb/s" min={3} max={11} threshold={4} series={[{ name: "bitrate", color: "var(--lime)", points: bitrate }]} />
        <article className="paper-card p-5">
          <div className="flex items-start justify-between gap-3"><div><p className="text-xs font-bold uppercase tracking-[.14em] text-muted-foreground">Media session</p><h2 className="mt-1 text-xl font-black">WebRTC details</h2></div><Badge className="border border-[var(--ink)] bg-[var(--lime-soft)] text-[var(--ink)]">ICE connected</Badge></div>
          <div className="mt-4 grid gap-x-6 sm:grid-cols-2"><div><DetailRow label="Codec" value="H.264" /><DetailRow label="Resolution" value="1920×1080" /><DetailRow label="Rendered FPS" value="30.0" /><DetailRow label="Dropped frames" value="3" /></div><div><DetailRow label="Jitter" value="4.1 ms" /><DetailRow label="Keyframe age" value="1.8 s" /><DetailRow label="Reconnects" value={String(reconnects)} /><DetailRow label="Data channel" value="OPEN" /></div></div>
        </article>
      </section>

      <section className="grid gap-6 xl:grid-cols-[1.25fr_.75fr]">
        <article className="paper-card p-5">
          <p className="text-xs font-bold uppercase tracking-[.14em] text-muted-foreground">Glass-to-glass latency</p><h2 className="mt-1 text-xl font-black">Camera → iOS / web screen</h2>
          <div className="mt-5 overflow-hidden rounded-2xl border-2 border-[var(--ink)] bg-white p-2">
            <div className="flex min-w-[620px] gap-1 text-center text-[10px] font-bold">
              {[
                ["capture", 11, "var(--blue-soft)"], ["encode", 20, "#eee9ff"], ["network", 17, "var(--yellow)"], ["decode", 14, "var(--lime-soft)"], ["render", 10, "var(--coral-soft)"],
              ].map(([name, ms, color]) => <div key={String(name)} className="rounded-xl border border-[var(--ink)] px-2 py-4" style={{ flex: Number(ms), backgroundColor: String(color) }}><p className="uppercase">{name}</p><p className="metric-value mt-1 text-sm font-black">{ms} ms</p></div>)}
            </div>
          </div>
          <div className="mt-3 flex items-center justify-between text-xs"><span>Total median</span><span className="metric-value text-lg font-black">72 ms</span></div>
        </article>
        <article className="paper-card bg-[var(--blue-soft)] p-5"><div className="flex gap-3"><Router className="size-6 shrink-0 text-[var(--blue)]" /><div><p className="font-black">LAN route preferred</p><p className="mt-1 text-xs text-muted-foreground">Direct host candidate selected; relay not in use.</p></div></div><div className="mt-4 border-t border-dashed border-[var(--ink)] pt-3"><DetailRow label="Jetson address" value="local" /><DetailRow label="TURN relay" value="NO" /><DetailRow label="TLS" value="1.3" /><DetailRow label="API sample age" value="84 ms" /></div></article>
      </section>
    </div>
  );
}

type BenchmarkConfig = {
  name: string;
  short: string;
  latency: number;
  energy: number;
  accuracy: number;
  color: string;
};

const benchmarkConfigs: BenchmarkConfig[] = [
  { name: "Periodic VLM", short: "periodic", latency: 780, energy: 12.4, accuracy: 91, color: "var(--yellow)" },
  { name: "VLM every event", short: "every VLM", latency: 1020, energy: 15.8, accuracy: 94, color: "var(--coral)" },
  { name: "Threshold only", short: "threshold", latency: 165, energy: 3.1, accuracy: 82, color: "var(--blue)" },
  { name: "EmbodiedLens", short: "ours", latency: 118, energy: 2.4, accuracy: 93, color: "var(--lime)" },
];

function BenchmarkBars() {
  return (
    <article className="paper-card p-5">
      <div><p className="text-xs font-bold uppercase tracking-[.14em] text-muted-foreground">Configuration comparison</p><h2 className="mt-1 text-xl font-black">Less time, less energy</h2></div>
      <div className="mt-5 grid gap-5">
        {benchmarkConfigs.map((config) => (
          <div key={config.name} className="grid gap-2 md:grid-cols-[130px_1fr_1fr] md:items-center">
            <div><p className="text-sm font-black">{config.name}</p><p className="text-[10px] text-muted-foreground">accuracy {config.accuracy}%</p></div>
            <div><div className="flex justify-between text-[10px]"><span>p50 latency</span><b className="metric-value">{config.latency} ms</b></div><div className="mt-1 h-5 rounded-lg border-2 border-[var(--ink)] bg-[var(--paper-deep)]"><div className="h-full rounded-[5px] border-r border-[var(--ink)]" style={{ width: `${Math.max(5, (config.latency / 1100) * 100)}%`, backgroundColor: config.color }} /></div></div>
            <div><div className="flex justify-between text-[10px]"><span>energy / event</span><b className="metric-value">{config.energy} J</b></div><div className="mt-1 h-5 rounded-lg border-2 border-[var(--ink)] bg-[var(--paper-deep)]"><div className="h-full rounded-[5px] border-r border-[var(--ink)]" style={{ width: `${Math.max(5, (config.energy / 18) * 100)}%`, backgroundColor: config.color }} /></div></div>
          </div>
        ))}
      </div>
      <p className="doodle-note mt-5 text-xs">↳ bars keep their real scales; no decorative wobble in the data.</p>
    </article>
  );
}

function EnergyScatter() {
  const width = 620;
  const height = 310;
  const left = 58;
  const top = 22;
  const innerWidth = 530;
  const innerHeight = 225;
  const xFor = (value: number) => left + (value / 1100) * innerWidth;
  const yFor = (value: number) => top + innerHeight - (value / 18) * innerHeight;
  return (
    <article className="paper-card p-5">
      <p className="text-xs font-bold uppercase tracking-[.14em] text-muted-foreground">Pareto view</p><h2 className="mt-1 text-xl font-black">Energy vs latency</h2>
      <svg viewBox={`0 0 ${width} ${height}`} className="mt-3 w-full" role="img" aria-label="Scatter plot of energy per event versus latency" style={{ fontFamily: plotFont }}>
        {[0, 300, 600, 900, 1100].map((value) => <g key={value}><line x1={xFor(value)} x2={xFor(value)} y1={top} y2={top + innerHeight} stroke="rgba(30,37,34,.13)" strokeDasharray="3 5" /><text x={xFor(value)} y={top + innerHeight + 20} textAnchor="middle" fontSize="10" fill="#65706a">{value}</text></g>)}
        {[0, 6, 12, 18].map((value) => <g key={value}><line x1={left} x2={left + innerWidth} y1={yFor(value)} y2={yFor(value)} stroke="rgba(30,37,34,.13)" strokeDasharray="3 5" /><text x={left - 8} y={yFor(value) + 4} textAnchor="end" fontSize="10" fill="#65706a">{value}</text></g>)}
        <text x={left + innerWidth / 2} y={height - 8} textAnchor="middle" fontSize="11" fontWeight="700">p50 latency (ms) →</text><text x="12" y={top + innerHeight / 2} transform={`rotate(-90 12 ${top + innerHeight / 2})`} textAnchor="middle" fontSize="11" fontWeight="700">energy / event (J)</text>
        <path d={`M${left + 34},${top + innerHeight - 12} l34,-18 M${left + 34},${top + innerHeight - 12} l18,-34`} fill="none" stroke="var(--lime)" strokeWidth="2" strokeLinecap="round" /><text x={left + 72} y={top + innerHeight - 26} fontSize="10" fill="var(--lime)" fontWeight="700">better</text>
        {benchmarkConfigs.map((config) => <g key={config.name}><circle cx={xFor(config.latency)} cy={yFor(config.energy)} r={config.name === "EmbodiedLens" ? 10 : 8} fill={config.color} stroke="var(--ink)" strokeWidth="2" /><text x={xFor(config.latency) + 12} y={yFor(config.energy) - 9} fontSize="10" fontWeight="700">{config.short}</text></g>)}
      </svg>
    </article>
  );
}

function RadarSummary() {
  const axes = ["Response", "Energy", "Accuracy", "Thermal", "Privacy"];
  const ours = [96, 94, 93, 90, 96];
  const baseline = [38, 30, 95, 46, 72];
  const cx = 180;
  const cy = 155;
  const radius = 105;
  const point = (index: number, value: number) => {
    const angle = -Math.PI / 2 + (index / axes.length) * Math.PI * 2;
    const r = (value / 100) * radius;
    return [cx + Math.cos(angle) * r, cy + Math.sin(angle) * r];
  };
  const polygon = (values: number[]) => values.map((value, index) => point(index, value).map((n) => n.toFixed(1)).join(",")).join(" ");
  return (
    <article className="paper-card p-5">
      <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-xs font-bold uppercase tracking-[.14em] text-muted-foreground">Normalized summary</p><h2 className="mt-1 text-xl font-black">Radar · higher is better</h2></div><Badge variant="outline" className="border-[var(--ink)] bg-white">0–100 normalized</Badge></div>
      <div className="mt-3 grid items-center gap-4 md:grid-cols-[370px_1fr]">
        <svg viewBox="0 0 370 315" className="mx-auto w-full max-w-[390px]" role="img" aria-label="Normalized radar comparison, higher is better" style={{ fontFamily: plotFont }}>
          {[25, 50, 75, 100].map((level) => <polygon key={level} points={polygon(axes.map(() => level))} fill={level === 100 ? "rgba(40,126,231,.035)" : "none"} stroke="rgba(30,37,34,.2)" strokeDasharray="3 4" />)}
          {axes.map((axis, index) => { const outer = point(index, 100); const label = point(index, 120); return <g key={axis}><line x1={cx} y1={cy} x2={outer[0]} y2={outer[1]} stroke="rgba(30,37,34,.18)" /><text x={label[0]} y={label[1]} textAnchor="middle" dominantBaseline="middle" fontSize="10" fontWeight="700">{axis}</text></g>; })}
          <polygon points={polygon(baseline)} fill="rgba(242,108,87,.12)" stroke="var(--coral)" strokeWidth="2" strokeDasharray="6 4" />
          <polygon points={polygon(ours)} fill="rgba(131,201,46,.2)" stroke="var(--lime)" strokeWidth="3" />
          {ours.map((value, index) => { const [x, y] = point(index, value); return <circle key={axes[index]} cx={x} cy={y} r="3.5" fill="var(--lime)" stroke="var(--ink)" />; })}
        </svg>
        <div>
          <div className="flex flex-wrap gap-3 text-xs font-bold"><span className="flex items-center gap-1.5"><span className="size-3 rounded border border-[var(--ink)] bg-[var(--lime)]" />EmbodiedLens</span><span className="flex items-center gap-1.5"><span className="size-3 rounded border border-[var(--ink)] bg-[var(--coral)]" />VLM every event</span></div>
          <p className="mt-4 text-xs text-muted-foreground">Radar is reserved for this normalized multi-objective comparison—not live health. The exact scores remain visible below.</p>
          <div className="mt-4"><DetailRow label="Response" value="96 / 38" /><DetailRow label="Energy efficiency" value="94 / 30" /><DetailRow label="Accuracy" value="93 / 95" /><DetailRow label="Thermal headroom" value="90 / 46" /><DetailRow label="Local privacy" value="96 / 72" /></div>
        </div>
      </div>
    </article>
  );
}

export function BenchmarksPage() {
  const [queued, setQueued] = useState(false);
  return (
    <div className="mx-auto flex w-full max-w-[1580px] flex-col gap-6">
      <PageIntro eyebrow="Experiment lab" title="Compare the architecture, not just FPS" description="Latency, energy and task accuracy sit together. All values are illustrative mock data until a Jetson benchmark adapter writes real experiment runs." action={<Button className="rounded-xl border-2 border-[var(--ink)] bg-[var(--ink)]" onClick={() => setQueued(true)} disabled={queued}><Play /> {queued ? "Run queued" : "Run benchmark"}</Button>} />
      {queued && <div className="rounded-xl border-2 border-[var(--ink)] bg-[var(--blue-soft)] px-4 py-3 text-sm font-bold"><Activity className="mr-2 inline size-4 text-[var(--blue)]" />Simulated run queued · benchmark worker would stream progress here.</div>}
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"><MetricTile label="Best reflex p50" value="118 ms" detail="EmbodiedLens" icon={Timer} accent="var(--lime)" /><MetricTile label="Energy / event" value="2.4 J" detail="81% below periodic VLM" icon={Zap} accent="var(--yellow)" /><MetricTile label="Task accuracy" value="93%" detail="−1 point vs every VLM" icon={Gauge} /><MetricTile label="Thermal peak" value="59°C" detail="21°C headroom" icon={Thermometer} accent="var(--coral)" /></section>
      <BenchmarkBars />
      <section className="grid gap-6 xl:grid-cols-2"><EnergyScatter /><article className="paper-card p-5"><p className="text-xs font-bold uppercase tracking-[.14em] text-muted-foreground">Run metadata</p><h2 className="mt-1 text-xl font-black">Reproducibility card</h2><div className="mt-4 grid gap-x-6 sm:grid-cols-2"><div><DetailRow label="Dataset" value="EL-demo-v2" /><DetailRow label="Scenes" value="120" /><DetailRow label="Warm-up" value="30 s" /><DetailRow label="Trials" value="5×" /></div><div><DetailRow label="JetPack" value="6.2.1" /><DetailRow label="Power mode" value="25 W" /><DetailRow label="Resolution" value="1080p" /><DetailRow label="Seed" value="41" /></div></div><Button variant="outline" className="mt-5 rounded-xl border-2 border-[var(--ink)] bg-white"><Download /> Export results CSV</Button></article></section>
      <RadarSummary />
    </div>
  );
}
