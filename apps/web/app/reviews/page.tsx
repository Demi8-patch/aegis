"use client";

import { useEffect, useState } from "react";
import { api, ReviewTask } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

export default function ReviewsPage() {
  const [tasks, setTasks] = useState<ReviewTask[]>([]);
  const [selectedTask, setSelectedTask] = useState<ReviewTask | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("PENDING");

  // Resolution Form
  const [resolutionNotes, setResolutionNotes] = useState("");
  const [reviewerId, setReviewerId] = useState("operator_admin");
  const [isResolving, setIsResolving] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  useEffect(() => {
    loadReviews();
  }, [statusFilter]);

  async function loadReviews() {
    try {
      setLoading(true);
      setError(null);
      const data = await api.listReviews(statusFilter || undefined);
      setTasks(data);
      if (data.length > 0) {
        setSelectedTask(data[0]);
      } else {
        setSelectedTask(null);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load review tasks");
    } finally {
      setLoading(false);
    }
  }

  async function handleResolve(decision: "APPROVED" | "REJECTED" | "RESOLVED") {
    if (!selectedTask) return;

    try {
      setIsResolving(true);
      setSuccessMessage(null);
      const updated = await api.resolveReview(
        selectedTask.id,
        decision,
        reviewerId,
        resolutionNotes
      );
      setSuccessMessage(`Review task ${updated.id.substring(0, 8)} marked as ${decision}.`);
      setResolutionNotes("");
      loadReviews();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to resolve review task");
    } finally {
      setIsResolving(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Operator Review Queue</h1>
          <p className="page-subtitle">
            Inspect flagged, low-confidence, or contradictory knowledge claims before agent indexing
          </p>
        </div>
        <div>
          <button
            onClick={loadReviews}
            className="btn btn-secondary btn-sm"
            disabled={loading}
          >
            Refresh Queue
          </button>
        </div>
      </div>

      {successMessage && (
        <div className="alert alert-success" style={{ marginBottom: "1.5rem" }}>
          <span>{successMessage}</span>
        </div>
      )}

      {error && (
        <div className="alert alert-error" style={{ marginBottom: "1.5rem" }}>
          <span>{error}</span>
        </div>
      )}

      {/* Filter Tabs */}
      <div className="tab-list">
        {["PENDING", "APPROVED", "REJECTED", ""].map((status) => (
          <button
            key={status}
            onClick={() => setStatusFilter(status)}
            className={`tab-btn ${statusFilter === status ? "active" : ""}`}
          >
            {status ? status : "ALL TASKS"}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="loading-box">Loading review tasks...</div>
      ) : tasks.length === 0 ? (
        <div className="empty-state">
          <h3>No review tasks in queue</h3>
          <p>
            {statusFilter === "PENDING"
              ? "All knowledge extractions are validated and grounded."
              : "No tasks matched this status filter."}
          </p>
        </div>
      ) : (
        <div className="split-view">
          {/* Left Column: Task List */}
          <div className="card">
            <h2 className="card-title">Pending Items ({tasks.length})</h2>
            <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem", marginTop: "1rem" }}>
              {tasks.map((t) => {
                const isSelected = selectedTask?.id === t.id;
                return (
                  <div
                    key={t.id}
                    onClick={() => setSelectedTask(t)}
                    style={{
                      padding: "1rem",
                      borderRadius: "6px",
                      border: `1px solid ${
                        isSelected ? "var(--border-focus)" : "var(--border-subtle)"
                      }`,
                      backgroundColor: isSelected
                        ? "var(--bg-surface-raised)"
                        : "var(--bg-surface)",
                      cursor: "pointer",
                      transition: "all 0.15s ease",
                    }}
                  >
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        marginBottom: "0.5rem",
                      }}
                    >
                      <span className="mono" style={{ fontSize: "0.75rem", color: "var(--accent-light)" }}>
                        {t.entity_type} #{t.entity_id.substring(0, 8)}
                      </span>
                      <StatusBadge status={t.status} />
                    </div>
                    <div
                      style={{
                        fontSize: "0.875rem",
                        fontWeight: 600,
                        color: "var(--text-primary)",
                        marginBottom: "0.25rem",
                      }}
                    >
                      {t.reason}
                    </div>
                    <div
                      style={{
                        fontSize: "0.75rem",
                        color: "var(--text-muted)",
                      }}
                    >
                      Created: {t.created_at ? new Date(t.created_at).toLocaleString() : "—"}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Right Column: Side-by-Side Detail & Resolution Panel */}
          {selectedTask && (
            <div className="card">
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "flex-start",
                  marginBottom: "1rem",
                }}
              >
                <div>
                  <h2 className="card-title" style={{ margin: 0 }}>
                    Inspection & Resolution
                  </h2>
                  <div className="mono" style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                    Task ID: {selectedTask.id}
                  </div>
                </div>
                <StatusBadge status={selectedTask.status} />
              </div>

              <div
                style={{
                  backgroundColor: "var(--bg-app)",
                  padding: "1rem",
                  borderRadius: "6px",
                  border: "1px solid var(--border-subtle)",
                  marginBottom: "1.5rem",
                }}
              >
                <div
                  style={{
                    fontSize: "0.75rem",
                    fontWeight: 700,
                    textTransform: "uppercase",
                    color: "var(--status-warning-text)",
                    marginBottom: "0.375rem",
                  }}
                >
                  FLAGGED REASON
                </div>
                <p style={{ fontSize: "0.875rem", color: "var(--text-primary)" }}>
                  {selectedTask.reason}
                </p>
              </div>

              {selectedTask.details && (
                <div style={{ marginBottom: "1.5rem" }}>
                  <div
                    style={{
                      fontSize: "0.75rem",
                      fontWeight: 700,
                      textTransform: "uppercase",
                      color: "var(--text-muted)",
                      marginBottom: "0.5rem",
                    }}
                  >
                    CONTEXT & EVIDENCE PAYLOAD
                  </div>
                  <pre
                    style={{
                      fontSize: "0.8125rem",
                      background: "var(--bg-app)",
                      padding: "1rem",
                      borderRadius: "6px",
                      overflowX: "auto",
                      border: "1px solid var(--border-subtle)",
                      color: "var(--text-secondary)",
                    }}
                  >
                    {JSON.stringify(selectedTask.details, null, 2)}
                  </pre>
                </div>
              )}

              {/* Action Form */}
              <div
                style={{
                  borderTop: "1px solid var(--border-subtle)",
                  paddingTop: "1.5rem",
                }}
              >
                <div className="form-group">
                  <label className="form-label">Reviewer ID</label>
                  <input
                    type="text"
                    value={reviewerId}
                    onChange={(e) => setReviewerId(e.target.value)}
                    className="form-input"
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">Resolution Notes / Operator Remarks</label>
                  <textarea
                    rows={3}
                    placeholder="Enter audit rationale for approval, rejection, or amendment..."
                    value={resolutionNotes}
                    onChange={(e) => setResolutionNotes(e.target.value)}
                    className="form-textarea"
                  />
                </div>

                <div style={{ display: "flex", gap: "0.75rem", marginTop: "1rem" }}>
                  <button
                    onClick={() => handleResolve("APPROVED")}
                    disabled={isResolving}
                    className="btn btn-success"
                    style={{ flex: 1 }}
                  >
                    {isResolving ? "Saving..." : "Approve Claim"}
                  </button>
                  <button
                    onClick={() => handleResolve("REJECTED")}
                    disabled={isResolving}
                    className="btn btn-danger"
                    style={{ flex: 1 }}
                  >
                    {isResolving ? "Saving..." : "Reject Claim"}
                  </button>
                  <button
                    onClick={() => handleResolve("RESOLVED")}
                    disabled={isResolving}
                    className="btn btn-secondary"
                    style={{ flex: 1 }}
                  >
                    {isResolving ? "Saving..." : "Resolve / Amend"}
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
