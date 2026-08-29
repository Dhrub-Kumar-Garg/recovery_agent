'use client';
import { useEffect, useState } from 'react';

interface ActionOutcome {
  count: number;
  successes: number;
}

interface PaymentMethodOutcome {
  total_revenue: number;
  recovered_revenue: number;
  total_count: number;
  recovered_count: number;
  recovery_rate_percent: number;
}

interface ExceptionItem {
  transaction_id: string;
  action: string;
  detail: string;
}

interface Metrics {
  revenue_recovered: number;
  recovery_rate_percent: number;
  naive_revenue_recovered: number;
  naive_recovery_rate_percent: number;
  customer_friction_score: number;
  total_revenue_at_risk: number;
  outcomes_by_action: Record<string, ActionOutcome>;
  outcomes_by_payment_method: Record<string, PaymentMethodOutcome>;
  exceptions_list: ExceptionItem[];
}

interface BatchStatus {
  status: string;
  total_records: number;
  processed_records: number;
  batch_id?: string;
}

export default function Dashboard() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [prevMetrics, setPrevMetrics] = useState<Metrics | null>(null);
  const [status, setStatus] = useState<BatchStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [maxRetries, setMaxRetries] = useState(3);
  const [cooldownHours, setCooldownHours] = useState(24);
  const [particles, setParticles] = useState<{id: number}[]>([]);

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
        
        // Fetch previous for trend (if it exists)
        if (batchList.length > 1) {
           const prevRes = await fetch(`http://127.0.0.1:8000/batch/${batchList[1].batch_id}/metrics`);
           if (prevRes.ok) setPrevMetrics(await prevRes.json());
        }
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboardData();
  }, []);

  useEffect(() => {
    let interval: ReturnType<typeof setInterval>;
    let ws: WebSocket;
    
    if (status && status.status === 'running') {
      const startFallback = () => {
        if (!interval) interval = setInterval(fetchDashboardData, 2000);
      };
      
      try {
        ws = new WebSocket(`ws://127.0.0.1:8000/ws/batch/${status.batch_id}`);
        
        ws.onmessage = (e) => {
          const msg = JSON.parse(e.data);
          if (msg.type === "progress") {
            const pid = Date.now() + Math.random();
            setParticles(p => [...p.slice(-15), { id: pid }]);
            setTimeout(() => {
              setParticles(p => p.filter(x => x.id !== pid));
            }, 1500);

            setStatus(prev => prev ? { ...prev, processed_records: msg.processed } : prev);
            if (msg.recovered_revenue !== undefined) {
              setMetrics(prev => prev ? {
                ...prev,
                revenue_recovered: msg.recovered_revenue,
                recovery_rate_percent: msg.total_revenue > 0 ? Number(((msg.recovered_revenue / msg.total_revenue) * 100).toFixed(2)) : 0.0
              } : prev);
            }
          } else if (msg.type === "completed") {
            fetchDashboardData();
            ws.close();
          }
        };
        
        ws.onerror = startFallback;
        ws.onclose = () => {
           if (status.status === 'running') startFallback();
        };
      } catch {
        startFallback();
      }
    }
    
    return () => {
      if (interval) clearInterval(interval);
      if (ws) ws.close();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status?.status, status?.batch_id]);

  const handleRunBatch = async () => {
    setRunning(true);
    try {
      await fetch(`http://127.0.0.1:8000/batch/run?count=200&max_retries=${maxRetries}&cooldown_hours=${cooldownHours}`, { method: 'POST' });
      // Wait a moment for DB row to initialize, then fetch state
      setTimeout(fetchDashboardData, 500);
    } catch (e) {
      console.error(e);
    } finally {
      setRunning(false);
    }
  };

  if (loading) {
    return (
      <div className="animate-pulse space-y-6">
        <div className="h-8 bg-surface2 rounded w-1/4"></div>
        <div className="h-48 bg-surface2 rounded-xl"></div>
      </div>
    );
  }

  // Derived values for funnel
  const detected = status ? status.total_records : 0;
  const processed = status ? status.processed_records : 0;
  let recoveredCount = 0;
  if (metrics && metrics.outcomes_by_action) {
     Object.values(metrics.outcomes_by_action).forEach((a) => { recoveredCount += a.successes });
  }

  // Trend logic
  let trend = null;
  if (metrics && prevMetrics) {
    const diff = metrics.recovery_rate_percent - prevMetrics.recovery_rate_percent;
    trend = {
      isUp: diff >= 0,
      val: Math.abs(diff).toFixed(1)
    };
  }

  return (
    <div className="space-y-6 pb-12">
      <div className="flex justify-between items-start">
        <h1 className="text-2xl font-bold tracking-wide mt-2">Live Recovery Funnel</h1>
        
        <div className="flex flex-col space-y-3 items-end">
          <div className="flex space-x-4 items-center bg-surface border border-surface2 px-4 py-2 rounded-lg text-sm">
            <div className="flex items-center space-x-2">
              <label className="opacity-80">Max Retries: <span className="font-bold text-accent-400">{maxRetries}</span></label>
              <input type="range" min="1" max="5" value={maxRetries} onChange={e => setMaxRetries(Number(e.target.value))} className="accent-accent-500" />
            </div>
            <div className="flex items-center space-x-2">
              <label className="opacity-80">Cooldown: <span className="font-bold text-accent-400">{cooldownHours}h</span></label>
              <input type="range" min="0" max="48" step="12" value={cooldownHours} onChange={e => setCooldownHours(Number(e.target.value))} className="accent-accent-500" />
            </div>
          </div>

          <button 
            onClick={handleRunBatch}
            disabled={running || Boolean(status && status.status === 'running')}
            className="bg-accent-500 hover:bg-accent-400 text-black font-semibold px-6 py-2 rounded-lg transition disabled:opacity-50 shadow-[0_0_15px_rgba(45,212,191,0.2)]"
          >
            {status && status.status === 'running' ? 'Processing...' : 'Run New Batch'}
          </button>
        </div>
      </div>

      {!metrics ? (
        <div className="flex items-center justify-center h-64 text-foreground opacity-60">No data available</div>
      ) : (
        <>
          {/* Top Headline Numbers */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div className="bg-surface border border-surface2 rounded-xl p-6 shadow-sm border-t-4 border-t-accent-400 relative overflow-hidden">
              <div className="absolute top-0 right-0 p-4 opacity-10">
                 <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 2v20M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg>
              </div>
              <p className="text-sm font-medium opacity-60 mb-1">Revenue Recovered</p>
              <p className="text-4xl font-bold text-accent-400 relative z-10">
                ₹{metrics.revenue_recovered.toLocaleString()}
              </p>
            </div>
            
            <div className="bg-surface border border-surface2 rounded-xl p-6 shadow-sm relative">
              <div className="flex justify-between items-start">
                <div>
                  <p className="text-sm font-medium opacity-60 mb-1">Recovery Rate</p>
                  <p className="text-4xl font-bold">{metrics.recovery_rate_percent}%</p>
                  <p className="text-xs text-foreground opacity-60 mt-1">vs {metrics.naive_recovery_rate_percent}% (Blind Retry)</p>
                </div>
                {trend && (
                  <div className={`flex items-center space-x-1 text-sm font-medium px-2 py-1 rounded ${trend.isUp ? 'text-accent-400 bg-accent-400/10' : 'text-danger bg-danger/10'}`}>
                    <span>{trend.isUp ? '↑' : '↓'}</span>
                    <span>{trend.val}% vs last</span>
                  </div>
                )}
              </div>
            </div>
            
            <div className="bg-surface border border-surface2 rounded-xl p-6 shadow-sm relative">
              <p className="text-sm font-medium opacity-60 mb-1">Customer Friction Score</p>
              <p className="text-4xl font-bold text-danger/80">
                {metrics.customer_friction_score.toLocaleString()}
              </p>
              <p className="text-xs opacity-60 mt-1">(Total retry attempts × amount)</p>
            </div>
          </div>

          {/* Funnel Visualization */}
          <div className="bg-surface border border-surface2 rounded-xl p-6 shadow-sm">
            <h3 className="text-lg font-semibold mb-6 border-b border-surface2 pb-2">Recovery Pipeline</h3>
            
            <div className="flex flex-col md:flex-row justify-between items-center space-y-4 md:space-y-0 relative">
              {/* Desktop connecting line with particles */}
              <div className="hidden md:block absolute top-1/2 left-0 right-0 h-1 bg-surface2 -translate-y-1/2 z-0">
                 {particles.map(p => (
                   <div key={p.id} className="particle"></div>
                 ))}
              </div>
              
              <FunnelStep title="Detected" count={detected} color="bg-surface2" />
              <FunnelStep title="Diagnosed" count={processed} color="bg-blue-900/50" />
              <FunnelStep title="Intervention" count={processed} color="bg-purple-900/50" />
              <FunnelStep title="Executed" count={processed} color="bg-orange-900/50" />
              <FunnelStep title="Recovered" count={recoveredCount} color="bg-accent-500 text-black font-bold border-accent-400 shadow-[0_0_15px_rgba(45,212,191,0.3)]" />
            </div>
          </div>

          {/* Exceptions, Actions, and Segments */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="bg-surface border border-surface2 rounded-xl p-6 shadow-sm">
              <h3 className="text-lg font-semibold mb-4 border-b border-surface2 pb-2">Exceptions Log</h3>
              <div className="space-y-3 max-h-80 overflow-y-auto pr-2">
                {metrics.exceptions_list.map((ex, idx) => (
                  <div key={idx} className="flex flex-col sm:flex-row sm:items-start justify-between bg-background p-3 rounded-md border border-surface2 border-l-4 border-l-danger">
                    <div>
                      <p className="text-sm font-medium text-foreground">{ex.transaction_id}</p>
                      <p className="text-xs opacity-70 mt-1">{ex.detail}</p>
                    </div>
                    <span className="mt-2 sm:mt-0 whitespace-nowrap text-xs bg-danger/10 text-danger px-2 py-1 rounded-full font-medium">{ex.action}</span>
                  </div>
                ))}
                {metrics.exceptions_list.length === 0 && (
                  <p className="text-sm opacity-50">No exceptions logged.</p>
                )}
              </div>
            </div>
            
            <div className="bg-surface border border-surface2 rounded-xl p-6 shadow-sm flex flex-col">
              <h3 className="text-lg font-semibold mb-4 border-b border-surface2 pb-2">Outcomes by Action</h3>
              <div className="space-y-4 flex-1">
                {Object.keys(metrics.outcomes_by_action).map(action => (
                    <div key={action} className="flex justify-between items-center bg-background p-3 rounded-md border border-surface2">
                      <span className="text-sm font-medium capitalize">{action.replace('_', ' ')}</span>
                      <div className="flex items-center space-x-2">
                        <span className="text-sm font-bold bg-surface2 px-2 py-1 rounded text-accent-400">{metrics.outcomes_by_action[action].successes}</span>
                        <span className="text-xs opacity-50 font-medium">/ {metrics.outcomes_by_action[action].count} attempted</span>
                      </div>
                    </div>
                ))}
              </div>
            </div>

            <div className="bg-surface border border-surface2 rounded-xl p-6 shadow-sm flex flex-col">
              <h3 className="text-lg font-semibold mb-4 border-b border-surface2 pb-2">Segment View</h3>
              <div className="space-y-4 flex-1">
                {metrics.outcomes_by_payment_method && Object.keys(metrics.outcomes_by_payment_method).map(method => (
                    <div key={method} className="flex justify-between items-center bg-background p-3 rounded-md border border-surface2 border-l-4 border-l-accent-500">
                      <span className="text-sm font-medium capitalize">{method.replace('_', ' ')}</span>
                      <div className="flex flex-col text-right">
                         <span className="text-sm font-bold text-accent-400">
                           {metrics.outcomes_by_payment_method[method].recovery_rate_percent}%
                         </span>
                         <span className="text-xs opacity-50 font-medium">₹{metrics.outcomes_by_payment_method[method].recovered_revenue.toLocaleString()}</span>
                      </div>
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

function FunnelStep({ title, count, color }: { title: string, count: number, color: string }) {
  return (
    <div className="z-10 flex flex-col items-center">
      <div className={`w-28 h-28 rounded-full flex items-center justify-center border-2 border-surface2 ${color} transition-all duration-500`}>
        <span className="text-2xl">{count}</span>
      </div>
      <span className="mt-3 text-sm font-medium opacity-80">{title}</span>
    </div>
  );
}
