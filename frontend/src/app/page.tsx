'use client';
import { useEffect, useState, useCallback, useRef } from 'react';

// Interfaces
interface ActionOutcome { count: number; successes: number; }
interface PaymentMethodOutcome { total_revenue: number; recovered_revenue: number; total_count: number; recovered_count: number; recovery_rate_percent: number; }
interface ExceptionItem { transaction_id: string; action: string; detail: string; }
interface Metrics {
  revenue_recovered: number; recovery_rate_percent: number; naive_revenue_recovered: number;
  naive_recovery_rate_percent: number; customer_friction_score: number; total_revenue_at_risk: number;
  outcomes_by_action: Record<string, ActionOutcome>; outcomes_by_payment_method: Record<string, PaymentMethodOutcome>;
  exceptions_list: ExceptionItem[]; exceptions_count: number;
}
interface BatchStatus { status: string; total_records: number; processed_records: number; batch_id?: string; recovered_count?: number; }
interface Simulation { revenue_recovered: number; customer_friction_score: number; }
interface ActivityEntry { time: string; txn: string; reason: string; conf: number; action: string; status: string; amount: number; }
interface HeatmapCell { payment_method: string; failure_reason: string; total: number; recovered: number; recovery_rate: number; }
interface HeatmapData { methods: string[]; reasons: string[]; cells: HeatmapCell[]; }

