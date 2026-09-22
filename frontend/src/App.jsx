import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import Navbar from './components/Navbar';
import Sidebar from './components/Sidebar';

import Login from './pages/Login';
import ExecutiveDashboard from './pages/ExecutiveDashboard';
import ReturnAnalytics from './pages/ReturnAnalytics';
import CustomerAnalytics from './pages/CustomerAnalytics';
import FraudCases from './pages/FraudCases';
import InvestigationDetail from './pages/InvestigationDetail';
import ProductAnalytics from './pages/ProductAnalytics';
import ModelPerformance from './pages/ModelPerformance';

const ProtectedLayout = () => {
  const { isAuthenticated, loading } = useAuth();

  if (loading) return null;
  if (!isAuthenticated) return <Navigate to="/login" replace />;

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 flex flex-col">
      <Navbar />
      <div className="flex flex-1">
        <Sidebar />
        <main className="flex-1 p-6 overflow-y-auto">
          <Routes>
            <Route path="/" element={<ExecutiveDashboard />} />
            <Route path="/returns" element={<ReturnAnalytics />} />
            <Route path="/customers" element={<CustomerAnalytics />} />
            <Route path="/cases" element={<FraudCases />} />
            <Route path="/cases/:caseId" element={<InvestigationDetail />} />
            <Route path="/products" element={<ProductAnalytics />} />
            <Route path="/model-performance" element={<ModelPerformance />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </div>
  );
};

const App = () => {
  return (
    <AuthProvider>
      <Router>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/*" element={<ProtectedLayout />} />
        </Routes>
      </Router>
    </AuthProvider>
  );
};

export default App;
