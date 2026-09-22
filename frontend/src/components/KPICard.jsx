import React from 'react';

const KPICard = ({ title, value, subtext, icon: Icon, color = 'blue' }) => {
  const borderColors = {
    blue: 'border-blue-500/30 hover:border-blue-500/60',
    amber: 'border-amber-500/30 hover:border-amber-500/60',
    rose: 'border-rose-500/30 hover:border-rose-500/60',
    emerald: 'border-emerald-500/30 hover:border-emerald-500/60',
    purple: 'border-purple-500/30 hover:border-purple-500/60',
  };

  const iconBg = {
    blue: 'bg-blue-500/10 text-blue-400',
    amber: 'bg-amber-500/10 text-amber-400',
    rose: 'bg-rose-500/10 text-rose-400',
    emerald: 'bg-emerald-500/10 text-emerald-400',
    purple: 'bg-purple-500/10 text-purple-400',
  };

  return (
    <div className={`bg-slate-800/80 backdrop-blur border ${borderColors[color] || borderColors.blue} p-5 rounded-xl shadow-lg transition-all`}>
      <div className="flex items-center justify-between">
        <div>
          <p className="text-xs font-medium text-slate-400 uppercase tracking-wider">{title}</p>
          <h3 className="text-2xl font-bold text-slate-100 mt-1">{value}</h3>
          {subtext && <p className="text-xs text-slate-400 mt-1">{subtext}</p>}
        </div>
        {Icon && (
          <div className={`p-3 rounded-lg ${iconBg[color] || iconBg.blue}`}>
            <Icon className="w-6 h-6" />
          </div>
        )}
      </div>
    </div>
  );
};

export default KPICard;
