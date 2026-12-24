import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";

export function Layout() {
  const { user, logout } = useAuth();
  if (!user) return null;

  return (
    <div className="app-shell">
      <header className="topbar">
        <NavLink to="/" className="brand">
          Ozon/WB <span>Analytics</span>
        </NavLink>
        <nav className="nav" aria-label="Основная навигация">
          <NavLink to="/" end>
            Dashboard
          </NavLink>
          {user.role !== "viewer" && <NavLink to="/sync">Синхронизация</NavLink>}
          {user.role !== "viewer" && <NavLink to="/purchases">Поступления</NavLink>}
          {user.role !== "viewer" && <NavLink to="/sales">Продажи</NavLink>}
          {user.role === "admin" && (
            <>
              <NavLink to="/admin/health">Health</NavLink>
              <NavLink to="/admin/sync-log">SyncLog</NavLink>
              <NavLink to="/admin/data-quality">Качество</NavLink>
            </>
          )}
        </nav>
        <div className="user-box">
          <span>
            {user.username} · {user.role}
          </span>
          <button className="link-button" onClick={logout}>
            Выйти
          </button>
        </div>
      </header>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
