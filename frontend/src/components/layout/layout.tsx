import { useState } from "react";
import { Outlet, NavLink, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import { useStickyHeader } from "@/hooks/useStickyHeader";
import "../../style.css";

export default function MainLayout() {
  const { isScrolled } = useStickyHeader();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);

  const closeMenu = () => {
    setMenuOpen(false);
  };

  const handleLogout = () => {
    setMenuOpen(false);
    logout();
    navigate("/");
  };

  const isHome = pathname === "/";
  const isFarmManagement = pathname === "/farms";

  return (
    <>
      <header
        className={`topbar ${isHome ? "home-topbar" : ""} ${isScrolled ? "is-scrolled" : ""}`}
      >
        <div className="topbar-inner">
          <div className="brand">
            <img
              src="/assets/images/logo2.svg"
              alt="Logo"
              className="aboutLogo"
            />
          </div>

          <button
            type="button"
            className="menu-toggle"
            onClick={() => setMenuOpen(!menuOpen)}
            aria-label="Toggle navigation menu"
            aria-expanded={menuOpen}
          >
            {menuOpen ? "✕" : "☰"}
          </button>
          <nav className={`nav ${menuOpen ? "nav-open" : ""}`}>
            <NavLink
              to="/"
              onClick={closeMenu}
              className={({ isActive }) =>
                `nav-link ${isActive ? "active" : ""}`
              }
            >
              Home
            </NavLink>
            <NavLink
              to="/recommendation"
              onClick={closeMenu}
              className={({ isActive }) =>
                `nav-link ${isActive ? "active" : ""}`
              }
            >
              Recommendations
            </NavLink>
            <NavLink
              to="/calculator"
              onClick={closeMenu}
              className={({ isActive }) =>
                `nav-link ${isActive ? "active" : ""}`
              }
            >
              Calculator
            </NavLink>
            <NavLink
              to="/profile"
              onClick={closeMenu}
              className={({ isActive }) =>
                `nav-link ${isActive ? "active" : ""}`
              }
            >
              Profile
            </NavLink>
            <NavLink
              to="/species"
              onClick={closeMenu}
              className={({ isActive }) =>
                `nav-link ${isActive ? "active" : ""}`
              }
            >
              Species
            </NavLink>
          </nav>
          <div className={`actions ${menuOpen ? "actions-open" : ""}`}>
            {user ? (
              <div className="user-info">
                <span>Welcome, {user.name}</span>
                {/* Conditionally render the Admin button */}
                {user.role === "admin" && (
                  <NavLink
                    to="/admin"
                    onClick={closeMenu}
                    className="admin-panel-btn"
                  >
                    Admin Panel
                  </NavLink>
                )}
                <button onClick={handleLogout} className="logout-btn">
                  Logout
                </button>
              </div>
            ) : (
              <div className="auth-actions">
                <NavLink to="/login" onClick={closeMenu} className="login-btn">
                  Login
                </NavLink>
                <NavLink
                  to="/register"
                  onClick={closeMenu}
                  className="login-btn"
                >
                  Register
                </NavLink>
              </div>
            )}
          </div>
        </div>
      </header>

      <main>
        <Outlet />
      </main>

      {!isFarmManagement && (
        <>
          <img
            src="/assets/images/footer-growth-right.svg"
            alt=""
            className={`footer-decoration ${isHome ? "" : "inner-footer-decoration"}`}
            aria-hidden="true"
          />

          <footer className="site-footer">
            <div className="footer-inner">
              <div className="footer-col footer-brand">
                <img
                  src="/assets/images/logo2.svg"
                  alt="Logo"
                  className="aboutLogo"
                />
                <div className="product">
                  <div className="product-title">
                    Planting Optimisation Tool
                  </div>
                  <p className="product-desc">
                    The tool helps farmers and agronomists optimise farm
                    species, soil, and sapling recommendations for maximum yield
                    and sustainability.
                  </p>
                </div>
              </div>
              <div className="footer-col">
                <ul className="footer-links">
                  <li>
                    <NavLink to="/">Home</NavLink>
                  </li>
                  <li>
                    <NavLink to="/recommendation">Recommendations</NavLink>
                  </li>
                  <li>
                    <NavLink to="/calculator">Calculator</NavLink>
                  </li>
                  <li>
                    <NavLink to="/profile">Profile</NavLink>
                  </li>

                  <li>
                    <NavLink to="/species">Species</NavLink>
                  </li>
                </ul>
              </div>
            </div>
          </footer>
        </>
      )}
    </>
  );
}
