'use client';
import { useEffect, useState } from 'react';
import { usePathname } from 'next/navigation';

type Batch = {
  batch_id: string;
  status: string;
  started_at: string;
};

export default function Topbar() {
  const [batches, setBatches] = useState<Batch[]>([]);
  const pathname = usePathname();
  
  let pageTitle = 'Overview Dashboard';
  if (pathname === '/feed') pageTitle = 'Live Feed & Audit Trail';
  if (pathname === '/compliance') pageTitle = 'Compliance Rules';
  
  const fetchBatches = () => {
    fetch('http://127.0.0.1:8000/batches')
      .then(res => res.json())
      .then(data => setBatches(data.batches || []))
      .catch(err => console.error("Failed to load batches", err));
  };

  useEffect(() => {
    fetchBatches();
    // Poll for new batches periodically just in case one is started
    const interval = setInterval(fetchBatches, 3000);
    return () => clearInterval(interval);
  }, []);

  return (
    <header className="h-16 bg-surface border-b border-surface2 flex items-center justify-between px-6 shrink-0">
      <h2 className="text-lg font-semibold tracking-wide text-foreground">{pageTitle}</h2>
      
      <div className="flex items-center space-x-4">
        <span className="text-sm text-foreground opacity-60">Active Batch:</span>
        <select 
          value={batches.length > 0 ? batches[0].batch_id : ""}
          readOnly
          className="bg-background border border-surface2 rounded-md px-3 py-1.5 text-sm text-foreground focus:outline-none focus:border-accent-500 transition-colors"
        >
          {batches.length === 0 && <option value="">Select a batch...</option>}
          {batches.map(b => (
            <option key={b.batch_id} value={b.batch_id}>
              {b.batch_id} ({b.status})
            </option>
          ))}
        </select>
      </div>
    </header>
  );
}
