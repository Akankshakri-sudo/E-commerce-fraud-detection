import React, { useEffect, useState } from 'react';
import api from '../services/api';
import DataTable from '../components/DataTable';
import LoadingSpinner from '../components/LoadingSpinner';
import { Package, Layers, Award } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts';

const ProductAnalytics = () => {
  const [products, setProducts] = useState([]);
  const [brandStats, setBrandStats] = useState([]);
  const [pagination, setPagination] = useState({ page: 1, total_pages: 1, total: 0 });
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const fetchProducts = async () => {
    setLoading(true);
    try {
      const [prodRes, brandRes] = await Promise.all([
        api.get('/products/returns', { params: { page, page_size: 20 } }),
        api.get('/products/brand-stats'),
      ]);
      setProducts(prodRes.data.data);
      setPagination(prodRes.data.pagination);
      setBrandStats(brandRes.data);
    } catch (err) {
      console.error('Failed to load product analytics:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProducts();
  }, [page]);

  const columns = [
    { header: 'Product ID', accessor: 'product_id', cell: (p) => <span className="font-mono font-semibold text-blue-400">{p.product_id}</span> },
    { header: 'Product Name', accessor: 'product_name', cell: (p) => <span className="font-semibold text-slate-200">{p.product_name || p.product_id}</span> },
    { header: 'Category', accessor: 'category' },
    { header: 'Brand', accessor: 'brand' },
    { header: 'Total Returns', accessor: 'returns_count', cell: (p) => <span className="font-bold text-slate-100">{p.returns_count}</span> },
    {
      header: 'Mismatch Count',
      accessor: 'mismatch_count',
      cell: (p) => (
        <span className={p.mismatch_count > 0 ? 'font-bold text-amber-400 bg-amber-500/10 px-2 py-0.5 rounded border border-amber-500/20' : 'text-slate-400'}>
          {p.mismatch_count}
        </span>
      ),
    },
    {
      header: 'Total Refund Value',
      accessor: 'total_refund',
      cell: (p) => `₹${p.total_refund?.toLocaleString()}`,
    },
    {
      header: 'Avg Refund Value',
      accessor: 'avg_refund',
      cell: (p) => `₹${Math.round(p.avg_refund)?.toLocaleString()}`,
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-100">Product Return Analytics</h2>
        <p className="text-xs text-slate-400">Identify high-return products, mismatch hot spots, and brand return trends</p>
      </div>

      {/* Brand Return Patterns Chart */}
      <div className="bg-slate-800/80 p-5 rounded-xl border border-slate-700/60 shadow-lg">
        <div className="flex items-center space-x-2 mb-4">
          <Award className="w-4 h-4 text-purple-400" />
          <h3 className="font-bold text-slate-200 text-sm">Top Returned Brands & Product Mismatch Rates</h3>
        </div>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={brandStats}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
              <XAxis dataKey="brand" stroke="#94a3b8" fontSize={11} />
              <YAxis stroke="#94a3b8" fontSize={11} />
              <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px' }} />
              <Legend wrapperStyle={{ fontSize: '11px' }} />
              <Bar dataKey="returns_count" name="Total Returns" fill="#a855f7" radius={[4, 4, 0, 0]} />
              <Bar dataKey="mismatch_count" name="Mismatches" fill="#fbbf24" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Products Table */}
      <DataTable
        columns={columns}
        data={products}
        pagination={pagination}
        onPageChange={setPage}
        loading={loading}
      />
    </div>
  );
};

export default ProductAnalytics;
