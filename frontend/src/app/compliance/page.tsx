'use client';
import { useEffect, useState } from 'react';
import { ShieldCheck, ShieldAlert, AlertTriangle, UserX, Clock } from 'lucide-react';

export default function CompliancePage() {
  const [metrics, setMetrics] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        const bRes = await fetch("http://127.0.0.1:8000/batches");
        if (!bRes.ok) return;
        const bData = await bRes.json();
        const batchList = bData.batches || [];

        if (batchList.length > 0) {
          const currentBatch = batchList[0].batch_id;
          const mRes = await fetch(`http://127.0.0.1:8000/batch/${currentBatch}/metrics`);
          if (mRes.ok) {
            setMetrics(await mRes.json());
          }
        }
      } catch (e) {
        console.error(e);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  if (loading) {
     return <div className="animate-pulse h-64 bg-surface2 rounded-xl"></div>;
  }

  const blocks: Record<string, number> = (metrics?.guardrail_blocks as Record<string, number>) || { max_attempts: 0, cooldown: 0, opt_out: 0 };
  const totalBlocks = (blocks.max_attempts || 0) + (blocks.cooldown || 0) + (blocks.opt_out || 0);

  return (
    <div className="space-y-6 pb-12">
       <div className="flex justify-between items-center">
         <h1 className="text-2xl font-bold tracking-wide flex items-center">
           <ShieldCheck className="w-6 h-6 mr-3 text-accent-400" /> Compliance Rules & Guardrails
         </h1>
       </div>

       <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
         <div className="md:col-span-1 bg-surface border border-surface2 rounded-xl p-6 shadow-sm border-t-4 border-t-accent-400 relative overflow-hidden">
            <div className="absolute top-0 right-0 p-4 opacity-10">
               <ShieldAlert className="w-16 h-16" />
            </div>
            <p className="text-sm font-medium opacity-60 mb-1 relative z-10">Total Actions Blocked</p>
            <p className="text-4xl font-bold text-accent-400 relative z-10">{totalBlocks}</p>
            <p className="text-xs opacity-60 mt-2 relative z-10">In current active batch</p>
         </div>
       </div>

       <div className="space-y-4">
          <GuardrailCard 
             title="Max Recovery Attempts" 
             icon={<AlertTriangle className="text-orange-400 w-6 h-6"/>}
             rule="Strict limit of 3 recovery attempts per subscription per billing cycle. Additional attempts trigger immediate human escalation to prevent customer fatigue."
             blockedCount={blocks.max_attempts}
          />
          <GuardrailCard 
             title="Minimum Cooldown Period" 
             icon={<Clock className="text-blue-400 w-6 h-6"/>}
             rule="Hard 24-hour minimum wait time between any two recovery interventions."
             blockedCount={blocks.cooldown}
          />
          <GuardrailCard 
             title="Opt-Out Respect" 
             icon={<UserX className="text-danger w-6 h-6"/>}
             rule="Immediate and permanent stop of all automated actions if the customer has an opt-out flag or explicitly cancelled."
             blockedCount={blocks.opt_out}
          />
       </div>
    </div>
  );
}

function GuardrailCard({ title, icon, rule, blockedCount }: { title: string, icon: React.ReactNode, rule: string, blockedCount: number }) {
  return (
    <div className="bg-surface border border-surface2 rounded-xl p-6 flex flex-col md:flex-row md:items-center justify-between gap-6 shadow-sm group hover:border-surface2/80 transition-colors">
       <div className="flex items-start md:items-center gap-4 md:gap-6">
          <div className="p-3 bg-surface2/30 rounded-lg shrink-0">{icon}</div>
          <div>
            <h3 className="text-lg font-bold text-foreground mb-1">{title}</h3>
            <p className="text-sm opacity-70 max-w-2xl">{rule}</p>
          </div>
       </div>
       <div className="flex flex-col items-end shrink-0">
          <span className="text-3xl font-bold text-foreground">{blockedCount}</span>
          <span className="text-xs font-medium opacity-50 uppercase tracking-wider mt-1">Blocked</span>
       </div>
    </div>
  );
}
