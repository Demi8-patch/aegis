"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, DiscoverPlaylistResult, PlaylistSummary } from "@/lib/api";

export default function PlaylistsPage() {
  const [playlists, setPlaylists] = useState<PlaylistSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Ingest form
  const [url, setUrl] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [ingestSuccess, setIngestSuccess] = useState<DiscoverPlaylistResult | null>(null);
  const [ingestError, setIngestError] = useState<string | null>(null);

  useEffect(() => {
    loadPlaylists();
  }, []);

  async function loadPlaylists() {
    try {
      setLoading(true);
      setError(null);
      const data = await api.listPlaylists();
      setPlaylists(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load playlists");
    } finally {
      setLoading(false);
    }
  }

  async function handleIngest(e: React.FormEvent) {
    e.preventDefault();
    if (!url.trim()) return;

    try {
      setIsSubmitting(true);
      setIngestError(null);
      setIngestSuccess(null);
      const res = await api.discoverPlaylist(url.trim());
      setIngestSuccess(res);
      setUrl("");
      loadPlaylists();
    } catch (err: unknown) {
      setIngestError(err instanceof Error ? err.message : "Failed to discover playlist");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Playlists</h1>
          <p className="page-subtitle">
            Manage instructional YouTube playlists and discover their video hierarchies
          </p>
        </div>
      </div>

      {/* Ingest Card */}
      <div className="card" style={{ marginBottom: "2rem" }}>
        <h2 className="card-title">Discover New Playlist</h2>
        <p className="card-description" style={{ marginBottom: "1rem" }}>
          Ingest a YouTube playlist to extract full video catalog and generate transcripts.
        </p>

        <form onSubmit={handleIngest} className="form-row">
          <div style={{ flex: 1 }}>
            <input
              type="text"
              placeholder="https://www.youtube.com/playlist?list=PL..."
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              className="form-input"
              disabled={isSubmitting}
              required
            />
          </div>
          <button
            type="submit"
            className="btn btn-primary"
            disabled={isSubmitting || !url.trim()}
          >
            {isSubmitting ? "Discovering..." : "Discover Playlist"}
          </button>
        </form>

        {ingestSuccess && (
          <div className="alert alert-success" style={{ marginTop: "1rem" }}>
            <span>
              Playlist successfully ingested with {ingestSuccess.video_count} videos.{" "}
              <Link
                href={`/playlists/${ingestSuccess.playlist_id}`}
                style={{ textDecoration: "underline", color: "inherit" }}
              >
                Open Playlist Details →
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

      {/* Playlists Table */}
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
            Imported Playlists ({playlists.length})
          </h2>
          <button
            onClick={loadPlaylists}
            className="btn btn-secondary btn-sm"
            disabled={loading}
          >
            Refresh
          </button>
        </div>

        {error && (
          <div className="alert alert-error">
            <span>{error}</span>
          </div>
        )}

        {loading ? (
          <div className="loading-box">Loading playlists...</div>
        ) : playlists.length === 0 ? (
          <div className="empty-state">
            <h3>No playlists discovered yet</h3>
            <p>Enter a YouTube playlist URL above to begin compiling instructional knowledge.</p>
          </div>
        ) : (
          <div className="table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Title</th>
                  <th>Channel</th>
                  <th>External ID</th>
                  <th>Imported At</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {playlists.map((p) => (
                  <tr key={p.id}>
                    <td>
                      <strong style={{ color: "var(--text-primary)" }}>
                        {p.title || "Untitled Playlist"}
                      </strong>
                      {p.description && (
                        <p
                          style={{
                            fontSize: "0.75rem",
                            color: "var(--text-dim)",
                            marginTop: "0.25rem",
                            maxWidth: "400px",
                            overflow: "hidden",
                            textOverflow: "ellipsis",
                            whiteSpace: "nowrap",
                          }}
                        >
                          {p.description}
                        </p>
                      )}
                    </td>
                    <td>{p.channel_title || "Unknown"}</td>
                    <td className="mono" style={{ fontSize: "0.8125rem" }}>
                      {p.external_playlist_id}
                    </td>
                    <td style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>
                      {p.created_at
                        ? new Date(p.created_at).toLocaleDateString()
                        : "N/A"}
                    </td>
                    <td>
                      <Link
                        href={`/playlists/${p.id}`}
                        className="btn btn-secondary btn-sm"
                      >
                        Inspect Videos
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
