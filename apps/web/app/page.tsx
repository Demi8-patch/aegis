"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  api,
  DiscoverPlaylistResult,
  KnowledgePackageSummary,
  PlaylistSummary,
  ProcessingRunSummary,
  ReviewTask,
} from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

export default function DashboardPage() {
  const [playlists, setPlaylists] = useState<PlaylistSummary[]>([]);
  const [runs, setRuns] = useState<ProcessingRunSummary[]>([]);
  const [packages, setPackages] = useState<KnowledgePackageSummary[]>([]);
  const [reviews, setReviews] = useState<ReviewTask[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Quick Ingest Form State
  const [ingestUrl, setIngestUrl] = useState("");
  const [isIngesting, setIsIngesting] = useState(false);
  const [ingestResult, setIngestResult] = useState<DiscoverPlaylistResult | null>(null);
  const [ingestError, setIngestError] = useState<string | null>(null);

  useEffect(() => {
    loadDashboardData();
  }, []);

  async function loadDashboardData() {
    try {
      setLoading(true);
      setError(null);
      const [pRes, rRes, kRes, revRes] = await Promise.allSettled([
        api.listPlaylists(10),
        api.listRuns(undefined, undefined, 10),
        api.listPackages(undefined, undefined, 10),
        api.listReviews("PENDING", 10),
      ]);

      if (pRes.status === "fulfilled") setPlaylists(pRes.value);
      if (rRes.status === "fulfilled") setRuns(rRes.value);
      if (kRes.status === "fulfilled") setPackages(kRes.value);
      if (revRes.status === "fulfilled") setReviews(revRes.value);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard data");
    } finally {
      setLoading(false);
    }
  }

  async function handleQuickIngest(e: React.FormEvent) {
    e.preventDefault();
    if (!ingestUrl.trim()) return;

    try {
      setIsIngesting(true);
      setIngestError(null);
      setIngestResult(null);
      const res = await api.discoverPlaylist(ingestUrl.trim());
      setIngestResult(res);
      setIngestUrl("");
      loadDashboardData();
    } catch (err: unknown) {
      setIngestError(err instanceof Error ? err.message : "Failed to ingest playlist");
    } finally {
      setIsIngesting(false);
    }
  }

  const activeRunsCount = runs.filter((r) => r.status === "RUNNING").length;
  const publishedPackagesCount = packages.filter((p) => p.status === "PUBLISHED").length;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Aegis Control Dashboard</h1>
          <p className="page-subtitle">
            Durable Knowledge Compiler — YouTube Ingestion, Verification & Agent Distribution
          </p>
        </div>
        <div>
          <button
            onClick={loadDashboardData}
            className="btn btn-secondary btn-sm"
            disabled={loading}
          >
            {loading ? "Refreshing..." : "Refresh Data"}
          </button>
        </div>
      </div>

      {error && (
        <div className="alert alert-error">
          <span>{error}</span>
        </div>
      )}

      {/* Stats Grid */}
      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-label">Playlists</div>
          <div className="stat-value">{playlists.length}</div>
          <div className="stat-helper">Discovered source playlists</div>
        </div>

        <div className="stat-card">
          <div className="stat-label">Active Runs</div>
          <div className="stat-value">{activeRunsCount}</div>
          <div className="stat-helper">{runs.length} total processing runs</div>
        </div>

        <div className="stat-card">
          <div className="stat-label">Published Packages</div>
          <div className="stat-value">{publishedPackagesCount}</div>
          <div className="stat-helper">Indexed & ready for MCP agents</div>
        </div>

        <div className="stat-card">
          <div className="stat-label">Pending Reviews</div>
          <div className="stat-value">{reviews.length}</div>
          <div className="stat-helper">Flagged or low-confidence claims</div>
        </div>
      </div>

      {/* Quick Ingest Panel */}
      <div className="card" style={{ marginBottom: "2rem" }}>
        <h2 className="card-title">Quick Playlist Ingest</h2>
        <p className="card-description" style={{ marginBottom: "1rem" }}>
          Provide a YouTube playlist URL to discover videos, acquire metadata, and start knowledge compilation.
        </p>

        <form onSubmit={handleQuickIngest} className="form-row">
          <div style={{ flex: 1 }}>
            <input
              type="text"
              placeholder="https://www.youtube.com/playlist?list=PL..."
              value={ingestUrl}
              onChange={(e) => setIngestUrl(e.target.value)}
              className="form-input"
              disabled={isIngesting}
              required
            />
          </div>
          <button
            type="submit"
            className="btn btn-primary"
            disabled={isIngesting || !ingestUrl.trim()}
          >
            {isIngesting ? "Discovering..." : "Discover & Ingest"}
          </button>
        </form>

        {ingestResult && (
          <div className="alert alert-success" style={{ marginTop: "1rem" }}>
            <span>
              Successfully imported playlist! Discovered <strong>{ingestResult.video_count}</strong> videos.{" "}
              <Link
                href={`/playlists/${ingestResult.playlist_id}`}
                style={{ color: "inherit", textDecoration: "underline" }}
              >
                View Playlist
              </Link>
            </span>
          </div>
        )}

        {ingestError && (
          <div className="alert alert-error" style={{ marginTop: "1rem" }}>
            <span>{ingestError}</span>
          </div>
        )}
      </div>

      {/* Pending Reviews Banner if any */}
      {reviews.length > 0 && (
        <div className="alert alert-warning" style={{ marginBottom: "2rem" }}>
          <div>
            <strong>Action Required:</strong> You have {reviews.length} pending items in the operator review queue.{" "}
            <Link
              href="/reviews"
              style={{ color: "inherit", textDecoration: "underline", fontWeight: 600 }}
            >
              Review queue →
            </Link>
          </div>
        </div>
      )}

      {/* Two Column Layout: Recent Runs and Published Packages */}
      <div className="split-view">
        {/* Recent Processing Runs */}
        <div className="card">
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginBottom: "1rem",
            }}
          >
            <h2 className="card-title" style={{ margin: 0 }}>
              Recent Runs
            </h2>
            <Link
              href="/runs"
              className="btn btn-secondary btn-sm"
            >
              View All
            </Link>
          </div>

          {runs.length === 0 ? (
            <div className="empty-state" style={{ padding: "1.5rem" }}>
              <p>No processing runs executed yet.</p>
            </div>
          ) : (
            <div className="table-container">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Run ID</th>
                    <th>Status</th>
                    <th>Started</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {runs.slice(0, 5).map((run) => (
                    <tr key={run.id}>
                      <td className="mono" style={{ fontSize: "0.8125rem" }}>
                        {run.id.substring(0, 8)}...
                      </td>
                      <td>
                        <StatusBadge status={run.status} />
                      </td>
                      <td style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>
                        {run.started_at
                          ? new Date(run.started_at).toLocaleTimeString([], {
                              hour: "2-digit",
                              minute: "2-digit",
                            })
                          : "Pending"}
                      </td>
                      <td>
                        <Link
                          href={`/runs/${run.id}`}
                          className="btn btn-secondary btn-sm"
                        >
                          Details
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Recent Knowledge Packages */}
        <div className="card">
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginBottom: "1rem",
            }}
          >
            <h2 className="card-title" style={{ margin: 0 }}>
              Knowledge Packages
            </h2>
            <Link
              href="/knowledge"
              className="btn btn-secondary btn-sm"
            >
              View All
            </Link>
          </div>

          {packages.length === 0 ? (
            <div className="empty-state" style={{ padding: "1.5rem" }}>
              <p>No knowledge packages compiled yet.</p>
            </div>
          ) : (
            <div className="table-container">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Domain</th>
                    <th>Ver</th>
                    <th>Status</th>
                    <th>Confidence</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {packages.slice(0, 5).map((pkg) => (
                    <tr key={pkg.id}>
                      <td>
                        <strong>
                          {pkg.classification?.domain || "General Knowledge"}
                        </strong>
                      </td>
                      <td className="mono">v{pkg.package_version}</td>
                      <td>
                        <StatusBadge status={pkg.status} />
                      </td>
                      <td className="mono">
                        {pkg.confidence !== null
                          ? `${Math.round(pkg.confidence * 100)}%`
                          : "N/A"}
                      </td>
                      <td>
                        <Link
                          href={`/knowledge/${pkg.id}`}
                          className="btn btn-secondary btn-sm"
                        >
                          View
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
    </div>
  );
}
