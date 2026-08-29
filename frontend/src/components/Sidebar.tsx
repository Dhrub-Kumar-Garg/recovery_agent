import Link from 'next/link';
import { LayoutDashboard, Activity, FileText, ShieldCheck } from 'lucide-react';

export default function Sidebar() {
  const navItems = [
    { name: 'Overview', href: '/', icon: LayoutDashboard },
    { name: 'Live Feed', href: '/feed', icon: Activity },
    { name: 'Audit Trail', href: '/audit', icon: FileText },
    { name: 'Compliance', href: '/compliance', icon: ShieldCheck },
  ];

  return (
    <div className="w-64 h-screen bg-surface border-r border-surface2 flex flex-col">
      <div className="p-6">
        <h1 className="text-xl font-bold text-accent-400">Recovery</h1>
        <p className="text-sm text-foreground opacity-60">Command Center</p>
      </div>
      <nav className="flex-1 px-4 space-y-2 mt-4">
        {navItems.map((item) => (
          <Link
            key={item.name}
            href={item.href}
            className="flex items-center space-x-3 px-4 py-3 rounded-lg text-foreground hover:bg-surface2 hover:text-accent-400 transition-colors"
          >
            <item.icon className="w-5 h-5" />
            <span className="font-medium">{item.name}</span>
          </Link>
        ))}
      </nav>
      <div className="p-4 border-t border-surface2 text-xs text-foreground opacity-50 text-center">
        v1.0.0
      </div>
    </div>
  );
}
