"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api, HealthStatus } from "@/lib/api";

export function Navbar() {
  const pathname = usePathname();
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [isConnected, setIsConnected] = useState<boolean | null>(null);

  useEffect(() => {
    async function checkHealth() {
      try {
        const res = await api.getHealth();
        setHealth(res);
        setIsConnected(true);
      } catch {
        setIsConnected(false);
      }
    }
    checkHealth();
    const interval = setInterval(checkHealth, 30000);
    return () => clearInterval(interval);
  }, []);

  const navItems = [
    { label: "Dashboard", href: "/" },
    { label: "Playlists", href: "/playlists" },
    { label: "Runs", href: "/runs" },
    { label: "Reviews", href: "/reviews" },
    { label: "Knowledge", href: "/knowledge" },
    { label: "Retrieval", href: "/search" },
    { label: "Settings", href: "/settings" },
  ];

  return (
    <header className="navbar">
      <div className="navbar-inner">
        <Link href="/" className="navbar-brand">
          <div className="navbar-logo">Æ</div>
          <span>Aegis Operator</span>
        </Link>

        <nav>
          <ul className="navbar-nav">
            {navItems.map((item) => {
              const isActive =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href);
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    className={`nav-link ${isActive ? "active" : ""}`}
                  >
                    {item.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>

        <div className="navbar-status">
          <span
            className={`status-dot ${
              isConnected === false ? "error" : ""
            }`}
          />
          <span>
            {isConnected === true
              ? `API v${health?.version || "1.0"} Online`
              : isConnected === false
              ? "API Disconnected"
              : "Checking API..."}
          </span>
        </div>
      </div>
    </header>
  );
}
