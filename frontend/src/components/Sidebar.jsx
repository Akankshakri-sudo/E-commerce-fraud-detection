import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  RotateCcw,
  Users,
  ShieldAlert,
  Package,
  Cpu,
} from 'lucide-react';

const Sidebar = () => {
  const navItems = [
    { to: '/', label: 'Executive Dashboard', icon: LayoutDashboard },
    { to: '/returns', label: 'Return Analytics', icon: RotateCcw },
    { to: '/customers', label: 'Customer Risk', icon: Users },
    { to: '/cases', label: 'Fraud Cases', icon: ShieldAlert },
    { to: '/products', label: 'Product Analytics', icon: Package },
    { to: '/model-performance', label: 'Model Performance', icon: Cpu },
  ];

  return (
    <aside className="w-64 bg-slate-800/80 border-r border-slate-700/60 p-4 flex flex-col justify-between hidden md:flex min-h-[calc(100vh-4rem)]">
      <nav className="space-y-1">
        <p className="px-3 text-[10px] font-semibold text-slate-400 uppercase tracking-wider mb-2">
          Navigation
        </p>
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) =>
                `flex items-center space-x-3 px-3 py-2.5 rounded-lg text-xs font-medium transition ${
                  isActive
                    ? 'bg-blue-600 text-white shadow-md shadow-blue-600/20'
                    : 'text-slate-400 hover:text-slate-100 hover:bg-slate-700/50'
                }`
              }
            >
              <Icon className="w-4 h-4" />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      <div className="p-3 bg-slate-900/60 border border-slate-700/40 rounded-xl text-[11px] text-slate-400">
        <p className="font-semibold text-slate-300">Decision-Support System</p>
        <p className="mt-1 text-[10px] leading-relaxed">
          Scores highlight potential risk for review. High risk is not confirmed fraud.
        </p>
      </div>
    </aside>
  );
};

export default Sidebar;
