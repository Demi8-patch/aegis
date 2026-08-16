import React from "react";

interface StatusBadgeProps {
  status: string | null | undefined;
  type?: "status" | "validation" | "support";
}

export function StatusBadge({ status, type = "status" }: StatusBadgeProps) {
  if (!status) {
    return <span className="badge badge-neutral">UNKNOWN</span>;
  }

  const s = status.toUpperCase();

  let variant = "badge-neutral";

  if (
    s === "COMPLETED" ||
    s === "PUBLISHED" ||
    s === "VALID" ||
    s === "SUPPORTED" ||
    s === "APPROVED" ||
    s === "RESOLVED" ||
    s === "HEALTHY" ||
    s === "OPERATIONAL" ||
    s === "ACTIVE"
  ) {
    variant = "badge-success";
  } else if (
    s === "RUNNING" ||
    s === "IN_PROGRESS" ||
    s === "PENDING" ||
    s === "PARTIALLY_SUPPORTED" ||
    s === "DISCOVERED" ||
    s === "ACQUIRED" ||
    s === "EVIDENCE_EXTRACTED" ||
    s === "SEGMENTED" ||
    s === "STRUCTURED" ||
    s === "EVIDENCE_BOUND" ||
    s === "ENHANCED" ||
    s === "INDEXED" ||
    s === "NEEDS_REVIEW"
  ) {
    variant = "badge-warning";
  } else if (
    s === "FAILED" ||
    s === "FAILED_RETRYABLE" ||
    s === "FAILED_FATAL" ||
    s === "INVALID" ||
    s === "UNSUPPORTED" ||
    s === "REJECTED" ||
    s === "ERROR"
  ) {
    variant = "badge-error";
  } else if (s === "DRAFT" || s === "INFO") {
    variant = "badge-info";
  }

  return <span className={`badge ${variant}`}>{s.replace(/_/g, " ")}</span>;
}
