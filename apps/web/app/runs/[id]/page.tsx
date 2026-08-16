"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api, ProcessingRunDetail } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

export default function RunDetailPage() {
  const params = useParams();
  const runId = params.id as string;

  const [run, setRun] = useState<ProcessingRunDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isRetrying, setIsRetrying] = useState(false);
  const [retryMessage, setRetryMessage] = useState<string | null>(null);

  useEffect(() => {
    if (runId) {
      loadRun();
    }
  }, [runId]);

  async function loadRun() {
    try {
      setLoading(true);
      setError(null);
      const data = await api.getRunDetail(runId);
      setRun(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load run details");
    } finally {
      setLoading(false);
    }
  }

  async function handleRetry() {
    try {
      setIsRetrying(true);
      setRetryMessage(null);
      const res = await api.retryRun(runId);
      setRetryMessage(`Retry completed! New status: ${res.status}`);
      loadRun();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to retry run");
    } finally {
      setIsRetrying(false);
    }
  }

  if (loading) {
    return <div className="loading-box">Loading run details and stage logs...</div>;
  }

  if (error || !run) {
    return (
      <div className="alert alert-error">
        <span>{error || "Run not found"}</span>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <div style={{ marginBottom: "0.5rem" }}>
            <Link
              href="/runs"
              style={{ color: "var(--text-muted)", fontSize: "0.875rem", textDecoration: "none" }}
            >
              ← Back to Runs
            </Link>
          </div>
          <h1 className="page-title">Run {run.id.substring(0, 13)}...</h1>
          <p className="page-subtitle">
            Video:{" "}
            <Link
              href={`/videos/${run.video_id}`}
              style={{ color: "var(--accent-light)", textDecoration: "none" }}
            >
              {run.video_id}
            </Link>{" "}
            | Status: <StatusBadge status={run.status} />
          </p>
        </div>
        <div style={{ display: "flex", gap: "0.75rem" }}>
          <button
            onClick={handleRetry}
            disabled={isRetrying}
            className="btn btn-primary btn-sm"
          >
            {isRetrying ? "Retrying..." : "Retry Run"}
          </button>
          <button
            onClick={loadRun}
            className="btn btn-secondary btn-sm"
          >
            Refresh
          </button>
        </div>
      </div>

      {retryMessage && (
        <div className="alert alert-success" style={{ marginBottom: "1.5rem" }}>
          <span>{retryMessage}</span>
        </div>
      )}

      {/* Run Metadata Grid */}
      <div className="stats-grid" style={{ marginBottom: "2rem" }}>
        <div className="stat-card">
          <div className="stat-label">Pipeline Version</div>
          <div className="mono" style={{ fontSize: "1.25rem", fontWeight: 700 }}>
            v{run.pipeline_version}
          </div>
          <div className="stat-helper">Schema v{run.schema_version}</div>
        </div>

        <div className="stat-card">
          <div className="stat-label">Source Fingerprint</div>
          <div
            className="mono"
            style={{
              fontSize: "0.8125rem",
              wordBreak: "break-all",
              color: "var(--text-secondary)",
            }}
          >
            {run.source_fingerprint ? run.source_fingerprint.substring(0, 16) + "..." : "None"}
          </div>
          <div className="stat-helper">Content-addressed SHA256</div>
        </div>

        <div className="stat-card">
          <div className="stat-label">Started At</div>
          <div style={{ fontSize: "1.125rem", fontWeight: 600 }}>
            {run.started_at
              ? new Date(run.started_at).toLocaleTimeString()
              : "Not Started"}
          </div>
          <div className="stat-helper">
            {run.started_at ? new Date(run.started_at).toLocaleDateString() : "—"}
          </div>
        </div>

        <div className="stat-card">
          <div className="stat-label">Error Status</div>
          <div style={{ fontSize: "1.125rem", fontWeight: 600 }}>
            {run.error_code ? (
              <span className="badge badge-error">{run.error_code}</span>
            ) : (
              <span className="badge badge-success">CLEAN</span>
            )}
          </div>
          <div className="stat-helper">Exit code / exception code</div>
        </div>
      </div>

      {run.error_detail && (
        <div className="card" style={{ marginBottom: "2rem", borderColor: "var(--status-error-border)" }}>
          <h3 style={{ fontSize: "0.875rem", color: "var(--status-error-text)", marginBottom: "0.5rem" }}>
            ERROR DIAGNOSTICS
          </h3>
          <pre
            style={{
              fontSize: "0.8125rem",
              background: "var(--bg-app)",
              padding: "1rem",
              borderRadius: "4px",
              overflowX: "auto",
              color: "var(--text-primary)",
            }}
          >
            {JSON.stringify(run.error_detail, null, 2)}
          </pre>
        </div>
      )}

      {/* Stage Executions */}
      <div className="card">
        <h2 className="card-title">Stage Execution History ({run.stage_runs.length} stages)</h2>
        <p className="card-description" style={{ marginBottom: "1rem" }}>
          Deterministic stage execution sequence with worker leases, retry counts, and duration metrics.
        </p>

        {run.stage_runs.length === 0 ? (
          <div className="empty-state">
            <p>No stage executions recorded for this run.</p>
          </div>
        ) : (
          <div className="table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Stage Name</th>
                  <th>Ver</th>
                  <th>Status</th>
                  <th>Attempts</th>
                  <th>Worker ID</th>
                  <th>Started</th>
                  <th>Completed</th>
                  <th>Error</th>
                </tr>
              </thead>
              <tbody>
                {run.stage_runs.map((stage) => (
                  <tr key={stage.id}>
                    <td>
                      <strong style={{ color: "var(--text-primary)" }}>
                        {stage.stage_name}
                      </strong>
                    </td>
                    <td className="mono">v{stage.stage_version}</td>
                    <td>
                      <StatusBadge status={stage.status} />
                    </td>
                    <td className="mono">{stage.attempt_count}</td>
                    <td className="mono" style={{ fontSize: "0.75rem", color: "var(--text-dim)" }}>
                      {stage.worker_id || "Unassigned"}
                    </td>
                    <td style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>
                      {stage.started_at
                        ? new Date(stage.started_at).toLocaleTimeString()
                        : "—"}
                    </td>
                    <td style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>
                      {stage.completed_at
                        ? new Date(stage.completed_at).toLocaleTimeString()
                        : "—"}
                    </td>
                    <td>
                      {stage.error_code ? (
                        <span
                          className="badge badge-error"
                          style={{ fontSize: "0.6875rem" }}
                        >
                          {stage.error_code}
                        </span>
                      ) : (
                        <span style={{ color: "var(--text-dim)" }}>—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
