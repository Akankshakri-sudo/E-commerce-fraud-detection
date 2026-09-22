import React from 'react';

const LoadingSpinner = ({ label = 'Loading analytics...' }) => {
  return (
    <div className="flex flex-col items-center justify-center py-20">
      <div className="w-10 h-10 border-4 border-blue-500/20 border-t-blue-500 rounded-full animate-spin"></div>
      {label && <p className="text-xs text-slate-400 mt-3 font-medium">{label}</p>}
    </div>
  );
};

export default LoadingSpinner;
