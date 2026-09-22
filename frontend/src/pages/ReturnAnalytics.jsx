import React, { useEffect, useState } from 'react';
import api from '../services/api';
import DataTable from '../components/DataTable';
import FilterBar from '../components/FilterBar';
import RiskBadge from '../components/RiskBadge';
import LoadingSpinner from '../components/LoadingSpinner';
import Modal from '../components/Modal';
import { Eye, Clock, AlertTriangle } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

const ReturnAnalytics = () => {
  const [data, setData] = useState([]);
  const [pagination, setPagination] = useState({ page: 1, total_pages: 1, total: 0 });
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [riskLevel, setRiskLevel] = useState(null);
  const [mismatchFilter, setMismatchFilter] = useState(null);
  const [timing, setTiming] = useState([]);
  const [loading, setLoading] = useState(true);
  
  // Selected return modal
  const [selectedReturn, setSelectedReturn] = useState(null);
  const [modalLoading, setModalLoading] = useState(false);

  const fetchReturns = async () => {
    setLoading(true);
    try {
      const params = {
        page,
        page_size: 20,
        search: search || undefined,
        risk_level: riskLevel || undefined,
        mismatch: mismatchFilter === null ? undefined : mismatchFilter,
      };
      const res = await api.get('/returns', { params });
      setData(res.data.data);
      setPagination(res.data.pagination);
    } catch (err) {
      console.error('Failed to load returns:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReturns();
  }, [page, search, riskLevel, mismatchFilter]);

  useEffect(() => {
    api.get('/analytics/timing').then((res) => setTiming(res.data)).catch(console.error);
  }, []);

  const handleInspect = async (returnId) => {
    setModalLoading(true);
    try {
      const res = await api.get(`/returns/${returnId}`);
      setSelectedReturn(res.data);
    } catch (err) {
      console.error('Failed to get return detail:', err);
    } finally {
      setModalLoading(false);
    }
  };

  const columns = [
    { header: 'Return ID', accessor: 'return_id', cell: (r) => <span className="font-mono font-semibold text-blue-400">{r.return_id}</span> },
    { header: 'Order ID', accessor: 'order_id', cell: (r) => <span className="font-mono text-slate-300">{r.order_id}</span> },
    { header: 'Customer ID', accessor: 'customer_id', cell: (r) => <span className="font-mono text-slate-400">{r.customer_id}</span> },
    { header: 'Return Date', accessor: 'return_date' },
    {
      header: 'Mismatch',
      accessor: 'product_mismatch',
      cell: (r) =>
        r.product_mismatch ? (
          <span className="bg-amber-500/10 text-amber-400 border border-amber-500/30 px-2 py-0.5 rounded text-[10px] font-bold">
            MISMATCH
          </span>
        ) : (
          <span className="text-slate-400 text-[11px]">Match</span>
        ),
    },
    {
      header: 'Refund Amount',
      accessor: 'refund_amount',
      cell: (r) => `₹${r.refund_amount?.toLocaleString()}`,
    },
    {
      header: 'Risk Score',
      accessor: 'risk_score',
      cell: (r) => <RiskBadge level={r.risk_level} score={r.risk_score} />,
    },
    {
      header: 'Action',
      cell: (r) => (
        <button
          onClick={() => handleInspect(r.return_id)}
          className="p-1.5 rounded-lg bg-blue-600/20 hover:bg-blue-600 text-blue-400 hover:text-white transition"
          title="View Return Detail"
        >
          <Eye className="w-4 h-4" />
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-100">Return Analytics</h2>
        <p className="text-xs text-slate-400">Transaction-level return details & product mismatch identification</p>
      </div>

      {/* Return Timing Distribution Chart */}
      <div className="bg-slate-800/80 p-5 rounded-xl border border-slate-700/60 shadow-lg">
        <div className="flex items-center space-x-2 mb-4">
          <Clock className="w-4 h-4 text-blue-400" />
          <h3 className="font-bold text-slate-200 text-sm">Return Interval After Delivery</h3>
        </div>
        <div className="h-48">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={timing}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
              <XAxis dataKey="label" stroke="#94a3b8" fontSize={11} />
              <YAxis stroke="#94a3b8" fontSize={11} />
              <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px' }} />
              <Bar dataKey="returns_count" name="Returns" fill="#38bdf8" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Filter Bar */}
      <FilterBar
        search={search}
        onSearchChange={(val) => { setSearch(val); setPage(1); }}
        riskLevel={riskLevel}
        onRiskLevelChange={(val) => { setRiskLevel(val); setPage(1); }}
        mismatchFilter={mismatchFilter}
        onMismatchFilterChange={(val) => { setMismatchFilter(val); setPage(1); }}
        onReset={() => { setSearch(''); setRiskLevel(null); setMismatchFilter(null); setPage(1); }}
      />

      {/* Data Table */}
      <DataTable
        columns={columns}
        data={data}
        pagination={pagination}
        onPageChange={setPage}
        loading={loading}
      />

      {/* Return Detail Modal */}
      <Modal
        isOpen={!!selectedReturn}
        onClose={() => setSelectedReturn(null)}
        title={`Return Detail - ${selectedReturn?.return_id}`}
      >
        {selectedReturn && (
          <div className="space-y-6 text-xs text-slate-300">
            <div className="flex items-center justify-between bg-slate-900/60 p-4 rounded-xl border border-slate-700/50">
              <div>
                <p className="text-[11px] text-slate-400">Risk Assessment</p>
                <div className="mt-1">
                  <RiskBadge level={selectedReturn.risk_level} score={selectedReturn.risk_score} />
                </div>
              </div>
              <div className="text-right">
                <p className="text-[11px] text-slate-400">Refund Amount</p>
                <p className="text-base font-bold text-slate-100">₹{selectedReturn.refund_amount?.toLocaleString()}</p>
              </div>
            </div>

            {/* Product Side by Side Comparison */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="bg-slate-900/40 p-4 rounded-xl border border-slate-700/40">
                <p className="font-semibold text-slate-400 text-[11px] uppercase mb-2">Ordered Product</p>
                <p className="font-bold text-slate-100 text-sm">{selectedReturn.ordered_product_name || selectedReturn.ordered_product_id}</p>
                <p className="text-slate-400 mt-1">Price: ₹{selectedReturn.ordered_product_price?.toLocaleString() || 'N/A'}</p>
              </div>

              <div className="bg-slate-900/40 p-4 rounded-xl border border-slate-700/40">
                <p className="font-semibold text-slate-400 text-[11px] uppercase mb-2">Returned Product</p>
                <p className="font-bold text-amber-400 text-sm">{selectedReturn.returned_product_name || selectedReturn.returned_product_id}</p>
                <p className="text-slate-400 mt-1">Price: ₹{selectedReturn.returned_product_price?.toLocaleString() || 'N/A'}</p>
              </div>
            </div>

            {selectedReturn.price_difference > 0 && (
              <div className="bg-rose-500/10 border border-rose-500/30 p-3 rounded-xl flex items-center justify-between text-rose-300">
                <div className="flex items-center space-x-2">
                  <AlertTriangle className="w-4 h-4 text-rose-400" />
                  <span>Price Gap Difference</span>
                </div>
                <span className="font-bold text-sm">₹{selectedReturn.price_difference?.toLocaleString()} ({selectedReturn.price_difference_pct}%)</span>
              </div>
            )}

            {/* Reasons List */}
            {selectedReturn.risk_reasons && (
              <div>
                <h4 className="font-bold text-slate-200 mb-2">Contributing Risk Signals</h4>
                <ul className="list-disc list-inside space-y-1 text-slate-300">
                  {selectedReturn.risk_reasons.texts ? (
                    selectedReturn.risk_reasons.texts.map((reason, i) => <li key={i}>{reason}</li>)
                  ) : (
                    <li>Evaluated against standard business rules engine.</li>
                  )}
                </ul>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
};

export default ReturnAnalytics;
