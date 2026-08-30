'use client';
import { useEffect, useState } from 'react';
import { MessageSquare, Phone, CheckCircle2, XCircle } from 'lucide-react';

interface ResultItem {
  transaction_id: string;
  failure_reason: string | null;
  action: string | null;
  status: string | null;
}

interface AuditData {
  transaction: { id: string; amount: number; status: string; };
  llm_narrative: string;
  actions: { action: string; status: string; detail: string; }[];
}

const SMS_TEMPLATES: Record<string, (amount: number) => string> = {
  payment_link: (amt) => `Namaste! Aapka Rs.${amt.toLocaleString()} ka payment fail ho gaya hai. Kripya neeche diye gaye link se payment karein. Dhanyavaad!`,
  reminder_nudge: (amt) => `Hello! Aapka Rs.${amt.toLocaleString()} ka due abhi pending hai. Kripya jaldi se jaldi pay karein. Aapki suvidha ke liye payment link bheja jayega.`,
  mandate_reauth: (amt) => `Aapka UPI Autopay mandate expire ho gaya hai. Rs.${amt.toLocaleString()} ka recurring payment rok diya gaya hai. Kripya apna mandate dubara authorize karein.`,
  smart_retry: (amt) => `Aapka Rs.${amt.toLocaleString()} ka payment automatically retry ho raha hai. Kripya ensure karein ki aapke account mein sufficient balance ho.`,
  escalate_human: (amt) => `Aapka Rs.${amt.toLocaleString()} ka payment issue mein hai. Hamari team jaldi aapse contact karegi. Reference ID check karein.`,
};

