import React, { useEffect, useState } from 'react';
import api from '../services/api';
import DataTable from '../components/DataTable';
import FilterBar from '../components/FilterBar';
import RiskBadge from '../components/RiskBadge';
import LoadingSpinner from '../components/LoadingSpinner';
import Modal from '../components/Modal';
import { User, Eye, ShieldAlert, ShoppingBag, RotateCcw } from 'lucide-react';

const CustomerAnalytics = () => {
  const [data, setData] = useState([]);
  const [pagination, setPagination] = useState({ page: 1, total_pages: 1, total: 0 });
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [riskLevel, setRiskLevel] = useState(null);
  const [loading, setLoading] = useState(true);

  // Selected customer modal
  const [selectedCustomer, setSelectedCustomer] = useState(null);
  const [modalLoading, setModalLoading] = useState(false);

  const fetchCustomers = async () => {
    setLoading(true);
    try {
      const params = {
        page,
        page_size: 20,
        search: search || undefined,
        risk_level: riskLevel || undefined,
      };
      const res = await api.get('/customers', { params });
      setData(res.data.data);
      setPagination(res.data.pagination);
    } catch (err) {
      console.error('Failed to load customers:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCustomers();
  }, [page, search, riskLevel]);

  const handleInspect = async (customerId) => {
    setModalLoading(true);
    try {
      const res = await api.get(`/customers/${customerId}`);
      setSelectedCustomer(res.data);
    } catch (err) {
      console.error('Failed to get customer detail:', err);
    } finally {
      setModalLoading(false);
    }
  };

  const columns = [
    { header: 'Customer ID', accessor: 'customer_id', cell: (c) => <span className="font-mono font-semibold text-blue-400">{c.customer_id}</span> },
    { header: 'Name', accessor: 'name', cell: (c) => <span className="font-semibold text-slate-200">{c.name}</span> },
    { header: 'Region', accessor: 'region' },
    { header: 'Segment', accessor: 'customer_segment' },
    { header: 'Total Orders', accessor: 'total_orders' },
    { header: 'Total Returns', accessor: 'total_returns' },
    {
      header: 'Return Rate',
      accessor: 'return_rate',
      cell: (c) => <span className="font-mono">{c.return_rate ? `${(c.return_rate * 100).toFixed(1)}%` : '0%'}</span>,
    },
    {
      header: 'Product Mismatches',
      accessor: 'product_mismatch_count',
      cell: (c) => (
        <span className={c.product_mismatch_count > 0 ? 'text-amber-400 font-bold' : 'text-slate-400'}>
          {c.product_mismatch_count}
        </span>
      ),
    },
    {
      header: 'Risk Level',
      accessor: 'risk_level',
      cell: (c) => <RiskBadge level={c.risk_level} score={c.risk_score} />,
    },
    {
      header: 'Action',
      cell: (c) => (
        <button
          onClick={() => handleInspect(c.customer_id)}
          className="p-1.5 rounded-lg bg-blue-600/20 hover:bg-blue-600 text-blue-400 hover:text-white transition"
          title="Inspect Customer Profile"
        >
          <Eye className="w-4 h-4" />
        </button>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-100">Customer Risk Analytics</h2>
        <p className="text-xs text-slate-400">Customer-level return frequency, mismatch patterns, and risk rollups</p>
      </div>

      <FilterBar
        search={search}
        onSearchChange={(val) => { setSearch(val); setPage(1); }}
        riskLevel={riskLevel}
        onRiskLevelChange={(val) => { setRiskLevel(val); setPage(1); }}
        onReset={() => { setSearch(''); setRiskLevel(null); setPage(1); }}
      />

      <DataTable
        columns={columns}
        data={data}
        pagination={pagination}
        onPageChange={setPage}
        loading={loading}
      />

      {/* Customer Detail Modal */}
      <Modal
        isOpen={!!selectedCustomer}
        onClose={() => setSelectedCustomer(null)}
        title={`Customer Profile - ${selectedCustomer?.customer?.name} (${selectedCustomer?.customer?.customer_id})`}
      >
        {selectedCustomer && (
          <div className="space-y-6 text-xs text-slate-300">
            {/* Header info */}
            <div className="flex items-center justify-between bg-slate-900/60 p-4 rounded-xl border border-slate-700/50">
              <div className="flex items-center space-x-3">
                <div className="p-2.5 rounded-lg bg-blue-600/20 text-blue-400">
                  <User className="w-6 h-6" />
                </div>
                <div>
                  <p className="font-bold text-slate-100 text-sm">{selectedCustomer.customer.name}</p>
                  <p className="text-slate-400 text-[11px]">{selectedCustomer.customer.email || 'No email registered'} • {selectedCustomer.customer.location}, {selectedCustomer.customer.region}</p>
                </div>
              </div>
              <div>
                <RiskBadge level={selectedCustomer.risk_level} score={selectedCustomer.risk_score} />
              </div>
            </div>

            {/* Feature Stats */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="bg-slate-900/40 p-3 rounded-xl border border-slate-700/40">
                <p className="text-[10px] text-slate-400 uppercase">Total Orders</p>
                <p className="text-lg font-bold text-slate-100 mt-0.5">{selectedCustomer.features?.total_orders || 0}</p>
              </div>
              <div className="bg-slate-900/40 p-3 rounded-xl border border-slate-700/40">
                <p className="text-[10px] text-slate-400 uppercase">Total Returns</p>
                <p className="text-lg font-bold text-slate-100 mt-0.5">{selectedCustomer.features?.total_returns || 0}</p>
              </div>
              <div className="bg-slate-900/40 p-3 rounded-xl border border-slate-700/40">
                <p className="text-[10px] text-slate-400 uppercase">Return Rate</p>
                <p className="text-lg font-bold text-slate-100 mt-0.5">
                  {selectedCustomer.features?.return_rate ? `${(selectedCustomer.features.return_rate * 100).toFixed(1)}%` : '0%'}
                </p>
              </div>
              <div className="bg-slate-900/40 p-3 rounded-xl border border-slate-700/40">
                <p className="text-[10px] text-slate-400 uppercase">Mismatches</p>
                <p className="text-lg font-bold text-amber-400 mt-0.5">{selectedCustomer.features?.product_mismatch_count || 0}</p>
              </div>
            </div>

            {/* Risk Reasons */}
            {selectedCustomer.risk_reasons && (
              <div className="bg-slate-900/40 p-4 rounded-xl border border-slate-700/40">
                <h4 className="font-bold text-slate-200 mb-2">Customer Risk Signals</h4>
                <ul className="list-disc list-inside space-y-1 text-slate-300">
                  {selectedCustomer.risk_reasons.map((r, i) => (
                    <li key={i}>{r}</li>
                  ))}
                </ul>
              </div>
            )}

            {/* Recent Returns Table */}
            <div>
              <h4 className="font-bold text-slate-200 mb-3">Recent Returns History</h4>
              <div className="overflow-x-auto bg-slate-900/40 rounded-xl border border-slate-700/40">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="bg-slate-900/80 text-slate-400 font-semibold border-b border-slate-700/60">
                      <th className="py-2.5 px-3">Return ID</th>
                      <th className="py-2.5 px-3">Date</th>
                      <th className="py-2.5 px-3">Reason</th>
                      <th className="py-2.5 px-3">Refund</th>
                      <th className="py-2.5 px-3">Risk Level</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-700/40">
                    {selectedCustomer.recent_returns?.map((ret, idx) => (
                      <tr key={idx}>
                        <td className="py-2 px-3 font-mono text-blue-400">{ret.return_id}</td>
                        <td className="py-2 px-3">{ret.return_date}</td>
                        <td className="py-2 px-3">{ret.return_reason}</td>
                        <td className="py-2 px-3">₹{ret.refund_amount?.toLocaleString()}</td>
                        <td className="py-2 px-3">
                          <RiskBadge level={ret.risk_level} score={ret.risk_score} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
};

export default CustomerAnalytics;
