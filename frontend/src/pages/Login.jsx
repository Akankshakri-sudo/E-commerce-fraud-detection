import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { ShieldAlert, KeyRound, UserCheck } from 'lucide-react';

const Login = () => {
  const [username, setUsername] = useState('analyst');
  const [password, setPassword] = useState('analyst123');
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await login(username, password);
      navigate('/');
    } catch (err) {
      setError(err.response?.data?.detail || 'Invalid username or password.');
    } finally {
      setLoading(false);
    }
  };

  const handleQuickLogin = async (u, p) => {
    setUsername(u);
    setPassword(p);
    setLoading(true);
    setError(null);
    try {
      await login(u, p);
      navigate('/');
    } catch (err) {
      setError(err.response?.data?.detail || 'Quick login failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-slate-900 border border-slate-800 rounded-2xl shadow-2xl p-8">
        <div className="text-center mb-8">
          <div className="w-14 h-14 bg-blue-600 rounded-2xl flex items-center justify-center mx-auto mb-4 shadow-lg shadow-blue-500/20">
            <ShieldAlert className="w-8 h-8 text-white" />
          </div>
          <h2 className="text-xl font-bold text-slate-100">Return Fraud Platform</h2>
          <p className="text-xs text-slate-400 mt-1">E-Commerce Risk Analytics & Investigation</p>
        </div>

        {error && (
          <div className="bg-rose-500/10 border border-rose-500/30 text-rose-400 text-xs p-3 rounded-lg mb-6">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1">
              Username
            </label>
            <input
              type="text"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full bg-slate-800 border border-slate-700 text-slate-100 text-sm px-4 py-2.5 rounded-lg focus:outline-none focus:border-blue-500"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1">
              Password
            </label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full bg-slate-800 border border-slate-700 text-slate-100 text-sm px-4 py-2.5 rounded-lg focus:outline-none focus:border-blue-500"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full bg-blue-600 hover:bg-blue-500 text-white font-semibold text-sm py-2.5 rounded-lg shadow-lg shadow-blue-600/20 transition disabled:opacity-50"
          >
            {loading ? 'Authenticating...' : 'Sign In'}
          </button>
        </form>

        <div className="mt-8 pt-6 border-t border-slate-800">
          <p className="text-xs text-slate-400 text-center font-medium mb-3">Quick Demo Logins</p>
          <div className="grid grid-cols-3 gap-2">
            <button
              onClick={() => handleQuickLogin('admin', 'admin123')}
              className="bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs py-2 px-2 rounded-lg text-slate-300 transition text-center"
            >
              <UserCheck className="w-3.5 h-3.5 text-blue-400 mx-auto mb-1" />
              <span className="block font-medium text-[11px]">Admin</span>
            </button>
            <button
              onClick={() => handleQuickLogin('analyst', 'analyst123')}
              className="bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs py-2 px-2 rounded-lg text-slate-300 transition text-center"
            >
              <KeyRound className="w-3.5 h-3.5 text-emerald-400 mx-auto mb-1" />
              <span className="block font-medium text-[11px]">Analyst</span>
            </button>
            <button
              onClick={() => handleQuickLogin('investigator', 'investigator123')}
              className="bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs py-2 px-2 rounded-lg text-slate-300 transition text-center"
            >
              <ShieldAlert className="w-3.5 h-3.5 text-amber-400 mx-auto mb-1" />
              <span className="block font-medium text-[11px]">Investigator</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Login;
