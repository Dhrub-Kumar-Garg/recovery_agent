'use client';
import { useEffect, useState } from 'react';

interface QueueItem {
  ticket_id: string;
  customer_id: string;
  transaction_id: string;
  created_at: string;
  promise_to_pay_date?: string;
}

export default function OpsInbox() {
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchQueue = async () => {
      try {
        const res = await fetch("http://127.0.0.1:8000/support/queue");
        if (res.ok) {
          const data = await res.json();
          // Simulate B2B promise-to-pay tracker for first few items
          const simulated = (data.queue || []).map((q: QueueItem, i: number) => ({
             ...q,
             promise_to_pay_date: i % 2 === 0 ? new Date(Date.now() + 86400000 * 3).toISOString().split('T')[0] : undefined
          }));
          setQueue(simulated);
        }
      } catch (e) {
        console.error(e);
      } finally {
        setLoading(false);
      }
    };
    fetchQueue();
    const interval = setInterval(fetchQueue, 5000);
    return () => clearInterval(interval);
  }, []);

  if (loading) return <div className="text-foreground p-4 font-mono">LOADING OPS TERMINAL...</div>;

  return (
    <div className="font-mono text-sm tracking-tight space-y-4 pb-12 p-4 max-w-6xl mx-auto">
      <div className="bg-surface border border-surface2 p-4 flex justify-between items-center">
        <div>
          <h1 className="text-xl font-bold uppercase tracking-widest text-foreground">Ops Escalation Queue</h1>
          <div className="text-xs text-foreground/50 mt-1 uppercase">Active Tickets: <span className="text-amber-500 font-bold">{queue.length}</span></div>
        </div>
      </div>

      <div className="bg-surface border border-surface2">
        <table className="w-full text-left">
          <thead className="bg-surface2/50 text-xs uppercase text-foreground/50 border-b border-surface2">
            <tr>
              <th className="p-3 font-medium">Ticket ID</th>
              <th className="p-3 font-medium">Customer</th>
              <th className="p-3 font-medium">Txn Ref</th>
              <th className="p-3 font-medium">Escalated At</th>
              <th className="p-3 font-medium">B2B Promise-to-Pay Tracker</th>
              <th className="p-3 font-medium text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-surface2">
            {queue.map((q, i) => (
              <tr key={i} className="hover:bg-surface2/30 transition-colors">
                <td className="p-3 font-bold text-amber-500">{q.ticket_id}</td>
                <td className="p-3 text-foreground/80">{q.customer_id}</td>
                <td className="p-3 text-foreground/60">{q.transaction_id}</td>
                <td className="p-3 text-foreground/60">{new Date(q.created_at).toLocaleTimeString()}</td>
                <td className="p-3">
                  {q.promise_to_pay_date ? (
                    <span className="bg-teal-400/10 text-teal-400 px-2 py-1 rounded text-xs font-bold border border-teal-400/20">
                      Promised: {q.promise_to_pay_date}
                    </span>
                  ) : (
                    <span className="text-foreground/30 text-xs">Awaiting Outreach</span>
                  )}
                </td>
                <td className="p-3 text-right">
                   <button className="bg-surface2 hover:bg-surface2/80 text-foreground px-3 py-1 text-xs uppercase font-bold transition">Resolve</button>
                </td>
              </tr>
            ))}
            {queue.length === 0 && (
              <tr>
                <td colSpan={6} className="p-8 text-center text-foreground/50 uppercase">Queue is empty.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