export default function Dashboard() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [status, setStatus] = useState<BatchStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [maxRetries, setMaxRetries] = useState(3);
  const [cooldownHours, setCooldownHours] = useState(24);
  const [particles, setParticles] = useState<{id: number}[]>([]);
  const [simulation, setSimulation] = useState<Simulation | null>(null);
  const [isLiveMode, setIsLiveMode] = useState(false);
  const [activityLog, setActivityLog] = useState<ActivityEntry[]>([]);
  const [heatmap, setHeatmap] = useState<HeatmapData | null>(null);
  const logRef = useRef<HTMLDivElement>(null);

  const fetchDashboardData = async () => {
    try {
      const bRes = await fetch("http://127.0.0.1:8000/batches");
      if (!bRes.ok) return;
      const bData = await bRes.json();
      const batchList = bData.batches || [];
      if (batchList.length > 0) {
        const currentBatch = batchList[0].batch_id;
        const [sRes, mRes, hRes] = await Promise.all([
          fetch(`http://127.0.0.1:8000/batch/${currentBatch}/status`),
          fetch(`http://127.0.0.1:8000/batch/${currentBatch}/metrics`),
          fetch(`http://127.0.0.1:8000/batch/${currentBatch}/heatmap`)
        ]);
        if (sRes.ok) {
          const s = await sRes.json();
          setStatus(s);
          if (s.batch_id?.startsWith('live_') && s.status === 'running') setIsLiveMode(true);
        }
        if (mRes.ok) setMetrics(await mRes.json());
        if (hRes.ok) setHeatmap(await hRes.json());
      }
    } catch (e) { console.error(e); } finally { setLoading(false); }
  };

  const runSimulation = useCallback(async (retries: number, cooldown: number) => {
    try {
      const res = await fetch(`http://127.0.0.1:8000/batch/simulate?max_retries=${retries}&cooldown_hours=${cooldown}`);
      if (res.ok) setSimulation(await res.json());
    } catch(e) {}
  }, []);

  useEffect(() => { fetchDashboardData(); }, []);
  useEffect(() => { runSimulation(maxRetries, cooldownHours); }, [maxRetries, cooldownHours, runSimulation]);

  // Auto-scroll activity log
  useEffect(() => {
    if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight;
  }, [activityLog]);

  useEffect(() => {
    let ws: WebSocket;
    let liveInterval: ReturnType<typeof setInterval>;
    if (status && status.status === 'running') {
      try {
        ws = new WebSocket(`ws://127.0.0.1:8000/ws/batch/${status.batch_id}`);
        ws.onmessage = (e) => {
          const msg = JSON.parse(e.data);
          if (msg.type === "progress") {
            const pid = Date.now() + Math.random();
            setParticles(p => [...p.slice(-20), { id: pid }]);
            setTimeout(() => setParticles(p => p.filter(x => x.id !== pid)), 1500);
            setStatus(prev => prev ? { ...prev, processed_records: msg.processed, recovered_count: msg.recovered_count ?? prev.recovered_count } : prev);
            if (msg.recovered_revenue !== undefined && msg.total_revenue > 0) {
              setMetrics(prev => prev ? {
                ...prev, revenue_recovered: msg.recovered_revenue,
                recovery_rate_percent: msg.total_revenue > 0 ? Number(((msg.recovered_revenue / msg.total_revenue) * 100).toFixed(2)) : 0.0
              } : prev);
            }
            // Push to activity log
            const now = new Date();
            const timeStr = now.toLocaleTimeString('en-IN', { hour12: false });
            setActivityLog(prev => [...prev.slice(-100), {
              time: timeStr,
              txn: msg.transaction_id || '',
              reason: msg.failure_reason || '',
              conf: msg.confidence || 0,
              action: msg.action || '',
              status: msg.status || '',
              amount: msg.amount || 0,
            }]);
          } else if (msg.type === "completed") {
            setIsLiveMode(false);
            fetchDashboardData(); ws.close();
          }
        };
      } catch {}
      if (isLiveMode) {
        liveInterval = setInterval(fetchDashboardData, 3000);
      }
    }
    return () => {
      if (ws) ws.close();
      if (liveInterval) clearInterval(liveInterval);
    };
  }, [status?.status, status?.batch_id, isLiveMode]);

  const handleRunBatch = async () => {
    setRunning(true);
    setActivityLog([]);
    try {
      await fetch(`http://127.0.0.1:8000/batch/run?count=200&max_retries=${maxRetries}&cooldown_hours=${cooldownHours}`, { method: 'POST' });
      setTimeout(fetchDashboardData, 500);
    } catch (e) { console.error(e); } finally { setRunning(false); }
  };

  const toggleLiveMode = async () => {
    if (isLiveMode && status?.batch_id) {
      await fetch(`http://127.0.0.1:8000/webhook/live-stop?batch_id=${status.batch_id}`, { method: 'POST' });
      setIsLiveMode(false);
      setTimeout(fetchDashboardData, 500);
    } else {
      setActivityLog([]);
      const res = await fetch(`http://127.0.0.1:8000/webhook/live-start?max_retries=${maxRetries}&cooldown_hours=${cooldownHours}`, { method: 'POST' });
      if (res.ok) {
        setIsLiveMode(true);
        setTimeout(fetchDashboardData, 500);
      }
    }
  };

  const handleExportCSV = () => {
    if (status?.batch_id) {
      window.open(`http://127.0.0.1:8000/batch/${status.batch_id}/export`, '_blank');
    }
  };

  if (loading) return <div className="text-foreground p-4 font-mono">LOADING TERMINAL...</div>;

  const detected = status ? status.total_records : 0;
  const processed = status ? status.processed_records : 0;
  const recoveredCount = status?.recovered_count ?? 0;
  let executedCount = 0;
  if (metrics && metrics.outcomes_by_action) {
    Object.entries(metrics.outcomes_by_action).forEach(([action, a]) => {
      if (action !== 'no_action') executedCount += a.count;
    });
  }

  return (
    <div className="font-mono text-sm tracking-tight space-y-4 pb-12">
      {/* Header & Simulation Control Panel */}
      <div className="bg-surface border border-surface2 p-4 flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
        <div>
          <h1 className="text-xl font-bold uppercase tracking-widest text-foreground flex items-center gap-2">
            Recovery Terminal
            {isLiveMode && <span className="flex items-center text-red-500 text-xs ml-2 border border-red-500/30 bg-red-500/10 px-2 py-0.5"><span className="animate-pulse mr-1">●</span> LIVE</span>}
          </h1>
          <div className="text-xs text-foreground/50 mt-1 uppercase">Status: <span className={status?.status === 'running' ? 'text-accent-400 animate-pulse' : 'text-teal-400'}>{status?.status || 'IDLE'}</span></div>
        </div>
        
        <div className="flex flex-col md:flex-row items-center gap-4 bg-background border border-surface2 p-2 w-full md:w-auto">
          <div className="flex flex-col gap-2 min-w-[200px]">
            <div className="flex justify-between items-center text-xs">
              <span className="text-foreground/70 uppercase">Max Retries</span>
              <span className="text-accent-400 font-bold">{maxRetries}</span>
            </div>
            <input type="range" min="1" max="5" value={maxRetries} onChange={e => setMaxRetries(Number(e.target.value))} className="accent-accent-500 w-full" />
            
            <div className="flex justify-between items-center text-xs mt-1">
              <span className="text-foreground/70 uppercase">Cooldown (H)</span>
              <span className="text-accent-400 font-bold">{cooldownHours}</span>
            </div>
            <input type="range" min="0" max="48" step="12" value={cooldownHours} onChange={e => setCooldownHours(Number(e.target.value))} className="accent-accent-500 w-full" />
          </div>

          <div className="h-12 w-px bg-surface2 hidden md:block"></div>

          <div className="flex flex-col gap-1 min-w-[150px] text-right">
            <div className="text-[10px] text-foreground/50 uppercase">Live Simulation Projection</div>
            <div className="flex justify-between">
              <span className="text-xs">Proj. Rev:</span>
              <span className="text-teal-400 font-bold">Rs.{simulation ? simulation.revenue_recovered.toLocaleString() : '...'}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-xs">Proj. Fric:</span>
              <span className="text-red-500 font-bold">{simulation ? simulation.customer_friction_score.toLocaleString() : '...'}</span>
            </div>
          </div>

          <button 
            onClick={toggleLiveMode}
            className={`font-bold text-xs px-4 py-3 transition uppercase ${isLiveMode ? 'bg-red-500 hover:bg-red-600 text-white shadow-[0_0_15px_rgba(239,68,68,0.5)]' : 'bg-emerald-500 hover:bg-emerald-400 text-black shadow-[0_0_15px_rgba(16,185,129,0.3)]'} ml-2`}
          >
            {isLiveMode ? '🛑 STOP LIVE' : '⚡ LIVE MODE'}
          </button>

          <button 
            onClick={handleRunBatch}
            disabled={running || Boolean(status && status.status === 'running') || isLiveMode}
            className="bg-accent-600 hover:bg-accent-500 text-black uppercase font-bold text-xs px-6 py-3 transition disabled:opacity-50 ml-2"
          >
            EXEC
          </button>

          {status?.batch_id && (
            <button 
              onClick={handleExportCSV}
              className="bg-surface2 hover:bg-surface2/80 text-foreground uppercase font-bold text-xs px-4 py-3 transition ml-2 border border-surface2"
            >
              📥 CSV
            </button>
          )}
        </div>
      </div>

      {!metrics ? (
        <div className="p-4 border border-surface2 text-foreground/50 text-center uppercase">Awaiting Data</div>
      ) : (
        <>
          {/* Main Ticker Board */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-px bg-surface2 border border-surface2">
            <div className="bg-surface p-4 flex flex-col justify-center">
              <span className="text-xs uppercase text-foreground/50">Revenue Recovered</span>
              <span className="text-3xl font-bold text-teal-400 mt-1">Rs.{metrics.revenue_recovered.toLocaleString()}</span>
            </div>
            <div className="bg-surface p-4 flex flex-col justify-center">
              <span className="text-xs uppercase text-foreground/50">Recovery Rate (vs {metrics.naive_recovery_rate_percent}% Naive)</span>
              <span className="text-3xl font-bold text-foreground mt-1">{metrics.recovery_rate_percent}%</span>
            </div>
            <div className="bg-surface p-4 flex flex-col justify-center">
              <span className="text-xs uppercase text-foreground/50">Friction Score</span>
              <span className="text-3xl font-bold text-red-500 mt-1">{metrics.customer_friction_score.toLocaleString()}</span>
            </div>
            <div className="bg-surface p-4 flex flex-col justify-center">
              <span className="text-xs uppercase text-foreground/50">Exceptions</span>
              <span className="text-3xl font-bold text-amber-500 mt-1">{metrics.exceptions_count}</span>
            </div>
          </div>

          {/* Pipeline & Segmentation */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <div className="lg:col-span-2 bg-surface border border-surface2 p-4">
              <h3 className="text-xs font-bold uppercase text-foreground/50 mb-6 tracking-widest border-b border-surface2 pb-2">Flow</h3>
              <div className="flex justify-between items-center relative py-4">
                <div className="absolute top-1/2 left-4 right-4 h-px bg-surface2 -translate-y-1/2 z-0">
                   {particles.map(p => <div key={p.id} className="particle"></div>)}
                </div>
                <FlowStep title="DETECT" val={detected} />
                <FlowStep title="DIAGNOSE" val={processed} />
                <FlowStep title="DECIDE" val={processed} />
                <FlowStep title="EXEC" val={executedCount || processed} />
                <FlowStep title="RECOVER" val={recoveredCount} highlight />
              </div>
            </div>

            <div className="bg-surface border border-surface2 p-4">
              <h3 className="text-xs font-bold uppercase text-foreground/50 mb-3 tracking-widest border-b border-surface2 pb-2">Segment [Rails]</h3>
              <div className="space-y-1">
                {metrics.outcomes_by_payment_method && Object.keys(metrics.outcomes_by_payment_method).map(m => (
                  <div key={m} className="flex justify-between items-center text-xs py-1 border-b border-surface2/50 last:border-0">
                    <span className="uppercase text-foreground/80">{m.replace('_', ' ')}</span>
                    <div className="text-right">
                      <span className="text-teal-400 font-bold">{metrics.outcomes_by_payment_method[m].recovery_rate_percent}%</span>
                      <span className="text-foreground/40 ml-2">Rs.{metrics.outcomes_by_payment_method[m].recovered_revenue.toLocaleString()}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* AI Activity Log */}
          <div className="bg-[#0a0a0a] border border-surface2 p-4">
            <div className="flex justify-between items-center mb-3">
              <h3 className="text-xs font-bold uppercase text-foreground/50 tracking-widest">AI Agent Activity Log</h3>
              <span className="text-[10px] text-foreground/30">{activityLog.length} events</span>
            </div>
            <div ref={logRef} className="h-40 overflow-y-auto font-mono text-[11px] leading-relaxed space-y-0.5 scrollbar-thin">
              {activityLog.length === 0 ? (
                <div className="text-foreground/20 text-center py-8 uppercase">Run a batch or start live mode to see AI decisions stream here...</div>
              ) : (
                activityLog.map((entry, i) => (
                  <div key={i} className="flex gap-2 items-baseline hover:bg-surface2/20 px-1 transition-colors">
                    <span className="text-foreground/30 shrink-0">[{entry.time}]</span>
                    <span className="text-blue-400 shrink-0">{entry.txn.slice(0, 12)}</span>
                    <span className="text-foreground/40">→</span>
                    <span className="text-purple-400">DIAG:</span>
                    <span className="text-foreground/70">{entry.reason.replace('_', ' ')}</span>
                    <span className="text-foreground/30">({Math.round(entry.conf * 100)}%)</span>
                    <span className="text-foreground/40">→</span>
                    <span className="text-amber-400">ACT:</span>
                    <span className="text-foreground/70">{entry.action.replace('_', ' ')}</span>
                    <span className="text-foreground/40">→</span>
                    <span className={entry.status === 'success' ? 'text-teal-400' : entry.status === 'failed' ? 'text-red-400' : 'text-foreground/50'}>
                      {entry.status === 'success' ? '✓' : entry.status === 'failed' ? '✗' : '⋯'} {entry.status}
                    </span>
                    <span className="text-foreground/20 ml-auto shrink-0">Rs.{entry.amount.toLocaleString()}</span>
                  </div>
                ))
              )}
            </div>
          </div>

          {/* Heatmap & Tables Row */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            {/* Recovery Heatmap */}
            <div className="lg:col-span-1 bg-surface border border-surface2 p-4">
              <h3 className="text-xs font-bold uppercase text-foreground/50 mb-3 tracking-widest border-b border-surface2 pb-2">Recovery Heatmap</h3>
              {heatmap && heatmap.reasons.length > 0 ? (
                <div className="overflow-auto">
                  <table className="w-full text-[10px]">
                    <thead>
                      <tr>
                        <th className="text-left p-1 text-foreground/40"></th>
                        {heatmap.methods.map(m => (
                          <th key={m} className="p-1 text-foreground/50 text-center uppercase whitespace-nowrap">{m.replace('_', ' ').slice(0, 8)}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {heatmap.reasons.map(reason => (
                        <tr key={reason}>
                          <td className="p-1 text-foreground/60 uppercase whitespace-nowrap">{reason.replace('_', ' ').slice(0, 14)}</td>
                          {heatmap.methods.map(method => {
                            const cell = heatmap.cells.find(c => c.payment_method === method && c.failure_reason === reason);
                            const rate = cell?.recovery_rate ?? -1;
                            const bg = rate < 0 ? 'bg-surface2/20' : rate >= 50 ? 'bg-teal-500/30' : rate >= 20 ? 'bg-amber-500/30' : 'bg-red-500/30';
                            return (
                              <td key={method} className={`p-1 text-center font-bold ${bg}`}>
                                {rate < 0 ? '—' : `${rate}%`}
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="text-foreground/30 text-center py-4 text-xs">No heatmap data yet</div>
              )}
            </div>

            {/* Action Distribution */}
            <div className="bg-surface border border-surface2 p-4">
              <h3 className="text-xs font-bold uppercase text-foreground/50 mb-3 tracking-widest border-b border-surface2 pb-2">Action Distribution</h3>
              <div className="space-y-1">
                {Object.keys(metrics.outcomes_by_action).map(a => (
                  <div key={a} className="flex justify-between text-xs py-1 border-b border-surface2/50 last:border-0">
                    <span className="uppercase">{a.replace('_', ' ')}</span>
                    <span className="text-teal-400">{metrics.outcomes_by_action[a].successes} <span className="text-foreground/40">/ {metrics.outcomes_by_action[a].count}</span></span>
                  </div>
                ))}
              </div>
            </div>

            {/* Exceptions Queue */}
            <div className="bg-surface border border-surface2 p-4">
              <h3 className="text-xs font-bold uppercase text-foreground/50 mb-3 tracking-widest border-b border-surface2 pb-2">Exceptions Queue</h3>
              <div className="h-48 overflow-y-auto pr-2 space-y-2">
                {metrics.exceptions_list.map((ex, i) => (
                  <div key={i} className="flex flex-col text-xs bg-background p-2 border-l-2 border-red-500">
                    <div className="flex justify-between">
                      <span className="font-bold">{ex.transaction_id}</span>
                      <span className="text-red-500 uppercase">{ex.action}</span>
                    </div>
                    <span className="text-foreground/60 truncate mt-1">{ex.detail}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function FlowStep({ title, val, highlight }: { title: string, val: number, highlight?: boolean }) {
  return (
    <div className="z-10 flex flex-col items-center bg-surface px-2">
      <div className={`text-2xl font-bold ${highlight ? 'text-teal-400 drop-shadow-[0_0_8px_rgba(45,212,191,0.5)]' : 'text-foreground'}`}>{val}</div>
      <div className="text-[10px] uppercase text-foreground/50 mt-1">{title}</div>
    </div>
  );
}
