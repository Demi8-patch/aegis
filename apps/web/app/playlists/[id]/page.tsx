"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api, PlaylistDetail } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

export default function PlaylistDetailPage() {
  const params = useParams();
  const playlistId = params.id as string;

  const [playlist, setPlaylist] = useState<PlaylistDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [triggeringVideoId, setTriggeringVideoId] = useState<string | null>(null);
  const [triggerMessage, setTriggerMessage] = useState<string | null>(null);

  useEffect(() => {
    if (playlistId) {
      loadPlaylist();
    }
  }, [playlistId]);

  async function loadPlaylist() {
    try {
      setLoading(true);
      setError(null);
      const data = await api.getPlaylistDetail(playlistId);
      setPlaylist(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load playlist details");
    } finally {
      setLoading(false);
    }
  }

  async function handleTriggerRun(videoId: string) {
    try {
      setTriggeringVideoId(videoId);
      setTriggerMessage(null);
      const res = await api.triggerRun(videoId);
      setTriggerMessage(
        `Pipeline triggered successfully for video. Run ID: ${res.processing_run_id}`
      );
      loadPlaylist();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to trigger pipeline");
    } finally {
      setTriggeringVideoId(null);
    }
  }

  if (loading) {
    return <div className="loading-box">Loading playlist details...</div>;
  }

  if (error || !playlist) {
    return (
      <div className="alert alert-error">
        <span>{error || "Playlist not found"}</span>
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
              ← Back to Playlists
            </Link>
          </div>
          <h1 className="page-title">{playlist.title || "Playlist Details"}</h1>
          <p className="page-subtitle">
            Channel: <strong>{playlist.channel_title || "Unknown"}</strong> | External ID:{" "}
            <span className="mono">{playlist.external_playlist_id}</span>
          </p>
        </div>
        <div>
          <a
            href={playlist.url}
            target="_blank"
            rel="noreferrer"
            className="btn btn-secondary btn-sm"
          >
            Open in YouTube ↗
          </a>
        </div>
      </div>

      {triggerMessage && (
        <div className="alert alert-success" style={{ marginBottom: "1.5rem" }}>
          <span>{triggerMessage}</span>
        </div>
      )}

      {playlist.description && (
        <div className="card" style={{ marginBottom: "1.5rem" }}>
          <h3 style={{ fontSize: "0.875rem", color: "var(--text-muted)", marginBottom: "0.5rem" }}>
            DESCRIPTION
          </h3>
          <p style={{ fontSize: "0.875rem", color: "var(--text-secondary)", whiteSpace: "pre-line" }}>
            {playlist.description}
          </p>
        </div>
      )}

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
            Member Videos ({playlist.videos.length})
          </h2>
          <button
            onClick={loadPlaylist}
            className="btn btn-secondary btn-sm"
          >
            Refresh
          </button>
        </div>

        {playlist.videos.length === 0 ? (
          <div className="empty-state">
            <p>No videos found in this playlist.</p>
          </div>
        ) : (
          <div className="table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>#</th>
                  <th>Video Title</th>
                  <th>Duration</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {playlist.videos.map((vid) => (
                  <tr key={vid.video_id}>
                    <td className="mono" style={{ width: "40px" }}>
                      {vid.position}
                    </td>
                    <td>
                      <Link
                        href={`/videos/${vid.video_id}`}
                        style={{
                          color: "var(--text-primary)",
                          textDecoration: "none",
                          fontWeight: 600,
                        }}
                      >
                        {vid.title || "Untitled Video"}
                      </Link>
                      <div
                        className="mono"
                        style={{ fontSize: "0.75rem", color: "var(--text-dim)", marginTop: "0.2rem" }}
                      >
                        ID: {vid.external_video_id}
                      </div>
                    </td>
                    <td className="mono" style={{ fontSize: "0.8125rem" }}>
                      {vid.duration_seconds
                        ? `${Math.floor(vid.duration_seconds / 60)}m ${vid.duration_seconds % 60}s`
                        : "N/A"}
                    </td>
                    <td>
                      <StatusBadge status={vid.status} />
                    </td>
                    <td>
                      <div style={{ display: "flex", gap: "0.5rem" }}>
                        <Link
                          href={`/videos/${vid.video_id}`}
                          className="btn btn-secondary btn-sm"
                        >
                          Inspect
                        </Link>
                        <button
                          onClick={() => handleTriggerRun(vid.video_id)}
                          disabled={triggeringVideoId === vid.video_id}
                          className="btn btn-primary btn-sm"
                        >
                          {triggeringVideoId === vid.video_id ? "Running..." : "Process Video"}
                        </button>
                      </div>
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
