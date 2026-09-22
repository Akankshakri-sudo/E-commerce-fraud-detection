import React, { useEffect, useState } from 'react';
import api from '../services/api';
import KPICard from '../components/KPICard';
import LoadingSpinner from '../components/LoadingSpinner';
import {
  ShoppingBag,
  RotateCcw,
  ShieldAlert,
  DollarSign,
  AlertTriangle,
  Layers,
  Users,
} from 'lucide-react';
import {
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';

const ExecutiveDashboard = () => {
  const [summary, setSummary] = useState(null);
  const [monthly, setMonthly] = useState([]);
  const [categories, setCategories] = useState([]);
  const [regions, setRegions] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [sumRes, monthRes, catRes, regRes] = await Promise.all([
          api.get('/dashboard/summary'),
          api.get('/dashboard/monthly'),
          api.get('/dashboard/categories'),
          api.get('/dashboard/regions'),
        ]);
        setSummary(sumRes.data);
        setMonthly(monthRes.data);
        setCategories(catRes.data);
        setRegions(regRes.data);
      } catch (err) {
        console.error('Failed to load executive dashboard:', err);
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  if (loading) return <LoadingSpinner label="Loading Executive Analytics..." />;

  const formatCurrency = (val) =>
    new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(val || 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-100">Executive Overview</h2>
          <p className="text-xs text-slate-400">High-level return fraud signals & financial exposure analytics</p>
        </div>
        <div className="bg-amber-500/10 border border-amber-500/30 px-3 py-1.5 rounded-lg text-amber-300 text-xs flex items-center space-x-2">
          <AlertTriangle className="w-4 h-4 flex-shrink-0" />
          <span>Decision-Support System: High score = Investigation recommended.</span>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KPICard
          title="Total Orders"
          value={summary?.total_orders?.toLocaleString()}
          subtext={`Delivered: ${summary?.delivered_orders?.toLocaleString()}`}
          icon={ShoppingBag}
          color="blue"
        />
        <KPICard
          title="Total Returns"
          value={summary?.total_returns?.toLocaleString()}
          subtext={`Return Rate: ${summary?.return_rate_pct}%`}
          icon={RotateCcw}
          color="purple"
        />
        <KPICard
          title="Potentially Suspicious Returns"
          value={summary?.potentially_suspicious_returns?.toLocaleString()}
          subtext={`Suspicious Rate: ${summary?.suspicious_return_rate_pct}%`}
          icon={ShieldAlert}
          color="rose"
        />
        <KPICard
          title="Potential Refund Exposure"
          value={formatCurrency(summary?.potentially_suspicious_refund_exposure)}
          subtext={`High Risk Cases: ${summary?.high_risk_returns}`}
          icon={DollarSign}
          color="amber"
        />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <KPICard
          title="Product Mismatch Returns"
          value={summary?.product_mismatch_returns?.toLocaleString()}
          subtext={`Mismatch Rate: ${summary?.product_mismatch_rate_pct}%`}
          icon={Layers}
          color="amber"
        />
        <KPICard
          title="Average Refund Value"
          value={formatCurrency(summary?.average_return_value)}
          subtext="Per returned item"
          icon={DollarSign}
          color="emerald"
        />
        <KPICard
          title="Total Active Customers"
          value={summary?.total_customers?.toLocaleString()}
          subtext={`Avg Order Value: ${formatCurrency(summary?.average_order_value)}`}
          icon={Users}
          color="blue"
        />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Monthly Trend Chart */}
        <div className="bg-slate-800/80 p-5 rounded-xl border border-slate-700/60 shadow-lg">
          <h3 className="font-bold text-slate-200 text-sm mb-4">Monthly Return & Suspicious Trend</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={monthly}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                <XAxis dataKey="period" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px' }}
                />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Line type="monotone" dataKey="returns_count" name="Total Returns" stroke="#38bdf8" strokeWidth={2} />
                <Line type="monotone" dataKey="suspicious_count" name="Suspicious Returns" stroke="#f43f5e" strokeWidth={2} />
                <Line type="monotone" dataKey="mismatch_count" name="Product Mismatches" stroke="#fbbf24" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Category Return Rate Chart */}
        <div className="bg-slate-800/80 p-5 rounded-xl border border-slate-700/60 shadow-lg">
          <h3 className="font-bold text-slate-200 text-sm mb-4">Category-Wise Return & Mismatch Volume</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={categories}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                <XAxis dataKey="label" stroke="#94a3b8" fontSize={11} />
                <YAxis stroke="#94a3b8" fontSize={11} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px' }}
                />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="returns_count" name="Total Returns" fill="#818cf8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="mismatch_count" name="Mismatches" fill="#fbbf24" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Regional Breakdown Table */}
      <div className="bg-slate-800/80 p-5 rounded-xl border border-slate-700/60 shadow-lg">
        <h3 className="font-bold text-slate-200 text-sm mb-4">Regional Return Patterns</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="bg-slate-900/60 text-slate-400 font-semibold border-b border-slate-700/60">
                <th className="py-2.5 px-4">Region</th>
                <th className="py-2.5 px-4">Returns Count</th>
                <th className="py-2.5 px-4">Return Rate (%)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-700/40 text-slate-300">
              {regions.map((reg, idx) => (
                <tr key={idx} className="hover:bg-slate-700/20">
                  <td className="py-2.5 px-4 font-semibold text-slate-200">{reg.label}</td>
                  <td className="py-2.5 px-4">{reg.returns_count?.toLocaleString()}</td>
                  <td className="py-2.5 px-4 font-mono">{reg.return_rate_pct ? `${reg.return_rate_pct}%` : 'N/A'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default ExecutiveDashboard;
