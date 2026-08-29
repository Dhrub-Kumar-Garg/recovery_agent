'use client';
import { useEffect, useState } from 'react';
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from 'recharts';
import { ChevronRight, CheckCircle2, XCircle, Clock } from 'lucide-react';

const COLORS = ['#2dd4bf', '#14b8a6', '#0d9488', '#0f766e', '#115e59'];

interface ResultItem {
  transaction_id: string;
  failure_reason: string | null;
  action: string | null;
  status: string | null;
}

interface AuditData {
  diagnoses: Record<string, string>[];
  decisions: Record<string, string>[];
  actions: Record<string, string>[];
}

export default function FeedPage() {
  const [results, setResults] = useState<ResultItem[]>([]);
  const [chartData, setChartData] = useState<Record<string, unknown>[]>([]);
  const [selectedTxn, setSelectedTxn] = useState<string | null>(null);
  const [auditData, setAuditData] = useState<AuditData | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeBatch, setActiveBatch] = useState<string | null>(null);

  useEffect(() => {
    async function loadData() {
      try {
        const bRes = await fetch("http://127.0.0.1:8000/batches");
        if (!bRes.ok) return;
        const bData = await bRes.json();
        const batchList = bData.batches || [];

        if (batchList.length > 0) {
          const currentBatch = batchList[0].batch_id;
          setActiveBatch(currentBatch);
          const rRes = await fetch(`http://127.0.0.1:8000/batch/${currentBatch}/results`);
          if (rRes.ok) {
            const rData = await rRes.json();
            const resList = rData.results || [];
            setResults(resList);
            
            // Build chart data
            const reasonCounts: Record<string, number> = {};
            resList.forEach((r: ResultItem) => {
              const reason = r.failure_reason || 'unknown';
              reasonCounts[reason] = (reasonCounts[reason] || 0) + 1;
            });
            const formattedChart = Object.keys(reasonCounts).map(k => ({
              name: String(k).replace('_', ' ').toUpperCase(),
              value: reasonCounts[k]
            }));
            setChartData(formattedChart);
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

  useEffect(() => {
    let interval: ReturnType<typeof setInterval>;
    let ws: WebSocket;
    
    if (activeBatch) {
      const startFallback = async () => {
         const res = await fetch(`http://127.0.0.1:8000/batch/${activeBatch}/status`);
         if (res.ok) {
            const data = await res.json();
            if (data.status === 'running') {
               if (!interval) {
                  interval = setInterval(async () => {
                     const rRes = await fetch(`http://127.0.0.1:8000/batch/${activeBatch}/results`);
                     if (rRes.ok) {
                        const rData = await rRes.json();
                        setResults(rData.results || []);
                     }
                  }, 2000);
               }
            }
         }
      };

      try {
        ws = new WebSocket(`ws://127.0.0.1:8000/ws/batch/${activeBatch}`);
        ws.onmessage = (e) => {
          const msg = JSON.parse(e.data);
          if (msg.type === "progress") {
             setResults(prev => {
                const exists = prev.find(r => r.transaction_id === msg.transaction_id);
                if (exists) return prev;
                return [{
                   transaction_id: msg.transaction_id,
                   failure_reason: 'just processed',
                   action: msg.action,
                   status: msg.status
                }, ...prev];
             });
          }
        };
        ws.onerror = startFallback;
        ws.onclose = startFallback;
      } catch {
         startFallback();
      }
    }
    return () => {
      if (interval) clearInterval(interval);
      if (ws) ws.close();
    };
  }, [activeBatch]);

  const loadAuditTrail = async (txnId: string) => {
    setSelectedTxn(txnId);
    setAuditData(null);
    try {
      const res = await fetch(`http://127.0.0.1:8000/transaction/${txnId}/audit-trail`);
      if (res.ok) {
        setAuditData(await res.json());
      }
    } catch (e) {
      console.error(e);
    }
  };

  if (loading) {
    return (
      <div className="animate-pulse space-y-6">
        <div className="h-8 bg-surface2 rounded w-1/4"></div>
        <div className="h-96 bg-surface2 rounded-xl"></div>
      </div>
    );
  }

  return (
     <div className="space-y-6 pb-12">
        <h1 className="text-2xl font-bold tracking-wide">Live Feed & Audit</h1>
        
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
           {/* Chart & Audit Column */}
           <div className="lg:col-span-1 space-y-6">
             <div className="bg-surface border border-surface2 rounded-xl p-6 shadow-sm">
                <h3 className="text-lg font-semibold mb-4 border-b border-surface2 pb-2">Root Cause Breakdown</h3>
                <div className="h-64">
                  {chartData.length > 0 ? (
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={chartData}
                          cx="50%"
                          cy="50%"
                          innerRadius={60}
                          outerRadius={80}
                          paddingAngle={5}
                          dataKey="value"
                        >
                          {chartData.map((entry, index) => (
                            <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip 
                          contentStyle={{ backgroundColor: '#171717', borderColor: '#262626', borderRadius: '8px' }} 
                          itemStyle={{ color: '#E5E5E5' }}
                        />
                      </PieChart>
                    </ResponsiveContainer>
                  ) : (
                    <div className="flex items-center justify-center h-full opacity-50">No data</div>
                  )}
                </div>
             </div>
             
             {/* Audit detail view */}
             {selectedTxn && (
               <div className="bg-surface border border-surface2 rounded-xl shadow-sm overflow-hidden flex flex-col">
                  <div className="p-4 border-b border-surface2 bg-surface2/30 flex justify-between items-center">
                     <h3 className="font-semibold truncate">Audit: <span className="font-mono text-sm">{selectedTxn}</span></h3>
                     <button onClick={() => setSelectedTxn(null)} className="opacity-60 hover:opacity-100 transition-opacity">
                       <XCircle className="w-5 h-5" />
                     </button>
                  </div>
                  <div className="p-4 flex-1 overflow-y-auto">
                    {!auditData ? (
                      <div className="animate-pulse space-y-4">
                        <div className="h-4 bg-surface2 rounded w-3/4"></div>
                        <div className="h-4 bg-surface2 rounded w-1/2"></div>
                      </div>
                    ) : (
                      <div className="space-y-6 pl-4 border-l-2 border-surface2/50 py-2">
                        {/* Stage 1 */}
                        <div className="relative">
                           <div className="absolute -left-[23px] top-4 w-3 h-3 rounded-full bg-accent-500 ring-4 ring-surface"></div>
                           <div className="bg-background border border-surface2 p-4 rounded-lg shadow-sm">
                              <p className="text-xs font-bold text-accent-400 uppercase tracking-wider mb-2">1. Diagnosis</p>
                              <p className="text-sm font-medium">Predicted: <span className="capitalize">{String(auditData.diagnoses[0]?.predicted || 'N/A').replace('_', ' ')}</span></p>
                              <p className="text-xs opacity-70 mt-1 font-mono bg-surface2/30 p-2 rounded mt-2 break-all">
                                {auditData.diagnoses[0]?.evidence || 'No evidence extracted'}
                              </p>
                           </div>
                        </div>
                        {/* Stage 2 */}
                        <div className="relative">
                           <div className="absolute -left-[23px] top-4 w-3 h-3 rounded-full bg-accent-500 ring-4 ring-surface"></div>
                           <div className="bg-background border border-surface2 p-4 rounded-lg shadow-sm">
                              <p className="text-xs font-bold text-accent-400 uppercase tracking-wider mb-2">2. Guardrails</p>
                              <p className="text-sm">Status: <span className={auditData.decisions[0]?.guardrail === 'pass' ? 'text-accent-400 font-semibold' : 'text-danger font-semibold'}>{auditData.decisions[0]?.guardrail || 'N/A'}</span></p>
                           </div>
                        </div>
                        {/* Stage 3 */}
                        <div className="relative">
                           <div className="absolute -left-[23px] top-4 w-3 h-3 rounded-full bg-accent-500 ring-4 ring-surface"></div>
                           <div className="bg-background border border-surface2 p-4 rounded-lg shadow-sm">
                              <p className="text-xs font-bold text-accent-400 uppercase tracking-wider mb-2">3. Policy Engine</p>
                              <p className="text-sm">Selected Action: <span className="font-semibold capitalize bg-surface2 px-2 py-0.5 rounded ml-1">{String(auditData.decisions[0]?.action || 'N/A').replace('_', ' ')}</span></p>
                              <div className="mt-3 bg-accent-400/10 border border-accent-400/20 p-3 rounded-md">
                                <p className="text-sm opacity-90 italic">&quot;{auditData.decisions[0]?.reason || 'No reason provided'}&quot;</p>
                              </div>
                           </div>
                        </div>
                        {/* Stage 4 */}
                        <div className="relative">
                           <div className="absolute -left-[23px] top-4 w-3 h-3 rounded-full bg-accent-500 ring-4 ring-surface"></div>
                           <div className="bg-background border border-surface2 p-4 rounded-lg shadow-sm">
                              <p className="text-xs font-bold text-accent-400 uppercase tracking-wider mb-2">4. Execution</p>
                              <p className="text-sm">Status: <span className={auditData.actions[0]?.status === 'success' ? 'text-accent-400 font-semibold' : 'text-danger font-semibold'}>{auditData.actions[0]?.status || 'N/A'}</span></p>
                              <p className="text-xs opacity-70 mt-2">{auditData.actions[0]?.detail || 'No details'}</p>
                           </div>
                        </div>
                      </div>
                    )}
                  </div>
               </div>
             )}
           </div>
           
           {/* Table Column */}
           <div className="lg:col-span-2 bg-surface border border-surface2 rounded-xl shadow-sm flex flex-col h-[850px]">
              <div className="p-5 border-b border-surface2 flex justify-between items-center">
                 <h3 className="text-lg font-semibold">Transaction Feed</h3>
                 <div className="text-xs bg-surface2 px-3 py-1.5 rounded-full font-medium">
                   Showing active batch results
                 </div>
              </div>
              <div className="flex-1 overflow-auto">
                 <table className="w-full text-left text-sm">
                    <thead className="sticky top-0 bg-surface z-10">
                       <tr className="text-foreground opacity-60 border-b border-surface2">
                          <th className="pb-3 pt-4 pl-6 font-medium">Transaction ID</th>
                          <th className="pb-3 pt-4 font-medium">Failure Reason</th>
                          <th className="pb-3 pt-4 font-medium">Action Taken</th>
                          <th className="pb-3 pt-4 font-medium">Outcome</th>
                          <th className="pb-3 pt-4 pr-6 font-medium text-right">Audit</th>
                       </tr>
                    </thead>
                    <tbody className="divide-y divide-surface2">
                       {results.map((r, i) => (
                         <tr 
                           key={i} 
                           className={`group cursor-pointer hover:bg-surface2/50 transition-colors ${selectedTxn === r.transaction_id ? 'bg-surface2/40' : ''}`}
                           onClick={() => loadAuditTrail(r.transaction_id)}
                         >
                            <td className="py-4 pl-6 font-mono text-xs">{r.transaction_id}</td>
                            <td className="py-4 capitalize font-medium opacity-90">{String(r.failure_reason || 'unknown').replace('_', ' ')}</td>
                            <td className="py-4 capitalize">
                               <span className="bg-surface2/80 px-2.5 py-1 rounded-md text-xs font-semibold">{String(r.action || 'none').replace('_', ' ')}</span>
                            </td>
                            <td className="py-4">
                               {r.status === 'success' ? (
                                 <span className="inline-flex items-center text-accent-400 text-xs font-bold bg-accent-400/10 px-2 py-1 rounded-full"><CheckCircle2 className="w-3.5 h-3.5 mr-1"/> Success</span>
                               ) : r.status === 'failed' ? (
                                 <span className="inline-flex items-center text-danger text-xs font-bold bg-danger/10 px-2 py-1 rounded-full"><XCircle className="w-3.5 h-3.5 mr-1"/> Failed</span>
                               ) : (
                                 <span className="inline-flex items-center opacity-60 text-xs font-bold bg-surface2 px-2 py-1 rounded-full"><Clock className="w-3.5 h-3.5 mr-1"/> Pending</span>
                               )}
                            </td>
                            <td className="py-4 pr-6 text-right">
                               <ChevronRight className={`w-5 h-5 ml-auto opacity-0 group-hover:opacity-100 transition-opacity ${selectedTxn === r.transaction_id ? 'opacity-100 text-accent-400' : ''}`} />
                            </td>
                         </tr>
                       ))}
                       {results.length === 0 && (
                         <tr><td colSpan={5} className="py-12 text-center opacity-50">No transactions found in this batch.</td></tr>
                       )}
                    </tbody>
                 </table>
              </div>
           </div>
        </div>
     </div>
  );
}
