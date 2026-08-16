"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api, EvidenceItem, VideoDetail } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

const PIPELINE_STAGES = [
  "DISCOVER",
  "ACQUIRE",
  "EVIDENCE",
  "SEGMENT",
  "STRUCTURE",
  "BIND EVIDENCE",
  "ENHANCE",
  "VALIDATE",
  "INDEX",
  "PUBLISH",
];

export default function VideoDetailPage() {
  const params = useParams();
  const videoId = params.id as string;

  const [video, setVideo] = useState<VideoDetail | null>(null);
  const [timeline, setTimeline] = useState<EvidenceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [isProcessing, setIsProcessing] = useState(false);
  const [processMessage, setProcessMessage] = useState<string | null>(null);

  useEffect(() => {
    if (videoId) {
      loadVideoData();
    }
  }, [videoId]);

  async function loadVideoData() {
    try {
      setLoading(true);
      setError(null);
      const [vData, tData] = await Promise.all([
        api.getVideoDetail(videoId),
        api.getVideoTimeline(videoId),
      ]);
      setVideo(vData);
      setTimeline(tData);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load video details");
    } finally {
      setLoading(false);
    }
  }

  async function handleTriggerRun() {
    try {
      setIsProcessing(true);
      setProcessMessage(null);
      const res = await api.triggerRun(videoId);
      setProcessMessage(
        `Pipeline triggered successfully! Processing Run ID: ${res.processing_run_id}. Status: ${res.status}`
      );
      loadVideoData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to trigger pipeline");
    } finally {
      setIsProcessing(false);
    }
  }

  function getStageStepClass(index: number, status: string): string {
    const s = status.toUpperCase();
    if (s === "PUBLISHED" || s === "COMPLETED") return "completed";
    if (s === "FAILED" || s === "FAILED_FATAL") return index === 0 ? "failed" : "";
    if (s === "RUNNING") return index <= 4 ? "completed" : index === 5 ? "active" : "";
    return "";
  }

  function formatTime(seconds: number | null): string {
    if (seconds === null || seconds === undefined) return "--:--";
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins.toString().padStart(2, "0")}:${secs.toString().padStart(2, "0")}`;
  }

  if (loading) {
    return <div className="loading-box">Loading video and evidence timeline...</div>;
  }

  if (error || !video) {
    return (
      <div className="alert alert-error">
        <span>{error || "Video not found"}</span>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <div style={{ marginBottom: "0.5rem" }}>
            <Link
              href="/playlists"
              style={{ color: "var(--text-muted)", fontSize: "0.875rem", textDecoration: "none" }}
            >
              ← Back to Videos
            </Link>
          </div>
          <h1 className="page-title">{video.title || "Video Details"}</h1>
          <p className="page-subtitle">
            External ID: <span className="mono">{video.external_video_id}</span> | Duration:{" "}
            <span className="mono">
              {video.duration_seconds
                ? `${Math.floor(video.duration_seconds / 60)}m ${video.duration_seconds % 60}s`
                : "N/A"}
            </span>{" "}
            | Status: <StatusBadge status={video.status} />
          </p>
        </div>
        <div style={{ display: "flex", gap: "0.75rem" }}>
          <a
            href={video.url}
            target="_blank"
            rel="noreferrer"
            className="btn btn-secondary btn-sm"
          >
            Watch Video ↗
          </a>
          <button
            onClick={handleTriggerRun}
            disabled={isProcessing}
            className="btn btn-primary btn-sm"
          >
            {isProcessing ? "Processing Pipeline..." : "Execute Knowledge Compiler"}
          </button>
        </div>
      </div>

      {processMessage && (
        <div className="alert alert-success" style={{ marginBottom: "1.5rem" }}>
          <span>{processMessage}</span>
        </div>
      )}

      {/* 10-Stage Pipeline Visual Stepper */}
      <div className="card" style={{ marginBottom: "2rem" }}>
        <h3
          style={{
            fontSize: "0.75rem",
            textTransform: "uppercase",
            letterSpacing: "0.05em",
            color: "var(--text-muted)",
            marginBottom: "1rem",
          }}
        >
          10-Stage Compilation Lifecycle
        </h3>
        <div className="stepper">
          {PIPELINE_STAGES.map((stage, idx) => {
            const stepClass = getStageStepClass(idx, video.status);
            return (
              <div key={stage} className="step-item">
                <div className={`step-circle ${stepClass}`}>{idx + 1}</div>
                <span className="step-label">{stage}</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Two Column Layout: Evidence Timeline and Packages/Runs */}
      <div className="split-view">
        {/* Left Column: Evidence Timeline */}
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
              Evidence Timeline ({timeline.length} snippets)
            </h2>
            <button
              onClick={loadVideoData}
              className="btn btn-secondary btn-sm"
            >
              Refresh
            </button>
          </div>

          {timeline.length === 0 ? (
            <div className="empty-state" style={{ padding: "2rem" }}>
              <p>No evidence extracted yet. Run the pipeline to extract timestamped transcripts.</p>
            </div>
          ) : (
            <div className="timeline">
              {timeline.map((item) => (
                <div key={item.id} className="timeline-item">
                  <div className="timeline-header">
                    <span className="timestamp-marker">
                      [{formatTime(item.start_seconds)} - {formatTime(item.end_seconds)}]
                    </span>
                    <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                      <span className="badge badge-neutral" style={{ fontSize: "0.6875rem" }}>
                        {item.evidence_type}
                      </span>
                      {item.confidence !== null && (
                        <span
                          className="mono"
                          style={{ fontSize: "0.75rem", color: "var(--text-dim)" }}
                        >
                          Conf: {Math.round(item.confidence * 100)}%
                        </span>
                      )}
                    </div>
                  </div>
                  <p className="timeline-content">{item.content}</p>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right Column: Knowledge Packages and Run History */}
        <div>
          {/* Knowledge Packages */}
          <div className="card" style={{ marginBottom: "1.5rem" }}>
            <h2 className="card-title">Published Knowledge Packages</h2>
            {video.packages.length === 0 ? (
              <div className="empty-state" style={{ padding: "1.5rem" }}>
                <p>No knowledge packages compiled yet.</p>
              </div>
            ) : (
              <div className="table-container">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Ver</th>
                      <th>Status</th>
                      <th>Validation</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {video.packages.map((pkg) => (
                      <tr key={pkg.package_id}>
                        <td className="mono">v{pkg.version}</td>
                        <td>
                          <StatusBadge status={pkg.status} />
                        </td>
                        <td>
                          <StatusBadge status={pkg.validation_status} />
                        </td>
                        <td>
                          <Link
                            href={`/knowledge/${pkg.package_id}`}
                            className="btn btn-secondary btn-sm"
                          >
                            Inspect Package
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Processing Runs History */}
          <div className="card">
            <h2 className="card-title">Processing Run History</h2>
            {video.processing_runs.length === 0 ? (
              <div className="empty-state" style={{ padding: "1.5rem" }}>
                <p>No execution history available.</p>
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
                    {video.processing_runs.map((r) => (
                      <tr key={r.run_id}>
                        <td className="mono" style={{ fontSize: "0.8125rem" }}>
                          {r.run_id.substring(0, 8)}...
                        </td>
                        <td>
                          <StatusBadge status={r.status} />
                        </td>
                        <td style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                          {r.started_at
                            ? new Date(r.started_at).toLocaleTimeString()
                            : "Pending"}
                        </td>
                        <td>
                          <Link
                            href={`/runs/${r.run_id}`}
                            className="btn btn-secondary btn-sm"
                          >
                            View Logs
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
    </div>
  );
}
