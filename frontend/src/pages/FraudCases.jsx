import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../services/api';
import DataTable from '../components/DataTable';
import FilterBar from '../components/FilterBar';
import RiskBadge from '../components/RiskBadge';
import LoadingSpinner from '../components/LoadingSpinner';
import { ShieldAlert, ArrowRight, CheckCircle2, AlertOctagon, Clock, RefreshCw } from 'lucide-react';

const FraudCases = () => {
  const [data, setData] = useState([]);
  const [pagination, setPagination] = useState({ page: 1, total_pages: 1, total: 0 });
  const [statusCounts, setStatusCounts] = useState({});
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [riskLevel, setRiskLevel] = useState(null);
  const [statusFilter, setStatusFilter] = useState(null);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  const fetchCases = async () => {
    setLoading(true);
    try {
      const params = {
        page,
        page_size: 20,
        search: search || undefined,
        risk_level: riskLevel || undefined,
        status: statusFilter || undefined,
      };
      const [casesRes, countsRes] = await Promise.all([
        api.get('/fraud-cases', { params }),
        api.get('/fraud-cases/status-counts'),
      ]);
      setData(casesRes.data.data);
      setPagination(casesRes.data.pagination);
      setStatusCounts(countsRes.data);
    } catch (err) {
      console.error('Failed to load fraud cases:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCases();
  }, [page, search, riskLevel, statusFilter]);

  const getStatusBadge = (status) => {
    const s = (status || 'PENDING').toUpperCase();
    if (s === 'PENDING') {
      return (
        <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-500/10 text-amber-400 border border-amber-500/20">
          <Clock className="w-3 h-3 mr-1" /> PENDING
        </span>
      );
    }
    if (s === 'UNDER_REVIEW') {
      return (
        <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-500/10 text-blue-400 border border-blue-500/20">
          <RefreshCw className="w-3 h-3 mr-1 animate-spin" /> UNDER REVIEW
        </span>
      );
    }
    if (s === 'CLEARED') {
      return (
        <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
          <CheckCircle2 className="w-3 h-3 mr-1" /> CLEARED
        </span>
      );
    }
    return (
      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-rose-500/10 text-rose-400 border border-rose-500/20">
        <AlertOctagon className="w-3 h-3 mr-1" /> CONFIRMED SUSPICIOUS
      </span>
    );
  };

  const columns = [
    { header: 'Case ID', accessor: 'case_id', cell: (c) => <span className="font-mono font-bold text-slate-200">#{c.case_id}</span> },
    { header: 'Return ID', accessor: 'return_id', cell: (c) => <span className="font-mono text-blue-400 font-semibold">{c.return_id}</span> },
    { header: 'Order ID', accessor: 'order_id', cell: (c) => <span className="font-mono text-slate-400">{c.order_id}</span> },
    { header: 'Customer ID', accessor: 'customer_id', cell: (c) => <span className="font-mono text-slate-400">{c.customer_id}</span> },
    {
      header: 'Mismatch',
      accessor: 'product_mismatch',
      cell: (c) =>
        c.product_mismatch ? (
          <span className="text-amber-400 font-bold bg-amber-500/10 border border-amber-500/30 px-2 py-0.5 rounded text-[10px]">
            MISMATCH
          </span>
        ) : (
          <span className="text-slate-400 text-[11px]">Match</span>
        ),
    },
    {
      header: 'Price Diff',
      accessor: 'price_difference',
      cell: (c) => (c.price_difference > 0 ? `₹${c.price_difference?.toLocaleString()} (${c.price_difference_pct}%)` : '₹0'),
    },
    {
      header: 'Risk Level',
      accessor: 'risk_level',
      cell: (c) => <RiskBadge level={c.risk_level} score={c.risk_score} />,
    },
    {
      header: 'Investigation Status',
      accessor: 'investigation_status',
      cell: (c) => getStatusBadge(c.investigation_status),
    },
    {
      header: 'Action',
      cell: (c) => (
        <button
          onClick={() => navigate(`/cases/${c.case_id}`)}
          className="flex items-center space-x-1 px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold text-xs transition shadow-md shadow-blue-600/20"
        >
          <span>Investigate</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-100">Fraud Case Management Queue</h2>
        <p className="text-xs text-slate-400">Review suspicious return evidence, audit risk signals, and update investigation statuses</p>
      </div>

      {/* Status Summary Banner */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div
          onClick={() => { setStatusFilter(null); setPage(1); }}
          className={`p-4 rounded-xl border cursor-pointer transition ${
            statusFilter === null ? 'bg-blue-600/20 border-blue-500' : 'bg-slate-800/80 border-slate-700/60 hover:bg-slate-800'
          }`}
        >
          <p className="text-[10px] text-slate-400 font-semibold uppercase">Total Cases</p>
          <p className="text-xl font-bold text-slate-100 mt-1">{pagination.total || 0}</p>
        </div>
        <div
          onClick={() => { setStatusFilter('PENDING'); setPage(1); }}
          className={`p-4 rounded-xl border cursor-pointer transition ${
            statusFilter === 'PENDING' ? 'bg-amber-500/20 border-amber-500' : 'bg-slate-800/80 border-slate-700/60 hover:bg-slate-800'
          }`}
        >
          <p className="text-[10px] text-amber-400 font-semibold uppercase">Pending Review</p>
          <p className="text-xl font-bold text-amber-300 mt-1">{statusCounts['PENDING'] || 0}</p>
        </div>
        <div
          onClick={() => { setStatusFilter('UNDER_REVIEW'); setPage(1); }}
          className={`p-4 rounded-xl border cursor-pointer transition ${
            statusFilter === 'UNDER_REVIEW' ? 'bg-blue-500/20 border-blue-500' : 'bg-slate-800/80 border-slate-700/60 hover:bg-slate-800'
          }`}
        >
          <p className="text-[10px] text-blue-400 font-semibold uppercase">Under Review</p>
          <p className="text-xl font-bold text-blue-300 mt-1">{statusCounts['UNDER_REVIEW'] || 0}</p>
        </div>
        <div
          onClick={() => { setStatusFilter('CONFIRMED_SUSPICIOUS'); setPage(1); }}
          className={`p-4 rounded-xl border cursor-pointer transition ${
            statusFilter === 'CONFIRMED_SUSPICIOUS' ? 'bg-rose-500/20 border-rose-500' : 'bg-slate-800/80 border-slate-700/60 hover:bg-slate-800'
          }`}
        >
          <p className="text-[10px] text-rose-400 font-semibold uppercase">Confirmed Suspicious</p>
          <p className="text-xl font-bold text-rose-300 mt-1">{statusCounts['CONFIRMED_SUSPICIOUS'] || 0}</p>
        </div>
      </div>

      <FilterBar
        search={search}
        onSearchChange={(val) => { setSearch(val); setPage(1); }}
        riskLevel={riskLevel}
        onRiskLevelChange={(val) => { setRiskLevel(val); setPage(1); }}
        statusFilter={statusFilter}
        onStatusFilterChange={(val) => { setStatusFilter(val); setPage(1); }}
        onReset={() => { setSearch(''); setRiskLevel(null); setStatusFilter(null); setPage(1); }}
      />

      <DataTable
        columns={columns}
        data={data}
        pagination={pagination}
        onPageChange={setPage}
        loading={loading}
      />
    </div>
  );
};

export default FraudCases;
