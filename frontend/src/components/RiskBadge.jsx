import React from 'react';

const RiskBadge = ({ level, score }) => {
  const normLevel = (level || 'LOW').toUpperCase();
  
  let colorStyle = 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20';
  if (normLevel === 'MEDIUM') {
    colorStyle = 'bg-amber-500/10 text-amber-400 border-amber-500/20';
  } else if (normLevel === 'HIGH') {
    colorStyle = 'bg-rose-500/10 text-rose-400 border-rose-500/20';
  }

  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${colorStyle}`}>
      <span className="w-1.5 h-1.5 rounded-full mr-1.5 bg-current animate-pulse" />
      {normLevel} RISK {score !== undefined && score !== null ? `(${score} pts)` : ''}
    </span>
  );
};

export default RiskBadge;
