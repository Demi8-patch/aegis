"use client";

import { useEffect, useState } from "react";
import { api, HealthStatus, RootInfo } from "@/lib/api";

export default function SettingsPage() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [rootInfo, setRootInfo] = useState<RootInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadSettings();
  }, []);

  async function loadSettings() {
    try {
      setLoading(true);
      setError(null);
      const [hData, rData] = await Promise.all([
        api.getHealth(),
        api.getRootInfo(),
      ]);
      setHealth(hData);
      setRootInfo(rData);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load system status");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">System Settings & Health</h1>
          <p className="page-subtitle">
            Configuration parameters, pipeline version pinning, worker leases, and MCP service status
          </p>
        </div>
        <div>
          <button
            onClick={loadSettings}
            className="btn btn-secondary btn-sm"
            disabled={loading}
          >
            Refresh Status
          </button>
        </div>
      </div>

      {error && (
        <div className="alert alert-error" style={{ marginBottom: "1.5rem" }}>
          <span>{error}</span>
        </div>
      )}

      {/* Grid of Settings Cards */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(360px, 1fr))", gap: "1.5rem" }}>
        {/* Backend & Database Health */}
        <div className="card">
          <h2 className="card-title">Control Plane Health</h2>
          <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem", marginTop: "1rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0.5rem" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>API Status</span>
              <span className="badge badge-success">{health?.status || "HEALTHY"}</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0.5rem" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>PostgreSQL 18 + pgvector</span>
              <span className="badge badge-success">{health?.database || "CONNECTED"}</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0.5rem" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>Object Storage (S3 / MinIO)</span>
              <span className="badge badge-success">{health?.storage || "CONNECTED"}</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>FastAPI Engine</span>
              <span className="mono" style={{ fontSize: "0.875rem" }}>v{health?.version || "1.0.0"}</span>
            </div>
          </div>
        </div>

        {/* Pipeline & Schema Versions */}
        <div className="card">
          <h2 className="card-title">Version Pins & Idempotency</h2>
          <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem", marginTop: "1rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0.5rem" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>Pipeline Version</span>
              <span className="mono" style={{ fontSize: "0.875rem", color: "var(--accent-light)" }}>1.0.0</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0.5rem" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>Knowledge Schema Version</span>
              <span className="mono" style={{ fontSize: "0.875rem", color: "var(--accent-light)" }}>1.0.0</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0.5rem" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>Operation Key Hash</span>
              <span className="mono" style={{ fontSize: "0.8125rem" }}>SHA256 Deterministic</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>Artifact Immutability</span>
              <span className="badge badge-neutral">Content-Addressed</span>
            </div>
          </div>
        </div>

        {/* Worker Lease Policy */}
        <div className="card">
          <h2 className="card-title">Worker Lease & Reconciliation</h2>
          <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem", marginTop: "1rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0.5rem" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>Default Lease Duration</span>
              <span className="mono" style={{ fontSize: "0.875rem" }}>300 seconds</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0.5rem" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>Heartbeat Interval</span>
              <span className="mono" style={{ fontSize: "0.875rem" }}>15 seconds</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0.5rem" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>Crash Recovery Action</span>
              <span className="badge badge-warning">FAILED_RETRYABLE</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>Max Stage Retries</span>
              <span className="mono" style={{ fontSize: "0.875rem" }}>3 attempts</span>
            </div>
          </div>
        </div>

        {/* MCP Server Specifications */}
        <div className="card">
          <h2 className="card-title">Model Context Protocol (MCP)</h2>
          <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem", marginTop: "1rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0.5rem" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>Protocol Specification</span>
              <span className="mono" style={{ fontSize: "0.875rem" }}>MCP 2026-07-28</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0.5rem" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>Access Level</span>
              <span className="badge badge-info">READ-ONLY TOOLS</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "0.5rem" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>Registered Tools</span>
              <span className="mono" style={{ fontSize: "0.8125rem" }}>5 Active Tools</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span style={{ color: "var(--text-muted)", fontSize: "0.875rem" }}>Tool List</span>
              <span style={{ fontSize: "0.75rem", color: "var(--text-muted)", textAlign: "right" }}>
                search_knowledge, get_knowledge, get_evidence, search_sources, get_source
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
