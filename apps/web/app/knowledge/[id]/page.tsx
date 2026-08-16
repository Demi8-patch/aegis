"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import {
  api,
  KnowledgeItemDetail,
  KnowledgePackageDetail,
} from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

export default function KnowledgePackageDetailPage() {
  const params = useParams();
  const packageId = params.id as string;

  const [pkg, setPkg] = useState<KnowledgePackageDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<string>("ALL");

  // Selected item modal / drawer for resolved evidence inspection
  const [selectedItemId, setSelectedItemId] = useState<string | null>(null);
  const [itemDetail, setItemDetail] = useState<KnowledgeItemDetail | null>(null);
  const [loadingItem, setLoadingItem] = useState(false);

  useEffect(() => {
    if (packageId) {
      loadPackage();
    }
  }, [packageId]);

  async function loadPackage() {
    try {
      setLoading(true);
      setError(null);
      const data = await api.getPackageDetail(packageId);
      setPkg(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load knowledge package");
    } finally {
      setLoading(false);
    }
  }

  async function handleInspectItem(itemId: string) {
    try {
      setSelectedItemId(itemId);
      setLoadingItem(true);
      const item = await api.getItemDetail(itemId);
      setItemDetail(item);
    } catch (err: unknown) {
      console.error("Failed to load item detail:", err);
    } finally {
      setLoadingItem(false);
    }
  }

  if (loading) {
    return <div className="loading-box">Loading knowledge package structure...</div>;
  }

  if (error || !pkg) {
    return (
      <div className="alert alert-error">
        <span>{error || "Package not found"}</span>
      </div>
    );
  }

  const itemTypes = [
    "ALL",
    "CONCEPT",
    "FACT",
    "PROCEDURE",
    "RULE",
    "EXAMPLE",
    "PREREQUISITE",
    "OUTCOME",
    "RELATIONSHIPS",
  ];

  const filteredItems =
    activeTab === "ALL"
      ? pkg.items
      : pkg.items.filter((i) => i.item_type.toUpperCase() === activeTab);

  return (
    <div>
      <div className="page-header">
        <div>
          <div style={{ marginBottom: "0.5rem" }}>
            <Link
              href="/knowledge"
              style={{ color: "var(--text-muted)", fontSize: "0.875rem", textDecoration: "none" }}
            >
              ← Back to Knowledge Packages
            </Link>
          </div>
          <h1 className="page-title">
            {pkg.classification?.domain || "Compiled Knowledge"} (v{pkg.package_version})
          </h1>
          <p className="page-subtitle">
            Video:{" "}
            <Link
              href={`/videos/${pkg.video_id}`}
              style={{ color: "var(--accent-light)", textDecoration: "none" }}
            >
              {pkg.video_id}
            </Link>{" "}
            | Status: <StatusBadge status={pkg.status} /> | Validation:{" "}
            <StatusBadge status={pkg.validation_status} />
          </p>
        </div>
      </div>

      {/* Package Summary Metadata */}
      <div className="card" style={{ marginBottom: "2rem" }}>
        <h2 className="card-title">Executive Summary</h2>
        <p style={{ fontSize: "0.9375rem", color: "var(--text-secondary)", marginBottom: "1rem" }}>
          {pkg.summary?.brief || "No brief summary recorded."}
        </p>

        {pkg.summary?.key_takeaways && pkg.summary.key_takeaways.length > 0 && (
          <div style={{ marginBottom: "1rem" }}>
            <h3
              style={{
                fontSize: "0.75rem",
                textTransform: "uppercase",
                letterSpacing: "0.05em",
                color: "var(--text-muted)",
                marginBottom: "0.5rem",
              }}
            >
              KEY TAKEAWAYS
            </h3>
            <ul style={{ paddingLeft: "1.25rem", color: "var(--text-secondary)", fontSize: "0.875rem" }}>
              {pkg.summary.key_takeaways.map((t, idx) => (
                <li key={idx} style={{ marginBottom: "0.25rem" }}>
                  {t}
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="stats-grid" style={{ marginBottom: 0 }}>
          <div className="stat-card" style={{ padding: "0.75rem 1rem" }}>
            <div className="stat-label">Confidence</div>
            <div className="mono" style={{ fontSize: "1.25rem", fontWeight: 700 }}>
              {pkg.confidence !== null ? `${Math.round(pkg.confidence * 100)}%` : "N/A"}
            </div>
          </div>
          <div className="stat-card" style={{ padding: "0.75rem 1rem" }}>
            <div className="stat-label">Target Audience</div>
            <div style={{ fontSize: "0.875rem", fontWeight: 600, color: "var(--text-primary)" }}>
              {pkg.summary?.target_audience || "Engineers & AI Agents"}
            </div>
          </div>
          <div className="stat-card" style={{ padding: "0.75rem 1rem" }}>
            <div className="stat-label">Difficulty</div>
            <div style={{ fontSize: "0.875rem", fontWeight: 600, color: "var(--text-primary)" }}>
              {pkg.summary?.difficulty_level || "Intermediate"}
            </div>
          </div>
        </div>
      </div>

      {/* Taxonomy Item Filter Tabs */}
      <div className="tab-list">
        {itemTypes.map((type) => (
          <button
            key={type}
            onClick={() => setActiveTab(type)}
            className={`tab-btn ${activeTab === type ? "active" : ""}`}
          >
            {type} (
            {type === "ALL"
              ? pkg.items.length
              : type === "RELATIONSHIPS"
              ? pkg.relationships.length
              : pkg.items.filter((i) => i.item_type.toUpperCase() === type).length}
            )
          </button>
        ))}
      </div>

      {/* Relationships View */}
      {activeTab === "RELATIONSHIPS" ? (
        <div className="card">
          <h2 className="card-title">Knowledge Graph Relationships ({pkg.relationships.length})</h2>
          {pkg.relationships.length === 0 ? (
            <div className="empty-state">
              <p>No semantic relationships declared in this package.</p>
            </div>
          ) : (
            <div className="table-container">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Source Item ID</th>
                    <th>Relationship</th>
                    <th>Target Item ID</th>
                    <th>Confidence</th>
                  </tr>
                </thead>
                <tbody>
                  {pkg.relationships.map((rel) => (
                    <tr key={rel.id}>
                      <td className="mono" style={{ fontSize: "0.8125rem" }}>
                        <button
                          onClick={() => handleInspectItem(rel.source_item_id)}
                          style={{
                            background: "none",
                            border: "none",
                            color: "var(--accent-light)",
                            cursor: "pointer",
                            fontFamily: "inherit",
                          }}
                        >
                          {rel.source_item_id.substring(0, 8)}...
                        </button>
                      </td>
                      <td>
                        <span className="badge badge-info">{rel.relationship_type}</span>
                      </td>
                      <td className="mono" style={{ fontSize: "0.8125rem" }}>
                        <button
                          onClick={() => handleInspectItem(rel.target_item_id)}
                          style={{
                            background: "none",
                            border: "none",
                            color: "var(--accent-light)",
                            cursor: "pointer",
                            fontFamily: "inherit",
                          }}
                        >
                          {rel.target_item_id.substring(0, 8)}...
                        </button>
                      </td>
                      <td className="mono">
                        {rel.confidence !== null
                          ? `${Math.round(rel.confidence * 100)}%`
                          : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      ) : (
        /* Structured Knowledge Items Grid */
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(350px, 1fr))", gap: "1rem" }}>
          {filteredItems.map((item) => (
            <div
              key={item.id}
              className="card"
              style={{
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
              }}
            >
              <div>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    marginBottom: "0.5rem",
                  }}
                >
                  <span className="badge badge-neutral" style={{ fontSize: "0.6875rem" }}>
                    {item.item_type}
                  </span>
                  <div style={{ display: "flex", gap: "0.375rem", alignItems: "center" }}>
                    <StatusBadge status={item.evidence_support} type="support" />
                    {item.confidence !== null && (
                      <span className="mono" style={{ fontSize: "0.75rem", color: "var(--text-dim)" }}>
                        {Math.round(item.confidence * 100)}%
                      </span>
                    )}
                  </div>
                </div>

                <h3 style={{ fontSize: "1rem", fontWeight: 600, color: "var(--text-primary)", marginBottom: "0.5rem" }}>
                  {item.title}
                </h3>

                <pre
                  style={{
                    fontSize: "0.8125rem",
                    background: "var(--bg-app)",
                    padding: "0.75rem",
                    borderRadius: "4px",
                    overflowX: "auto",
                    color: "var(--text-secondary)",
                    maxHeight: "180px",
                    marginBottom: "1rem",
                  }}
                >
                  {JSON.stringify(item.content, null, 2)}
                </pre>
              </div>

              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  borderTop: "1px solid var(--border-subtle)",
                  paddingTop: "0.75rem",
                }}
              >
                <span className="mono" style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                  Evidence refs: {item.evidence_ids?.length || 0}
                </span>
                <button
                  onClick={() => handleInspectItem(item.id)}
                  className="btn btn-secondary btn-sm"
                >
                  Inspect Evidence
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Item Evidence Modal / Drawer */}
      {selectedItemId && (
        <div
          style={{
            position: "fixed",
            top: 0,
            left: 0,
            right: 0,
            bottom: 0,
            backgroundColor: "rgba(0,0,0,0.7)",
            zIndex: 100,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: "1.5rem",
          }}
        >
          <div
            className="card"
            style={{
              maxWidth: "700px",
              width: "100%",
              maxHeight: "85vh",
              overflowY: "auto",
              position: "relative",
            }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                marginBottom: "1rem",
              }}
            >
              <h2 className="card-title" style={{ margin: 0 }}>
                Bound Evidence Inspection
              </h2>
              <button
                onClick={() => setSelectedItemId(null)}
                className="btn btn-secondary btn-sm"
              >
                Close ✕
              </button>
            </div>

            {loadingItem ? (
              <div className="loading-box">Resolving evidence snippets...</div>
            ) : itemDetail ? (
              <div>
                <div style={{ marginBottom: "1rem" }}>
                  <div className="form-label">ITEM TITLE</div>
                  <strong style={{ color: "var(--text-primary)" }}>{itemDetail.title}</strong>
                </div>

                <div style={{ marginBottom: "1.5rem" }}>
                  <div className="form-label">SUPPORT LEVEL</div>
                  <StatusBadge status={itemDetail.evidence_support} />
                </div>

                <h3 className="card-title" style={{ fontSize: "0.9375rem" }}>
                  Source Citations ({itemDetail.evidence.length})
                </h3>

                {itemDetail.evidence.length === 0 ? (
                  <div className="empty-state" style={{ padding: "1.5rem" }}>
                    <p>No direct evidence snippets bound to this item.</p>
                  </div>
                ) : (
                  <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                    {itemDetail.evidence.map((ev) => (
                      <div
                        key={ev.evidence_id}
                        style={{
                          backgroundColor: "var(--bg-app)",
                          padding: "1rem",
                          borderRadius: "6px",
                          border: "1px solid var(--border-subtle)",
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
                          <span className="timestamp-marker">
                            Timestamp: {ev.start_seconds?.toFixed(1) || "0.0"}s - {ev.end_seconds?.toFixed(1) || "0.0"}s
                          </span>
                          <span className="badge badge-neutral" style={{ fontSize: "0.6875rem" }}>
                            {ev.evidence_type}
                          </span>
                        </div>
                        <p style={{ fontSize: "0.875rem", color: "var(--text-secondary)" }}>
                          "{ev.content}"
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <p>Item detail not available.</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
