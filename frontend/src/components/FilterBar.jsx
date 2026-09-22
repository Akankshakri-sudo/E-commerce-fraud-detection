import React from 'react';
import { Search, Filter, RotateCcw } from 'lucide-react';

const FilterBar = ({
  search,
  onSearchChange,
  riskLevel,
  onRiskLevelChange,
  statusFilter,
  onStatusFilterChange,
  mismatchFilter,
  onMismatchFilterChange,
  onReset,
}) => {
  return (
    <div className="bg-slate-800/80 p-4 rounded-xl border border-slate-700/60 mb-6 flex flex-wrap gap-4 items-center justify-between">
      <div className="flex-1 min-w-[240px] relative">
        <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
        <input
          type="text"
          value={search}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search IDs, names..."
          className="w-full bg-slate-900/80 border border-slate-700 text-slate-200 text-xs pl-9 pr-3 py-2 rounded-lg focus:outline-none focus:border-blue-500"
        />
      </div>

      <div className="flex flex-wrap items-center gap-3">
        {onRiskLevelChange && (
          <select
            value={riskLevel || ''}
            onChange={(e) => onRiskLevelChange(e.target.value || null)}
            className="bg-slate-900/80 border border-slate-700 text-slate-200 text-xs px-3 py-2 rounded-lg focus:outline-none focus:border-blue-500"
          >
            <option value="">All Risk Levels</option>
            <option value="HIGH">HIGH Risk</option>
            <option value="MEDIUM">MEDIUM Risk</option>
            <option value="LOW">LOW Risk</option>
          </select>
        )}

        {onStatusFilterChange && (
          <select
            value={statusFilter || ''}
            onChange={(e) => onStatusFilterChange(e.target.value || null)}
            className="bg-slate-900/80 border border-slate-700 text-slate-200 text-xs px-3 py-2 rounded-lg focus:outline-none focus:border-blue-500"
          >
            <option value="">All Investigation Statuses</option>
            <option value="PENDING">Pending</option>
            <option value="UNDER_REVIEW">Under Review</option>
            <option value="CLEARED">Cleared</option>
            <option value="CONFIRMED_SUSPICIOUS">Confirmed Suspicious</option>
          </select>
        )}

        {onMismatchFilterChange && (
          <select
            value={mismatchFilter === null ? '' : mismatchFilter ? 'true' : 'false'}
            onChange={(e) => {
              const val = e.target.value;
              onMismatchFilterChange(val === '' ? null : val === 'true');
            }}
            className="bg-slate-900/80 border border-slate-700 text-slate-200 text-xs px-3 py-2 rounded-lg focus:outline-none focus:border-blue-500"
          >
            <option value="">All Returns</option>
            <option value="true">Product Mismatches Only</option>
            <option value="false">Matching Returns Only</option>
          </select>
        )}

        {onReset && (
          <button
            onClick={onReset}
            className="flex items-center space-x-1.5 bg-slate-700/50 hover:bg-slate-700 text-slate-300 text-xs px-3 py-2 rounded-lg transition"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>Reset</span>
          </button>
        )}
      </div>
    </div>
  );
};

export default FilterBar;
