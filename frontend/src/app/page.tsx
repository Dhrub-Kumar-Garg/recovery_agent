'use client';
import { useEffect, useState, useCallback } from 'react';

// Interfaces...
interface ActionOutcome { count: number; successes: number; }
interface PaymentMethodOutcome { total_revenue: number; recovered_revenue: number; total_count: number; recovered_count: number; recovery_rate_percent: number; }
interface ExceptionItem { transaction_id: string; action: string; detail: string; }
interface Metrics {
  revenue_recovered: number; recovery_rate_percent: number; naive_revenue_recovered: number;
  naive_recovery_rate_percent: number; customer_friction_score: number; total_revenue_at_risk: number;
  outcomes_by_action: Record<string, ActionOutcome>; outcomes_by_payment_method: Record<string, PaymentMethodOutcome>;
  exceptions_list: ExceptionItem[];
}
interface BatchStatus { status: string; total_records: number; processed_records: number; batch_id?: string; }
interface Simulation { revenue_recovered: number; customer_friction_score: number; }

export default function Dashboard() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [status, setStatus] = useState<BatchStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [maxRetries, setMaxRetries] = useState(3);
  const [cooldownHours, setCooldownHours] = useState(24);
  const [particles, setParticles] = useState<{id: number}[]>([]);
  const [simulation, setSimulation] = useState<Simulation | null>(null);

  const fetchDashboardData = async () => {
    try {
      const bRes = await fetch("http://127.0.0.1:8000/batches");
      if (!bRes.ok) return;
      const bData = await bRes.json();
      const batchList = bData.batches || [];
      if (batchList.length > 0) {
        const currentBatch = batchList[0].batch_id;
        const [sRes, mRes] = await Promise.all([
          fetch(`http://127.0.0.1:8000/batch/${currentBatch}/status`),
          fetch(`http://127.0.0.1:8000/batch/${currentBatch}/metrics`)
        ]);
        if (sRes.ok) setStatus(await sRes.json());
        if (mRes.ok) setMetrics(await mRes.json());
      }
    } catch (e) { console.error(e); } finally { setLoading(false); }
  };

  const runSimulation = useCallback(async (retries: number, cooldown: number) => {
    try {
      const res = await fetch(`http://127.0.0.1:8000/batch/simulate?max_retries=${retries}&cooldown_hours=${cooldown}`);
      if (res.ok) {
        const data = await res.json();
        setSimulation(data);
      }
    } catch(e) {}
  }, []);

  useEffect(() => { fetchDashboardData(); }, []);
  useEffect(() => { runSimulation(maxRetries, cooldownHours); }, [maxRetries, cooldownHours, runSimulation]);

  useEffect(() => {
    let ws: WebSocket;
    if (status && status.status === 'running') {
      try {
        ws = new WebSocket(`ws://127.0.0.1:8000/ws/batch/${status.batch_id}`);
        ws.onmessage = (e) => {
          const msg = JSON.parse(e.data);
          if (msg.type === "progress") {
            const pid = Date.now() + Math.random();
            setParticles(p => [...p.slice(-20), { id: pid }]);
            setTimeout(() => setParticles(p => p.filter(x => x.id !== pid)), 1500);
            setStatus(prev => prev ? { ...prev, processed_records: msg.processed } : prev);
            if (msg.recovered_revenue !== undefined) {
              setMetrics(prev => prev ? {
                ...prev, revenue_recovered: msg.recovered_revenue,
                recovery_rate_percent: msg.total_revenue > 0 ? Number(((msg.recovered_revenue / msg.total_revenue) * 100).toFixed(2)) : 0.0
              } : prev);
            }
          } else if (msg.type === "completed") {
            fetchDashboardData(); ws.close();
          }
        };
      } catch {}
    }
    return () => { if (ws) ws.close(); };
  }, [status?.status, status?.batch_id]);

  const handleRunBatch = async () => {
    setRunning(true);
    try {
      await fetch(`http://127.0.0.1:8000/batch/run?count=200&max_retries=${maxRetries}&cooldown_hours=${cooldownHours}`, { method: 'POST' });
      setTimeout(fetchDashboardData, 500);
    } catch (e) { console.error(e); } finally { setRunning(false); }
  };

  if (loading) return <div className="text-foreground p-4 font-mono">LOADING TERMINAL...</div>;

  const detected = status ? status.total_records : 0;
  const processed = status ? status.processed_records : 0;
  let recoveredCount = 0;
  if (metrics && metrics.outcomes_by_action) {
     Object.values(metrics.outcomes_by_action).forEach((a) => { recoveredCount += a.successes });
  }

  return (
    <div className="font-mono text-sm tracking-tight space-y-4 pb-12">
      {/* Header & Simulation Control Panel */}
      <div className="bg-surface border border-surface2 p-4 flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
        <div>
          <h1 className="text-xl font-bold uppercase tracking-widest text-foreground">Recovery Terminal</h1>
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
              <span className="text-teal-400 font-bold">₹{simulation ? simulation.revenue_recovered.toLocaleString() : '...'}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-xs">Proj. Fric:</span>
              <span className="text-red-500 font-bold">{simulation ? simulation.customer_friction_score.toLocaleString() : '...'}</span>
            </div>
          </div>

          <button 
            onClick={handleRunBatch}
            disabled={running || Boolean(status && status.status === 'running')}
            className="bg-accent-600 hover:bg-accent-500 text-black uppercase font-bold text-xs px-6 py-3 transition disabled:opacity-50 ml-2"
          >
            EXEC
          </button>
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
              <span className="text-3xl font-bold text-teal-400 mt-1">₹{metrics.revenue_recovered.toLocaleString()}</span>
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
                <FlowStep title="EXEC" val={processed} />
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
                      <span className="text-foreground/40 ml-2">₹{metrics.outcomes_by_payment_method[m].recovered_revenue.toLocaleString()}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Tables */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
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