export default function CommsPage() {
  const [results, setResults] = useState<ResultItem[]>([]);
  const [selectedTxn, setSelectedTxn] = useState<string | null>(null);
  const [auditData, setAuditData] = useState<AuditData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        const bRes = await fetch("http://127.0.0.1:8000/batches");
        if (!bRes.ok) return;
        const bData = await bRes.json();
        const batchList = bData.batches || [];
        if (batchList.length > 0) {
          const rRes = await fetch(`http://127.0.0.1:8000/batch/${batchList[0].batch_id}/results`);
          if (rRes.ok) {
            const rData = await rRes.json();
            setResults((rData.results || []).filter((r: ResultItem) => r.action && r.action !== 'no_action'));
          }
        }
      } catch (e) { console.error(e); } finally { setLoading(false); }
    }
    loadData();
  }, []);

  const loadAudit = async (txnId: string) => {
    setSelectedTxn(txnId);
    setAuditData(null);
    try {
      const res = await fetch(`http://127.0.0.1:8000/transaction/${txnId}/audit-trail`);
      if (res.ok) setAuditData(await res.json());
    } catch (e) { console.error(e); }
  };

  if (loading) return <div className="animate-pulse h-64 bg-surface2 rounded-xl"></div>;

  const selected = results.find(r => r.transaction_id === selectedTxn);
  const smsText = selected && selected.action ? (SMS_TEMPLATES[selected.action] || SMS_TEMPLATES.escalate_human)(auditData?.transaction?.amount || 0) : '';

  return (
    <div className="space-y-6 pb-12">
      <h1 className="text-2xl font-bold tracking-wide flex items-center">
        <MessageSquare className="w-6 h-6 mr-3 text-accent-400" /> Customer Communications Preview
      </h1>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Transaction List */}
        <div className="lg:col-span-2 bg-surface border border-surface2 rounded-xl shadow-sm flex flex-col h-[700px]">
          <div className="p-5 border-b border-surface2">
            <h3 className="text-lg font-semibold">Dispatched Communications</h3>
            <p className="text-xs text-foreground/50 mt-1">{results.length} messages sent this batch</p>
          </div>
          <div className="flex-1 overflow-auto">
            <table className="w-full text-left text-sm">
              <thead className="sticky top-0 bg-surface z-10">
                <tr className="text-foreground opacity-60 border-b border-surface2">
                  <th className="pb-3 pt-4 pl-6 font-medium">Transaction</th>
                  <th className="pb-3 pt-4 font-medium">Channel</th>
                  <th className="pb-3 pt-4 font-medium">Action</th>
                  <th className="pb-3 pt-4 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface2">
                {results.map((r, i) => (
                  <tr 
                    key={i} 
                    className={`group cursor-pointer hover:bg-surface2/50 transition-colors ${selectedTxn === r.transaction_id ? 'bg-surface2/40' : ''}`}
                    onClick={() => loadAudit(r.transaction_id)}
                  >
                    <td className="py-3 pl-6 font-mono text-xs">{r.transaction_id}</td>
                    <td className="py-3">
                      <span className="inline-flex items-center text-xs bg-blue-500/10 text-blue-400 px-2 py-0.5 rounded">
                        <Phone className="w-3 h-3 mr-1" /> SMS
                      </span>
                    </td>
                    <td className="py-3 capitalize">
                      <span className="bg-surface2/80 px-2.5 py-1 rounded-md text-xs font-semibold">{(r.action || '').replace('_', ' ')}</span>
                    </td>
                    <td className="py-3">
                      {r.status === 'success' ? (
                        <span className="inline-flex items-center text-accent-400 text-xs font-bold"><CheckCircle2 className="w-3.5 h-3.5 mr-1"/> Delivered</span>
                      ) : r.status === 'sent' || r.status === 'generated' || r.status === 'escalated' ? (
                        <span className="inline-flex items-center text-blue-400 text-xs font-bold"><CheckCircle2 className="w-3.5 h-3.5 mr-1"/> Sent</span>
                      ) : (
                        <span className="inline-flex items-center text-red-400 text-xs font-bold"><XCircle className="w-3.5 h-3.5 mr-1"/> Failed</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Phone Preview */}
        <div className="lg:col-span-1">
          <div className="bg-[#1a1a1a] border-2 border-surface2 rounded-[2rem] p-2 shadow-2xl max-w-[320px] mx-auto">
            {/* Phone Notch */}
            <div className="bg-[#0a0a0a] rounded-[1.5rem] overflow-hidden">
              <div className="flex justify-center py-2">
                <div className="w-20 h-1.5 bg-surface2 rounded-full"></div>
              </div>
              
              {/* Phone Header */}
              <div className="bg-surface2/30 px-4 py-3 flex items-center gap-3">
                <div className="w-8 h-8 rounded-full bg-accent-500/20 flex items-center justify-center">
                  <MessageSquare className="w-4 h-4 text-accent-400" />
                </div>
                <div>
                  <div className="text-xs font-bold text-foreground">RazorPay Recovery</div>
                  <div className="text-[10px] text-foreground/40">+91 9876XXXXXX</div>
                </div>
              </div>

              {/* Messages Area */}
              <div className="h-[400px] p-4 flex flex-col justify-end gap-3 bg-[#050505]">
                {!selectedTxn ? (
                  <div className="text-center text-foreground/20 text-xs py-16">Select a transaction to preview the SMS</div>
                ) : !auditData ? (
                  <div className="text-center text-foreground/30 text-xs animate-pulse py-16">Loading...</div>
                ) : (
                  <>
                    {/* SMS Bubble */}
                    <div className="bg-surface2/50 rounded-2xl rounded-bl-sm p-3 max-w-[85%] self-start">
                      <p className="text-xs text-foreground/90 leading-relaxed">{smsText}</p>
                      {selected?.action === 'payment_link' && (
                        <a href="#" className="text-[10px] text-blue-400 underline mt-2 block">https://rzp.io/pay/xxxxxx</a>
                      )}
                      {selected?.action === 'mandate_reauth' && (
                        <a href="#" className="text-[10px] text-blue-400 underline mt-2 block">https://rzp.io/reauth/xxxxxx</a>
                      )}
                      <span className="text-[9px] text-foreground/20 mt-2 block text-right">
                        {new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}
                      </span>
                    </div>

                    {/* AI Narrative */}
                    <div className="bg-accent-500/10 border border-accent-500/20 rounded-lg p-2 mt-2">
                      <p className="text-[10px] text-accent-400 font-bold uppercase mb-1">AI Agent Reasoning</p>
                      <p className="text-[11px] text-foreground/70 italic">{auditData.llm_narrative}</p>
                    </div>
                  </>
                )}
              </div>

              {/* Phone Bottom Bar */}
              <div className="h-6 flex justify-center items-center">
                <div className="w-24 h-1 bg-surface2 rounded-full"></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
