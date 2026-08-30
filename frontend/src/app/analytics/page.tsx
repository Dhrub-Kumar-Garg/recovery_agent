'use client';
import { useEffect, useState } from 'react';
import { BarChart3, TrendingUp, TrendingDown, Zap } from 'lucide-react';

interface Metrics {
  revenue_recovered: number;
  recovery_rate_percent: number;
  naive_revenue_recovered: number;
  naive_recovery_rate_percent: number;
  customer_friction_score: number;
  total_revenue_at_risk: number;
  outcomes_by_action: Record<string, { count: number; successes: number }>;
  outcomes_by_payment_method: Record<string, { total_revenue: number; recovered_revenue: number; recovery_rate_percent: number }>;
}

export default function AnalyticsPage() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        const bRes = await fetch("http://127.0.0.1:8000/batches");
        if (!bRes.ok) return;
        const bData = await bRes.json();
        const batchList = bData.batches || [];
        if (batchList.length > 0) {
          const mRes = await fetch(`http://127.0.0.1:8000/batch/${batchList[0].batch_id}/metrics`);
          if (mRes.ok) setMetrics(await mRes.json());
        }
      } catch (e) { console.error(e); } finally { setLoading(false); }
    }
    loadData();
  }, []);

  if (loading) return <div className="animate-pulse h-64 bg-surface2 rounded-xl"></div>;
  if (!metrics) return <div className="text-foreground/50 text-center py-16">Run a batch first to see analytics.</div>;

  const aiRate = metrics.recovery_rate_percent;
  const naiveRate = metrics.naive_recovery_rate_percent;
  const aiRev = metrics.revenue_recovered;
  const naiveRev = metrics.naive_revenue_recovered;
  const revDelta = aiRev - naiveRev;
  const rateDelta = aiRate - naiveRate;
  const totalRisk = metrics.total_revenue_at_risk;
  const lossAverted = totalRisk > 0 ? ((aiRev / totalRisk) * 100).toFixed(1) : '0';

  // Action effectiveness data
  const actionData = Object.entries(metrics.outcomes_by_action).map(([action, data]) => ({
    action: action.replace('_', ' '),
    total: data.count,
    success: data.successes,
    rate: data.count > 0 ? Math.round((data.successes / data.count) * 100) : 0
  })).sort((a, b) => b.rate - a.rate);

  // Payment method data
  const methodData = Object.entries(metrics.outcomes_by_payment_method).map(([method, data]) => ({
    method: method.replace('_', ' '),
    revenue: data.total_revenue,
    recovered: data.recovered_revenue,
    rate: data.recovery_rate_percent
  })).sort((a, b) => b.rate - a.rate);

  return (
    <div className="space-y-6 pb-12">
      <h1 className="text-2xl font-bold tracking-wide flex items-center">
        <BarChart3 className="w-6 h-6 mr-3 text-accent-400" /> AI vs Naive: Strategy Analytics
      </h1>

      {/* Hero Comparison Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-surface border border-surface2 rounded-xl p-6 relative overflow-hidden">
          <div className="absolute top-0 right-0 p-4 opacity-5"><Zap className="w-24 h-24" /></div>
          <p className="text-xs uppercase text-foreground/50 font-bold tracking-wider">Revenue Delta (AI - Naive)</p>
          <p className={`text-4xl font-bold mt-2 ${revDelta >= 0 ? 'text-teal-400' : 'text-red-500'}`}>
            {revDelta >= 0 ? '+' : ''}Rs.{revDelta.toLocaleString()}
          </p>
          <div className={`flex items-center mt-2 text-xs ${revDelta >= 0 ? 'text-teal-400' : 'text-red-500'}`}>
            {revDelta >= 0 ? <TrendingUp className="w-3 h-3 mr-1" /> : <TrendingDown className="w-3 h-3 mr-1" />}
            AI recovers {revDelta >= 0 ? 'more' : 'less'} revenue
          </div>
        </div>

        <div className="bg-surface border border-surface2 rounded-xl p-6 relative overflow-hidden">
          <div className="absolute top-0 right-0 p-4 opacity-5"><BarChart3 className="w-24 h-24" /></div>
          <p className="text-xs uppercase text-foreground/50 font-bold tracking-wider">Rate Advantage</p>
          <p className={`text-4xl font-bold mt-2 ${rateDelta >= 0 ? 'text-teal-400' : 'text-red-500'}`}>
            {rateDelta >= 0 ? '+' : ''}{rateDelta.toFixed(1)}pp
          </p>
          <p className="text-xs text-foreground/50 mt-2">AI: {aiRate}% vs Naive: {naiveRate}%</p>
        </div>

        <div className="bg-surface border border-surface2 rounded-xl p-6 relative overflow-hidden">
          <p className="text-xs uppercase text-foreground/50 font-bold tracking-wider">Revenue Loss Averted</p>
          <p className="text-4xl font-bold mt-2 text-accent-400">{lossAverted}%</p>
          <p className="text-xs text-foreground/50 mt-2">of Rs.{totalRisk.toLocaleString()} at risk</p>
        </div>
      </div>

      {/* Side-by-side Comparison Bars */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Recovery Rate Comparison */}
        <div className="bg-surface border border-surface2 rounded-xl p-6">
          <h3 className="text-sm font-bold uppercase text-foreground/50 mb-6 tracking-widest border-b border-surface2 pb-2">Recovery Rate Comparison</h3>
          <div className="space-y-6">
            <div>
              <div className="flex justify-between text-xs mb-2">
                <span className="uppercase font-bold text-teal-400">AI Agent</span>
                <span className="font-bold text-teal-400">{aiRate}%</span>
              </div>
              <div className="w-full bg-surface2 rounded-full h-6 overflow-hidden">
                <div className="bg-gradient-to-r from-teal-500 to-teal-400 h-full rounded-full transition-all duration-1000 flex items-center justify-end pr-2"
                  style={{ width: `${Math.min(aiRate, 100)}%` }}>
                  <span className="text-[10px] text-black font-bold">Rs.{aiRev.toLocaleString()}</span>
                </div>
              </div>
            </div>
            <div>
              <div className="flex justify-between text-xs mb-2">
                <span className="uppercase font-bold text-foreground/40">Naive Retry</span>
                <span className="font-bold text-foreground/40">{naiveRate}%</span>
              </div>
              <div className="w-full bg-surface2 rounded-full h-6 overflow-hidden">
                <div className="bg-gradient-to-r from-gray-600 to-gray-500 h-full rounded-full transition-all duration-1000 flex items-center justify-end pr-2"
                  style={{ width: `${Math.min(naiveRate, 100)}%` }}>
                  <span className="text-[10px] text-white/70 font-bold">Rs.{naiveRev.toLocaleString()}</span>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Action Effectiveness */}
        <div className="bg-surface border border-surface2 rounded-xl p-6">
          <h3 className="text-sm font-bold uppercase text-foreground/50 mb-4 tracking-widest border-b border-surface2 pb-2">Action Effectiveness</h3>
          <div className="space-y-3">
            {actionData.map(a => (
              <div key={a.action}>
                <div className="flex justify-between text-xs mb-1">
                  <span className="uppercase">{a.action}</span>
                  <span className="text-foreground/50">{a.success}/{a.total} ({a.rate}%)</span>
                </div>
                <div className="w-full bg-surface2 rounded-full h-3 overflow-hidden">
                  <div 
                    className={`h-full rounded-full transition-all duration-700 ${a.rate >= 50 ? 'bg-teal-500' : a.rate >= 20 ? 'bg-amber-500' : 'bg-red-500'}`}
                    style={{ width: `${Math.max(a.rate, 2)}%` }}
                  ></div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Payment Method Deep Dive */}
      <div className="bg-surface border border-surface2 rounded-xl p-6">
        <h3 className="text-sm font-bold uppercase text-foreground/50 mb-4 tracking-widest border-b border-surface2 pb-2">Recovery by Payment Rail</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {methodData.map(m => (
            <div key={m.method} className="bg-background border border-surface2 rounded-lg p-4">
              <p className="text-xs uppercase text-foreground/50 font-bold">{m.method}</p>
              <p className="text-2xl font-bold text-foreground mt-1">{m.rate}%</p>
              <div className="flex justify-between text-[10px] text-foreground/40 mt-2">
                <span>Rs.{m.recovered.toLocaleString()} recovered</span>
              </div>
              <div className="w-full bg-surface2 rounded-full h-2 mt-2 overflow-hidden">
                <div 
                  className={`h-full rounded-full ${m.rate >= 50 ? 'bg-teal-500' : m.rate >= 20 ? 'bg-amber-500' : 'bg-red-500'}`}
                  style={{ width: `${Math.max(m.rate, 2)}%` }}
                ></div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
