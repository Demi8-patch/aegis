"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, KnowledgePackageSummary } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

export default function KnowledgePackagesPage() {
  const [packages, setPackages] = useState<KnowledgePackageSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("");

  useEffect(() => {
    loadPackages();
  }, [statusFilter]);

  async function loadPackages() {
    try {
      setLoading(true);
      setError(null);
      const data = await api.listPackages(
        undefined,
        statusFilter ? statusFilter : undefined
      );
      setPackages(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load knowledge packages");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Knowledge Packages</h1>
          <p className="page-subtitle">
            Immutable, versioned, evidence-bound knowledge structures ready for MCP agent consumption
          </p>
        </div>
        <div>
          <button
            onClick={loadPackages}
            className="btn btn-secondary btn-sm"
            disabled={loading}
          >
            Refresh Packages
          </button>
        </div>
      </div>

      {error && (
        <div className="alert alert-error" style={{ marginBottom: "1.5rem" }}>
          <span>{error}</span>
        </div>
      )}

      {/* Filter Tabs */}
      <div className="tab-list">
        {["", "PUBLISHED", "DRAFT", "ARCHIVED"].map((status) => (
          <button
            key={status}
            onClick={() => setStatusFilter(status)}
            className={`tab-btn ${statusFilter === status ? "active" : ""}`}
          >
            {status ? status : "ALL PACKAGES"}
          </button>
        ))}
      </div>

      <div className="card">
        {loading ? (
          <div className="loading-box">Loading knowledge packages...</div>
        ) : packages.length === 0 ? (
          <div className="empty-state">
            <h3>No knowledge packages found</h3>
            <p>Process a video through the pipeline to compile and publish structured knowledge.</p>
          </div>
        ) : (
          <div className="table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Domain & Tags</th>
                  <th>Version</th>
                  <th>Status</th>
                  <th>Validation</th>
                  <th>Confidence</th>
                  <th>Summary Brief</th>
                  <th>Published</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {packages.map((pkg) => (
                  <tr key={pkg.id}>
                    <td>
                      <strong style={{ color: "var(--text-primary)" }}>
                        {pkg.classification?.domain || "General"}
                      </strong>
                      {pkg.classification?.tags && pkg.classification.tags.length > 0 && (
                        <div style={{ display: "flex", gap: "0.25rem", marginTop: "0.25rem", flexWrap: "wrap" }}>
                          {pkg.classification.tags.map((t) => (
                            <span
                              key={t}
                              className="badge badge-neutral"
                              style={{ fontSize: "0.625rem" }}
                            >
                              {t}
                            </span>
                          ))}
                        </div>
                      )}
                    </td>
                    <td className="mono">v{pkg.package_version}</td>
                    <td>
                      <StatusBadge status={pkg.status} />
                    </td>
                    <td>
                      <StatusBadge status={pkg.validation_status} />
                    </td>
                    <td className="mono">
                      {pkg.confidence !== null
                        ? `${Math.round(pkg.confidence * 100)}%`
                        : "N/A"}
                    </td>
                    <td style={{ fontSize: "0.8125rem", color: "var(--text-secondary)", maxWidth: "300px" }}>
                      {pkg.summary?.brief || "No summary provided"}
                    </td>
                    <td style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>
                      {pkg.published_at
                        ? new Date(pkg.published_at).toLocaleDateString()
                        : "Unpublished"}
                    </td>
                    <td>
                      <Link
                        href={`/knowledge/${pkg.id}`}
                        className="btn btn-secondary btn-sm"
                      >
                        Inspect
                      </Link>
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
