import React, { useEffect, useState } from 'react';
import api from '../services/api';
import RiskBadge from '../components/RiskBadge';
import LoadingSpinner from '../components/LoadingSpinner';
import { Cpu, CheckCircle2, AlertCircle, Play, BarChart3, HelpCircle } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

const ModelPerformance = () => {
  const [performance, setPerformance] = useState(null);
  const [loading, setLoading] = useState(true);

  // Interactive Predictor state
  const [testFeatures, setTestFeatures] = useState({
    product_mismatch: 1,
    price_difference_pct: 82,
    days_to_return: 1,
    customer_return_rate: 0.65,
    prev_suspicious_count: 2,
    refund_amount: 15000,
    ordered_product_price: 18000,
    customer_account_age_days: 120,
  });
  const [predictionResult, setPredictionResult] = useState(null);
  const [predicting, setPredicting] = useState(false);

  useEffect(() => {
    const fetchPerformance = async () => {
      try {
        const res = await api.get('/fraud/performance');
        setPerformance(res.data);
      } catch (err) {
        console.error('Failed to load model performance metrics:', err);
      } finally {
        setLoading(false);
      }
    };
    fetchPerformance();
  }, []);

  const handlePredict = async (e) => {
    e.preventDefault();
    setPredicting(true);
    try {
      const res = await api.post('/fraud/predict', { features: testFeatures });
      setPredictionResult(res.data);
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to generate prediction.');
    } finally {
      setPredicting(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading ML Model Evaluation Metrics..." />;

  const bestModel = performance?.best_model;
  const models = performance?.models || [];
  const featureImportances = bestModel?.feature_importances || [];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-100">Machine Learning Model Performance & Diagnostics</h2>
        <p className="text-xs text-slate-400">Baseline vs Random Forest evaluation, feature importance, and interactive dual-engine inference</p>
      </div>

      {/* Model Performance Comparison Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {models.map((m, idx) => (
          <div
            key={idx}
            className={`p-6 rounded-2xl border shadow-lg ${
              m.model_name === bestModel?.model_name
                ? 'bg-slate-800/90 border-blue-500/80 ring-1 ring-blue-500/30'
                : 'bg-slate-800/60 border-slate-700/60'
            }`}
          >
            <div className="flex items-center justify-between mb-4">
              <div>
                <span className="text-[10px] font-bold text-blue-400 uppercase tracking-wider block">
                  {m.model_name === bestModel?.model_name ? 'Best Model (Selected)' : 'Baseline Model'}
                </span>
                <h3 className="text-lg font-bold text-slate-100 capitalize">{m.model_name.replace('_', ' ')}</h3>
              </div>
              <Cpu className={`w-7 h-7 ${m.model_name === bestModel?.model_name ? 'text-blue-400' : 'text-slate-500'}`} />
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center my-4">
              <div className="bg-slate-900/60 p-2.5 rounded-xl border border-slate-700/40">
                <p className="text-[10px] text-slate-400 uppercase">Precision</p>
                <p className="text-base font-bold text-emerald-400 mt-0.5">{(m.test_precision * 100).toFixed(1)}%</p>
              </div>
              <div className="bg-slate-900/60 p-2.5 rounded-xl border border-slate-700/40">
                <p className="text-[10px] text-slate-400 uppercase">Recall</p>
                <p className="text-base font-bold text-blue-400 mt-0.5">{(m.test_recall * 100).toFixed(1)}%</p>
              </div>
              <div className="bg-slate-900/60 p-2.5 rounded-xl border border-slate-700/40">
                <p className="text-[10px] text-slate-400 uppercase">F1-Score</p>
                <p className="text-base font-bold text-purple-400 mt-0.5">{(m.test_f1 * 100).toFixed(1)}%</p>
              </div>
              <div className="bg-slate-900/60 p-2.5 rounded-xl border border-slate-700/40">
                <p className="text-[10px] text-slate-400 uppercase">ROC-AUC</p>
                <p className="text-base font-bold text-amber-400 mt-0.5">{(m.test_roc_auc * 100).toFixed(1)}%</p>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Label Provenance Disclaimer Box */}
      <div className="bg-slate-800/80 p-5 rounded-xl border border-slate-700/60 flex items-start space-x-3 text-xs text-slate-300">
        <HelpCircle className="w-5 h-5 text-blue-400 flex-shrink-0 mt-0.5" />
        <div>
          <p className="font-bold text-slate-200 mb-1">Model Training Provenance & Rigor</p>
          <p className="leading-relaxed text-slate-400">{performance?.label_provenance}</p>
        </div>
      </div>

      {/* Feature Importance Chart */}
      {featureImportances.length > 0 && (
        <div className="bg-slate-800/80 p-5 rounded-xl border border-slate-700/60 shadow-lg">
          <div className="flex items-center space-x-2 mb-4">
            <BarChart3 className="w-4 h-4 text-blue-400" />
            <h3 className="font-bold text-slate-200 text-sm">Feature Importance Analysis ({bestModel?.model_name})</h3>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={featureImportances} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                <XAxis type="number" stroke="#94a3b8" fontSize={11} />
                <YAxis dataKey="feature" type="category" stroke="#94a3b8" fontSize={11} width={140} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px' }} />
                <Bar dataKey="importance" fill="#38bdf8" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Interactive Risk Predictor Playground */}
      <div className="bg-slate-800/80 p-6 rounded-2xl border border-slate-700/60 shadow-lg space-y-6">
        <div>
          <h3 className="font-bold text-slate-100 text-base">Interactive Dual-Engine Risk Predictor</h3>
          <p className="text-xs text-slate-400">Test real-time returns through both the explainable Rule Engine and Machine Learning classifier</p>
        </div>

        <form onSubmit={handlePredict} className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4 text-xs">
          <div>
            <label className="block text-slate-400 mb-1">Product Mismatch</label>
            <select
              value={testFeatures.product_mismatch}
              onChange={(e) => setTestFeatures({ ...testFeatures, product_mismatch: parseInt(e.target.value) })}
              className="w-full bg-slate-900 border border-slate-700 text-slate-200 p-2 rounded-lg"
            >
              <option value={1}>Yes (Mismatch = 1)</option>
              <option value={0}>No (Match = 0)</option>
            </select>
          </div>

          <div>
            <label className="block text-slate-400 mb-1">Price Gap (%)</label>
            <input
              type="number"
              value={testFeatures.price_difference_pct}
              onChange={(e) => setTestFeatures({ ...testFeatures, price_difference_pct: parseFloat(e.target.value) })}
              className="w-full bg-slate-900 border border-slate-700 text-slate-200 p-2 rounded-lg"
            />
          </div>

          <div>
            <label className="block text-slate-400 mb-1">Days to Return</label>
            <input
              type="number"
              value={testFeatures.days_to_return}
              onChange={(e) => setTestFeatures({ ...testFeatures, days_to_return: parseInt(e.target.value) })}
              className="w-full bg-slate-900 border border-slate-700 text-slate-200 p-2 rounded-lg"
            />
          </div>

          <div>
            <label className="block text-slate-400 mb-1">Customer Return Rate</label>
            <input
              type="number"
              step="0.05"
              value={testFeatures.customer_return_rate}
              onChange={(e) => setTestFeatures({ ...testFeatures, customer_return_rate: parseFloat(e.target.value) })}
              className="w-full bg-slate-900 border border-slate-700 text-slate-200 p-2 rounded-lg"
            />
          </div>

          <div>
            <label className="block text-slate-400 mb-1">Prev Suspicious Returns</label>
            <input
              type="number"
              value={testFeatures.prev_suspicious_count}
              onChange={(e) => setTestFeatures({ ...testFeatures, prev_suspicious_count: parseInt(e.target.value) })}
              className="w-full bg-slate-900 border border-slate-700 text-slate-200 p-2 rounded-lg"
            />
          </div>

          <div>
            <label className="block text-slate-400 mb-1">Refund Amount (₹)</label>
            <input
              type="number"
              value={testFeatures.refund_amount}
              onChange={(e) => setTestFeatures({ ...testFeatures, refund_amount: parseFloat(e.target.value) })}
              className="w-full bg-slate-900 border border-slate-700 text-slate-200 p-2 rounded-lg"
            />
          </div>

          <div>
            <label className="block text-slate-400 mb-1">Ordered Product Price (₹)</label>
            <input
              type="number"
              value={testFeatures.ordered_product_price}
              onChange={(e) => setTestFeatures({ ...testFeatures, ordered_product_price: parseFloat(e.target.value) })}
              className="w-full bg-slate-900 border border-slate-700 text-slate-200 p-2 rounded-lg"
            />
          </div>

          <div className="flex items-end">
            <button
              type="submit"
              disabled={predicting}
              className="w-full bg-blue-600 hover:bg-blue-500 text-white font-bold py-2 px-4 rounded-lg flex items-center justify-center space-x-2 transition shadow-lg shadow-blue-600/20"
            >
              <Play className="w-4 h-4" />
              <span>{predicting ? 'Scoring...' : 'Run Prediction'}</span>
            </button>
          </div>
        </form>

        {/* Prediction Results Display */}
        {predictionResult && (
          <div className="bg-slate-900/80 p-5 rounded-xl border border-slate-700/60 space-y-4 animate-fade-in text-xs">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {/* Rule Engine Output */}
              <div className="bg-slate-800/60 p-4 rounded-xl border border-slate-700/50">
                <p className="text-[10px] font-bold text-blue-400 uppercase tracking-wider mb-2">Rule-Based Risk Engine</p>
                <div className="flex items-center space-x-3 mb-2">
                  <RiskBadge level={predictionResult.rule_engine?.level} score={predictionResult.rule_engine?.score} />
                </div>
                <p className="text-slate-300 italic mb-2">{predictionResult.rule_engine?.message}</p>
                <ul className="list-disc list-inside space-y-1 text-slate-400">
                  {predictionResult.rule_engine?.reasons?.map((r, idx) => (
                    <li key={idx}>{r}</li>
                  ))}
                </ul>
              </div>

              {/* ML Model Output */}
              {predictionResult.ml_model && (
                <div className="bg-slate-800/60 p-4 rounded-xl border border-slate-700/50">
                  <p className="text-[10px] font-bold text-purple-400 uppercase tracking-wider mb-2">Machine Learning Model</p>
                  <p className="text-lg font-bold text-slate-100 mb-1">
                    Risk Probability: <span className="text-purple-400">{(predictionResult.ml_model.probability * 100).toFixed(1)}%</span>
                  </p>
                  <p className="text-slate-400 mb-3">Classification: <span className="font-semibold text-slate-200">{predictionResult.ml_model.prediction}</span></p>
                  
                  <p className="font-semibold text-slate-300 mb-1">Top Contributing Signals:</p>
                  <ul className="space-y-1">
                    {predictionResult.ml_model.top_signals?.map((sig, idx) => (
                      <li key={idx} className="flex justify-between text-slate-400">
                        <span>{sig.feature}</span>
                        <span className="font-mono text-purple-300">+{sig.contribution}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            <p className="text-[11px] text-slate-400 text-center italic border-t border-slate-800 pt-3">
              {predictionResult.disclaimer}
            </p>
          </div>
        )}
      </div>
    </div>
  );
};

export default ModelPerformance;
