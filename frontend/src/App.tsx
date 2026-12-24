import { ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { hasRole, useAuth } from "./auth";
import { Layout } from "./components/Layout";
import { Loading } from "./components/States";
import { DataQualityPage, HealthPage, SyncLogPage } from "./pages/AdminPages";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { ProductPage } from "./pages/ProductPage";
import { PurchasesPage } from "./pages/PurchasesPage";
import { SaleDetailPage } from "./pages/SaleDetailPage";
import { SalesPage } from "./pages/SalesPage";
import { SyncStatusPage } from "./pages/SyncStatusPage";
import { Role } from "./types";

function Protected({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <Loading />;
  if (!user) return <Navigate to="/login" replace />;
  if (!hasRole(user, roles)) return <Navigate to="/" replace />;
  return <>{children}</>;
}

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<Protected roles={["viewer", "operator", "admin"]}><Layout /></Protected>}>
        <Route index element={<DashboardPage />} />
        <Route path="/products/:id" element={<ProductPage />} />
        <Route path="/sync" element={<Protected roles={["operator", "admin"]}><SyncStatusPage /></Protected>} />
        <Route path="/purchases" element={<Protected roles={["operator", "admin"]}><PurchasesPage /></Protected>} />
        <Route path="/sales" element={<Protected roles={["operator", "admin"]}><SalesPage /></Protected>} />
        <Route path="/sales/:id" element={<Protected roles={["operator", "admin"]}><SaleDetailPage /></Protected>} />
        <Route path="/admin/health" element={<Protected roles={["admin"]}><HealthPage /></Protected>} />
        <Route path="/admin/sync-log" element={<Protected roles={["admin"]}><SyncLogPage /></Protected>} />
        <Route path="/admin/data-quality" element={<Protected roles={["admin"]}><DataQualityPage /></Protected>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
