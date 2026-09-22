import React from 'react';
import { useAuth } from '../context/AuthContext';
import { LogOut, User, ShieldAlert } from 'lucide-react';

const Navbar = () => {
  const { user, logout } = useAuth();

  return (
    <header className="h-16 bg-slate-800/90 border-b border-slate-700/60 sticky top-0 z-30 backdrop-blur px-6 flex items-center justify-between">
      <div className="flex items-center space-x-3">
        <div className="w-9 h-9 rounded-lg bg-blue-600 flex items-center justify-center text-white shadow-lg shadow-blue-500/20 font-bold">
          <ShieldAlert className="w-5 h-5 text-white" />
        </div>
        <div>
          <h1 className="font-bold text-slate-100 text-base leading-tight">
            E-Commerce Return Fraud Analytics Platform
          </h1>
          <p className="text-xs text-slate-400">Decision-Support & Case Management</p>
        </div>
      </div>

      <div className="flex items-center space-x-4">
        {user && (
          <div className="flex items-center space-x-3 bg-slate-900/60 px-3 py-1.5 rounded-lg border border-slate-700/50">
            <User className="w-4 h-4 text-blue-400" />
            <div className="text-left text-xs">
              <p className="font-medium text-slate-200">{user.username}</p>
              <span className="text-[10px] text-blue-400 uppercase font-semibold">{user.role}</span>
            </div>
          </div>
        )}

        <button
          onClick={logout}
          className="flex items-center space-x-1.5 text-xs text-slate-400 hover:text-slate-200 bg-slate-700/40 hover:bg-slate-700 px-3 py-1.5 rounded-lg transition"
        >
          <LogOut className="w-4 h-4" />
          <span>Logout</span>
        </button>
      </div>
    </header>
  );
};

export default Navbar;
