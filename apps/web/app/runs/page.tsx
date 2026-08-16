"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, ProcessingRunSummary } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

export default function RunsPage() {
  const [runs, setRuns] = useState<ProcessingRunSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);

  useEffect(() => {
    loadRuns();
  }, [statusFilter]);

  async function loadRuns() {
    try {
      setLoading(true);
      setError(null);
      const data = await api.listRuns(
        undefined,
        statusFilter ? statusFilter : undefined
      );
      setRuns(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load runs");
    } finally {
      setLoading(false);
    }
  }

  async function handleRetry(runId: string) {
    try {
      setRetryingId(runId);
      setActionMessage(null);
      const res = await api.retryRun(runId);
      setActionMessage(
        `Run retry initiated! Video ID: ${res.video_id}, Status: ${res.status}`
      );
      loadRuns();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to retry run");
    } finally {
      setRetryingId(null);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Processing Runs</h1>
          <p className="page-subtitle">
            Monitor pipeline executions, worker leases, stage transitions, and failure states
          </p>
        </div>
        <div>
          <button
            onClick={loadRuns}
            className="btn btn-secondary btn-sm"
            disabled={loading}
          >
            Refresh
          </button>
        </div>
      </div>

      {actionMessage && (
        <div className="alert alert-success" style={{ marginBottom: "1.5rem" }}>
          <span>{actionMessage}</span>
        </div>
      )}

      {error && (
        <div className="alert alert-error" style={{ marginBottom: "1.5rem" }}>
          <span>{error}</span>
        </div>
      )}

      {/* Filter Tabs */}
      <div className="tab-list">
        {["", "RUNNING", "COMPLETED", "FAILED_RETRYABLE", "FAILED_FATAL"].map(
          (status) => (
            <button
              key={status}
              onClick={() => setStatusFilter(status)}
              className={`tab-btn ${statusFilter === status ? "active" : ""}`}
            >
              {status ? status.replace(/_/g, " ") : "ALL RUNS"}
            </button>
          )
        )}
      </div>

      <div className="card">
        {loading ? (
          <div className="loading-box">Loading processing runs...</div>
        ) : runs.length === 0 ? (
          <div className="empty-state">
            <h3>No runs found</h3>
            <p>No runs matched the selected filter criteria.</p>
          </div>
        ) : (
          <div className="table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Run ID</th>
                  <th>Video ID</th>
                  <th>Pipeline Ver</th>
                  <th>Status</th>
                  <th>Started At</th>
                  <th>Duration</th>
                  <th>Error</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => {
                  let durationStr = "—";
                  if (r.started_at && r.completed_at) {
                    const diffMs =
                      new Date(r.completed_at).getTime() -
                      new Date(r.started_at).getTime();
                    durationStr = `${(diffMs / 1000).toFixed(1)}s`;
                  }

                  return (
                    <tr key={r.id}>
                      <td className="mono" style={{ fontSize: "0.8125rem" }}>
                        <Link
                          href={`/runs/${r.id}`}
                          style={{
                            color: "var(--accent-light)",
                            textDecoration: "none",
                          }}
                        >
                          {r.id.substring(0, 8)}...
                        </Link>
                      </td>
                      <td className="mono" style={{ fontSize: "0.8125rem" }}>
                        <Link
                          href={`/videos/${r.video_id}`}
                          style={{
                            color: "var(--text-secondary)",
                            textDecoration: "none",
                          }}
                        >
                          {r.video_id.substring(0, 8)}...
                        </Link>
                      </td>
                      <td className="mono">v{r.pipeline_version}</td>
                      <td>
                        <StatusBadge status={r.status} />
                      </td>
                      <td style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>
                        {r.started_at
                          ? new Date(r.started_at).toLocaleTimeString()
                          : "Pending"}
                      </td>
                      <td className="mono" style={{ fontSize: "0.8125rem" }}>
                        {durationStr}
                      </td>
                      <td>
                        {r.error_code ? (
                          <span
                            className="badge badge-error"
                            style={{ fontSize: "0.6875rem" }}
                          >
                            {r.error_code}
                          </span>
                        ) : (
                          <span style={{ color: "var(--text-dim)" }}>None</span>
                        )}
                      </td>
                      <td>
                        <div style={{ display: "flex", gap: "0.5rem" }}>
                          <Link
                            href={`/runs/${r.id}`}
                            className="btn btn-secondary btn-sm"
                          >
                            Details
                          </Link>
                          {(r.status === "FAILED_RETRYABLE" ||
                            r.status === "FAILED_FATAL" ||
                            r.status === "PENDING") && (
                            <button
                              onClick={() => handleRetry(r.id)}
                              disabled={retryingId === r.id}
                              className="btn btn-primary btn-sm"
                            >
                              {retryingId === r.id ? "Retrying..." : "Retry"}
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
