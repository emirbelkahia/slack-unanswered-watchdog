import { createFileRoute } from "@tanstack/react-router";
import { useCallback, useEffect, useRef, useState } from "react";

import { env } from "../env";

type PendingReply = {
  channel_id: string;
  channel_name: string;
  sender: string;
  message_ts: string;
  permalink: string;
  snippet: string;
  age_minutes: number;
  urgency: "critical" | "high" | "medium" | "low";
  reason: string;
};

type Report = {
  generated_at: string;
  total_pending: number;
  items: PendingReply[];
  digest: string;
};

const URGENCY_STYLE: Record<PendingReply["urgency"], string> = {
  critical: "bg-red-100 text-red-800",
  high: "bg-orange-100 text-orange-800",
  medium: "bg-yellow-100 text-yellow-800",
  low: "bg-gray-100 text-gray-700",
};

function formatAge(minutes: number): string {
  if (minutes < 60) return `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  if (hours < 48) return `${hours} h`;
  return `${Math.floor(hours / 24)} j`;
}

const apiBase = env.VITE_API_URL.replace(/\/+$/u, "");

export const Route = createFileRoute("/")({
  component: SweepPage,
});

function SweepPage() {
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const poll = useCallback(async (sessionId: string, turnId: string) => {
    try {
      const res = await fetch(`${apiBase}/api/v1/sweep/${sessionId}/${turnId}`);
      if (!res.ok) { const body = await res.json().catch(() => null); throw new Error(body?.detail ?? `HTTP ${res.status}`); }
      const data = await res.json();
      if (data.status === "completed") {
        setReport(data.report);
        setRunning(false);
        return;
      }
      if (data.status === "failed") {
        setError(data.error ?? "Le sweep a échoué");
        setRunning(false);
        return;
      }
      timer.current = setTimeout(() => void poll(sessionId, turnId), 5000);
    } catch (e) {
      setError(String(e));
      setRunning(false);
    }
  }, []);

  useEffect(() => () => {
    if (timer.current) clearTimeout(timer.current);
  }, []);

  const startSweep = async () => {
    setRunning(true);
    setError(null);
    setReport(null);
    try {
      const res = await fetch(`${apiBase}/api/v1/sweep`, { method: "POST" });
      if (!res.ok) { const body = await res.json().catch(() => null); throw new Error(body?.detail ?? `HTTP ${res.status}`); }
      const data = await res.json();
      await poll(data.session_id, data.turn_id);
    } catch (e) {
      setError(String(e));
      setRunning(false);
    }
  };

  return (
    <main className="mx-auto flex min-h-full max-w-5xl flex-col gap-4 p-8">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Slack Unanswered Watchdog</h1>
        <button
          type="button"
          onClick={startSweep}
          disabled={running}
          className="rounded bg-black px-4 py-2 text-white disabled:opacity-50"
        >
          {running ? "Sweep en cours…" : "Sweep my unanswered Slack"}
        </button>
      </header>

      {error && <p className="text-sm text-red-600">{error}</p>}

      {report && (
        <>
          <p className="text-sm text-gray-600">
            {report.total_pending} message(s) en attente — sweep du {report.generated_at}. Un digest a
            aussi été posté dans votre DM Slack.
          </p>
          <table className="w-full border-collapse text-sm">
            <thead>
              <tr className="border-b text-left">
                <th className="p-2">Urgence</th>
                <th className="p-2">Expéditeur</th>
                <th className="p-2">Canal</th>
                <th className="p-2">Âge</th>
                <th className="p-2">Message</th>
                <th className="p-2">Pourquoi</th>
                <th className="p-2">Lien</th>
              </tr>
            </thead>
            <tbody>
              {report.items.map((item) => (
                <tr key={`${item.channel_id}-${item.message_ts}`} className="border-b align-top">
                  <td className="p-2">
                    <span className={`rounded px-2 py-1 text-xs font-medium ${URGENCY_STYLE[item.urgency]}`}>
                      {item.urgency}
                    </span>
                  </td>
                  <td className="p-2">{item.sender}</td>
                  <td className="p-2">{item.channel_name}</td>
                  <td className="p-2 whitespace-nowrap">{formatAge(item.age_minutes)}</td>
                  <td className="p-2 max-w-xs">{item.snippet}</td>
                  <td className="p-2 max-w-xs text-gray-600">{item.reason}</td>
                  <td className="p-2">
                    <a className="text-blue-600 underline" href={item.permalink} target="_blank" rel="noreferrer">
                      ouvrir
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </main>
  );
}
