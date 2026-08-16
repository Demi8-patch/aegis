"use client";

import { useState } from "react";
import { api, SearchResponse } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [minConfidence, setMinConfidence] = useState(0.0);
  const [selectedTypes, setSelectedTypes] = useState<string[]>([]);
  const [limit, setLimit] = useState(10);
  const [searchMode, setSearchMode] = useState<"hybrid" | "semantic" | "lexical">("hybrid");

  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<SearchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const availableTypes = [
    "CONCEPT",
    "FACT",
    "PROCEDURE",
    "RULE",
    "EXAMPLE",
    "PREREQUISITE",
    "OUTCOME",
  ];

  function toggleType(type: string) {
    if (selectedTypes.includes(type)) {
      setSelectedTypes(selectedTypes.filter((t) => t !== type));
    } else {
      setSelectedTypes([...selectedTypes, type]);
    }
  }

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;

    try {
      setLoading(true);
      setError(null);
      const res = await api.searchKnowledge(
        query.trim(),
        limit,
        minConfidence,
        selectedTypes.length > 0 ? selectedTypes : undefined
      );
      setResults(res);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Search failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Hybrid Retrieval Playground</h1>
          <p className="page-subtitle">
            Query published knowledge using vector semantic similarity, lexical matching, and evidence ranking
          </p>
        </div>
      </div>

      {/* Search Input & Controls Card */}
      <div className="card" style={{ marginBottom: "2rem" }}>
        <form onSubmit={handleSearch}>
          <div className="form-group" style={{ marginBottom: "1rem" }}>
            <label className="form-label">Search Query</label>
            <div style={{ display: "flex", gap: "0.75rem" }}>
              <input
                type="text"
                placeholder="e.g. What are the requirements for building an idempotent state machine?"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                className="form-input"
                style={{ fontSize: "1rem", padding: "0.75rem 1rem" }}
                required
              />
              <button
                type="submit"
                className="btn btn-primary"
                disabled={loading || !query.trim()}
                style={{ padding: "0.75rem 1.5rem" }}
              >
                {loading ? "Searching..." : "Retrieve Knowledge"}
              </button>
            </div>
          </div>

          {/* Controls: Mode, Types, Slider */}
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
              gap: "1.25rem",
              paddingTop: "1rem",
              borderTop: "1px solid var(--border-subtle)",
            }}
          >
            {/* Mode Toggle */}
            <div>
              <label className="form-label">Retrieval Mode</label>
              <div style={{ display: "flex", gap: "0.25rem" }}>
                {(["hybrid", "semantic", "lexical"] as const).map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    onClick={() => setSearchMode(mode)}
                    className={`btn btn-sm ${
                      searchMode === mode ? "btn-primary" : "btn-secondary"
                    }`}
                    style={{ textTransform: "capitalize" }}
                  >
                    {mode}
                  </button>
                ))}
              </div>
            </div>

            {/* Min Confidence Slider */}
            <div>
              <label className="form-label">
                Min Confidence: <span className="mono">{Math.round(minConfidence * 100)}%</span>
              </label>
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={minConfidence}
                onChange={(e) => setMinConfidence(parseFloat(e.target.value))}
                style={{ width: "100%" }}
              />
            </div>

            {/* Result Limit */}
            <div>
              <label className="form-label">Max Results</label>
              <select
                value={limit}
                onChange={(e) => setLimit(parseInt(e.target.value, 10))}
                className="form-select"
              >
                <option value="5">5 results</option>
                <option value="10">10 results</option>
                <option value="20">20 results</option>
                <option value="50">50 results</option>
              </select>
            </div>
          </div>

          {/* Taxonomy Filters */}
          <div style={{ marginTop: "1rem" }}>
            <label className="form-label">Filter Taxonomy Item Types</label>
            <div style={{ display: "flex", gap: "0.375rem", flexWrap: "wrap" }}>
              {availableTypes.map((type) => {
                const isSelected = selectedTypes.includes(type);
                return (
                  <button
                    key={type}
                    type="button"
                    onClick={() => toggleType(type)}
                    className={`badge ${isSelected ? "badge-info" : "badge-neutral"}`}
                    style={{ cursor: "pointer", border: "1px solid var(--border-default)" }}
                  >
                    {type} {isSelected && "✓"}
                  </button>
                );
              })}
            </div>
          </div>
        </form>
      </div>

      {error && (
        <div className="alert alert-error" style={{ marginBottom: "1.5rem" }}>
          <span>{error}</span>
        </div>
      )}

      {/* Results View */}
      {results && (
        <div>
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginBottom: "1rem",
            }}
          >
            <h2 className="card-title" style={{ margin: 0 }}>
              Retrieved Results ({results.results.length} of {results.total} total hits)
            </h2>
            <span className="mono" style={{ fontSize: "0.8125rem", color: "var(--text-muted)" }}>
              Query: "{results.query}"
            </span>
          </div>

          {results.results.length === 0 ? (
            <div className="empty-state">
              <h3>No matching knowledge items found</h3>
              <p>Try broadening your query or lowering the minimum confidence threshold.</p>
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
              {results.results.map((item, idx) => (
                <div key={item.knowledge_id} className="card">
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "flex-start",
                      marginBottom: "0.75rem",
                    }}
                  >
                    <div>
                      <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", marginBottom: "0.25rem" }}>
                        <span className="mono" style={{ color: "var(--text-dim)", fontSize: "0.8125rem" }}>
                          #{idx + 1}
                        </span>
                        <span className="badge badge-neutral" style={{ fontSize: "0.6875rem" }}>
                          {item.item_type}
                        </span>
                        <span className="mono" style={{ fontSize: "0.75rem", color: "var(--accent-light)" }}>
                          Relevance Score: {item.score.toFixed(4)}
                        </span>
                      </div>
                      <h3 style={{ fontSize: "1.125rem", fontWeight: 600, color: "var(--text-primary)" }}>
                        {item.title}
                      </h3>
                    </div>

                    <div className="mono" style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                      Conf: {Math.round(item.confidence * 100)}%
                    </div>
                  </div>

                  {/* Content Payload */}
                  <pre
                    style={{
                      fontSize: "0.8125rem",
                      background: "var(--bg-app)",
                      padding: "0.875rem",
                      borderRadius: "6px",
                      overflowX: "auto",
                      color: "var(--text-secondary)",
                      marginBottom: "1rem",
                    }}
                  >
                    {JSON.stringify(item.content, null, 2)}
                  </pre>

                  {/* Evidence Citations */}
                  <div>
                    <h4
                      style={{
                        fontSize: "0.75rem",
                        textTransform: "uppercase",
                        letterSpacing: "0.05em",
                        color: "var(--text-muted)",
                        marginBottom: "0.5rem",
                      }}
                    >
                      PROVENANCE & CITATIONS ({item.evidence.length})
                    </h4>
                    {item.evidence.length === 0 ? (
                      <p style={{ fontSize: "0.75rem", color: "var(--text-dim)" }}>
                        No direct evidence citation bound.
                      </p>
                    ) : (
                      <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                        {item.evidence.map((ev) => (
                          <div
                            key={ev.evidence_id}
                            style={{
                              backgroundColor: "var(--bg-surface-raised)",
                              padding: "0.75rem",
                              borderRadius: "4px",
                              borderLeft: "3px solid var(--accent-primary)",
                            }}
                          >
                            <div
                              style={{
                                display: "flex",
                                justifyContent: "space-between",
                                fontSize: "0.75rem",
                                marginBottom: "0.25rem",
                              }}
                            >
                              <span className="timestamp-marker">
                                [{ev.start_seconds?.toFixed(1) || "0.0"}s - {ev.end_seconds?.toFixed(1) || "0.0"}s]
                              </span>
                              <span className="mono" style={{ color: "var(--text-dim)" }}>
                                Video: {ev.video_id.substring(0, 8)}
                              </span>
                            </div>
                            <p style={{ fontSize: "0.8125rem", color: "var(--text-primary)" }}>
                              "{ev.snippet || "Evidence excerpt"}"
                            </p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
