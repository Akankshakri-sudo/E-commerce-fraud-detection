import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import api from '../services/api';
import RiskBadge from '../components/RiskBadge';
import LoadingSpinner from '../components/LoadingSpinner';
import {
  ArrowLeft,
  ShieldAlert,
  AlertTriangle,
  User,
  Package,
  CheckCircle2,
  Clock,
  MessageSquare,
  Send,
  FileText,
} from 'lucide-react';

const InvestigationDetail = () => {
  const { caseId } = useParams();
  const navigate = useNavigate();
  const [caseDetail, setCaseDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [newNote, setNewNote] = useState('');
  const [submittingNote, setSubmittingNote] = useState(false);
  const [updatingStatus, setUpdatingStatus] = useState(false);

  const fetchDetail = async () => {
    try {
      const res = await api.get(`/fraud-cases/${caseId}`);
      setCaseDetail(res.data);
    } catch (err) {
      console.error('Failed to load case detail:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDetail();
  }, [caseId]);

  const handleStatusUpdate = async (newStatus) => {
    setUpdatingStatus(true);
    try {
      await api.put(`/fraud-cases/${caseId}/status`, { investigation_status: newStatus });
      await fetchDetail();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to update investigation status.');
    } finally {
      setUpdatingStatus(false);
    }
  };

  const handleAddNote = async (e) => {
    e.preventDefault();
    if (!newNote.trim()) return;
    setSubmittingNote(true);
    try {
      await api.post(`/fraud-cases/${caseId}/notes`, { note: newNote });
      setNewNote('');
      await fetchDetail();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to add note.');
    } finally {
      setSubmittingNote(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading Case Investigation Data..." />;
  if (!caseDetail) return <div className="p-8 text-slate-400">Case not found.</div>;

  const ret = caseDetail.return_details || {};
  const custHistory = caseDetail.customer_history || {};

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      <button
        onClick={() => navigate('/cases')}
        className="flex items-center space-x-2 text-xs font-semibold text-slate-400 hover:text-slate-200 transition"
      >
        <ArrowLeft className="w-4 h-4" />
        <span>Back to Fraud Cases Queue</span>
      </button>

      {/* Header Banner */}
      <div className="bg-slate-800/90 p-6 rounded-2xl border border-slate-700/80 shadow-xl flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-3">
            <h2 className="text-2xl font-bold text-slate-100">Case #{caseDetail.case_id}</h2>
            <RiskBadge level={caseDetail.risk_level} score={caseDetail.risk_score} />
          </div>
          <p className="text-xs text-slate-400 mt-1 font-mono">
            Return ID: <span className="text-blue-400 font-semibold">{caseDetail.return_id}</span> • Order ID: {caseDetail.order_id} • Customer: {caseDetail.customer_id}
          </p>
        </div>

        {/* Status Action Buttons */}
        <div className="flex flex-wrap items-center gap-2">
          <button
            disabled={updatingStatus || caseDetail.investigation_status === 'UNDER_REVIEW'}
            onClick={() => handleStatusUpdate('UNDER_REVIEW')}
            className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-blue-600/20 hover:bg-blue-600 text-blue-300 hover:text-white border border-blue-500/30 transition disabled:opacity-50"
          >
            Mark Under Review
          </button>
          <button
            disabled={updatingStatus || caseDetail.investigation_status === 'CLEARED'}
            onClick={() => handleStatusUpdate('CLEARED')}
            className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600/20 hover:bg-emerald-600 text-emerald-300 hover:text-white border border-emerald-500/30 transition disabled:opacity-50"
          >
            Mark Cleared
          </button>
          <button
            disabled={updatingStatus || caseDetail.investigation_status === 'CONFIRMED_SUSPICIOUS'}
            onClick={() => handleStatusUpdate('CONFIRMED_SUSPICIOUS')}
            className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-rose-600/20 hover:bg-rose-600 text-rose-300 hover:text-white border border-rose-500/30 transition disabled:opacity-50"
          >
            Confirm Suspicious
          </button>
        </div>
      </div>

      {/* Main Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Return Evidence & Product Mismatch */}
        <div className="lg:col-span-2 space-y-6">
          {/* Side-by-Side Product Comparison */}
          <div className="bg-slate-800/80 p-6 rounded-2xl border border-slate-700/60 shadow-lg space-y-4">
            <h3 className="font-bold text-slate-200 text-sm flex items-center space-x-2">
              <Package className="w-4 h-4 text-blue-400" />
              <span>Product Return Evidence Comparison</span>
            </h3>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="bg-slate-900/60 p-4 rounded-xl border border-slate-700/50">
                <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block mb-1">
                  Ordered Product
                </span>
                <p className="font-bold text-slate-100 text-sm">{ret.ordered_product_name || ret.ordered_product_id}</p>
                <p className="text-xs text-slate-400 mt-1 font-mono">ID: {ret.ordered_product_id}</p>
                <p className="text-sm font-semibold text-slate-200 mt-2">Price: ₹{ret.ordered_product_price?.toLocaleString() || 'N/A'}</p>
              </div>

              <div className="bg-slate-900/60 p-4 rounded-xl border border-amber-500/30">
                <span className="text-[10px] font-bold text-amber-400 uppercase tracking-wider block mb-1">
                  Returned Product
                </span>
                <p className="font-bold text-amber-300 text-sm">{ret.returned_product_name || ret.returned_product_id}</p>
                <p className="text-xs text-slate-400 mt-1 font-mono">ID: {ret.returned_product_id}</p>
                <p className="text-sm font-semibold text-slate-200 mt-2">Price: ₹{ret.returned_product_price?.toLocaleString() || 'N/A'}</p>
              </div>
            </div>

            {caseDetail.product_mismatch === 1 && (
              <div className="bg-rose-500/10 border border-rose-500/30 p-4 rounded-xl flex items-center justify-between text-xs">
                <div className="flex items-center space-x-2 text-rose-300">
                  <AlertTriangle className="w-5 h-5 flex-shrink-0 text-rose-400" />
                  <div>
                    <p className="font-bold">Product Mismatch Signal Detected</p>
                    <p className="text-[11px] text-rose-300/80">Returned product differs from ordered product.</p>
                  </div>
                </div>
                <div className="text-right">
                  <p className="text-[10px] text-slate-400 uppercase">Value Difference</p>
                  <p className="text-base font-bold text-rose-400">₹{caseDetail.price_difference?.toLocaleString()} ({caseDetail.price_difference_pct}%)</p>
                </div>
              </div>
            )}
          </div>

          {/* Explainable Risk Reasons */}
          <div className="bg-slate-800/80 p-6 rounded-2xl border border-slate-700/60 shadow-lg space-y-3">
            <h3 className="font-bold text-slate-200 text-sm flex items-center space-x-2">
              <FileText className="w-4 h-4 text-emerald-400" />
              <span>Explainable Risk Signals</span>
            </h3>

            <div className="bg-slate-900/60 p-4 rounded-xl border border-slate-700/40">
              <ul className="space-y-2">
                {caseDetail.reasons && caseDetail.reasons.length > 0 ? (
                  caseDetail.reasons.map((reason, idx) => (
                    <li key={idx} className="flex items-start space-x-2 text-xs text-slate-300">
                      <span className="w-1.5 h-1.5 rounded-full bg-blue-400 mt-1.5 flex-shrink-0" />
                      <span>{reason}</span>
                    </li>
                  ))
                ) : (
                  <li className="text-xs text-slate-400">Standard behavioral risk metrics evaluated.</li>
                )}
              </ul>
            </div>
          </div>
        </div>

        {/* Right Column: Customer History & Investigation Notes */}
        <div className="space-y-6">
          {/* Customer History */}
          <div className="bg-slate-800/80 p-5 rounded-2xl border border-slate-700/60 shadow-lg space-y-3">
            <h3 className="font-bold text-slate-200 text-sm flex items-center space-x-2">
              <User className="w-4 h-4 text-purple-400" />
              <span>Customer History Profile</span>
            </h3>

            <div className="space-y-2 text-xs">
              <div className="flex justify-between py-1 border-b border-slate-700/40">
                <span className="text-slate-400">Customer Name:</span>
                <span className="font-semibold text-slate-200">{ret.customer_name || caseDetail.customer_id}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-700/40">
                <span className="text-slate-400">Location:</span>
                <span className="text-slate-200">{ret.location}, {ret.region}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-700/40">
                <span className="text-slate-400">Total Orders:</span>
                <span className="text-slate-200">{custHistory.total_orders || 0}</span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-700/40">
                <span className="text-slate-400">Total Returns:</span>
                <span className="text-slate-200">{custHistory.total_returns || 0}</span>
              </div>
              <div className="flex justify-between py-1">
                <span className="text-slate-400">Return Rate:</span>
                <span className="font-bold text-amber-400">{custHistory.return_rate ? `${(custHistory.return_rate * 100).toFixed(1)}%` : '0%'}</span>
              </div>
            </div>
          </div>

          {/* Investigation Notes & Timeline */}
          <div className="bg-slate-800/80 p-5 rounded-2xl border border-slate-700/60 shadow-lg space-y-4">
            <h3 className="font-bold text-slate-200 text-sm flex items-center space-x-2">
              <MessageSquare className="w-4 h-4 text-blue-400" />
              <span>Investigator Notes & Timeline</span>
            </h3>

            <div className="space-y-3 max-h-60 overflow-y-auto pr-1">
              {caseDetail.notes && caseDetail.notes.length > 0 ? (
                caseDetail.notes.map((n, i) => (
                  <div key={i} className="bg-slate-900/60 p-3 rounded-xl border border-slate-700/40 text-xs">
                    <div className="flex items-center justify-between text-[10px] text-slate-400 mb-1">
                      <span className="font-bold text-blue-400">{n.author_name}</span>
                      <span>{n.created_at ? new Date(n.created_at).toLocaleString() : ''}</span>
                    </div>
                    <p className="text-slate-300 leading-relaxed">{n.note}</p>
                  </div>
                ))
              ) : (
                <p className="text-xs text-slate-400 italic">No notes added yet.</p>
              )}
            </div>

            {/* Add Note Form */}
            <form onSubmit={handleAddNote} className="space-y-2 pt-2 border-t border-slate-700/60">
              <textarea
                rows={2}
                required
                value={newNote}
                onChange={(e) => setNewNote(e.target.value)}
                placeholder="Add investigation evidence, warehouse photo notes, or escalation notes..."
                className="w-full bg-slate-900 border border-slate-700 text-slate-100 text-xs p-2.5 rounded-xl focus:outline-none focus:border-blue-500"
              />
              <button
                type="submit"
                disabled={submittingNote || !newNote.trim()}
                className="w-full bg-blue-600 hover:bg-blue-500 text-white font-semibold text-xs py-2 rounded-xl flex items-center justify-center space-x-1.5 transition disabled:opacity-50"
              >
                <Send className="w-3.5 h-3.5" />
                <span>{submittingNote ? 'Saving...' : 'Add Note'}</span>
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
};

export default InvestigationDetail;
